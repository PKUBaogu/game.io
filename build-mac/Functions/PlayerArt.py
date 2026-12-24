"""按最终显示尺寸缓存头像、球衣和随踢球姿势变化的下肢。"""
from functools import lru_cache
import math

import pygame
from PIL import Image, ImageFilter


@lru_cache(maxsize=384)
def _raster(image, size, is_face):
    # 从原图一次采样到目标尺寸。预乘透明度，防止头像边缘混入黑底。
    pixels = pygame.image.tobytes(image, "RGBA")
    src = Image.frombytes("RGBA", image.get_size(), pixels)
    if size != src.size:
        src = src.convert("RGBa").resize(size, Image.Resampling.LANCZOS).convert("RGBA")
    if is_face:
        # 仅在渲染时轻微增强五官细节，保留原图和透明蒙版。
        rgb = src.convert("RGB").filter(ImageFilter.UnsharpMask(radius=.85, percent=65, threshold=4))
        rgb.putalpha(src.getchannel("A"))
        src = rgb
    return pygame.image.frombytes(src.tobytes(), size, "RGBA")


def portrait(image, size):
    return _raster(image, size, True)


def match_kit(outfit, sx, sy, scale=1):
    w, h = outfit.image.get_size()
    return _raster(outfit.preview or outfit.image, (round(w*sx*scale), round(h*sy*scale)), False)


HEAD_Y = 60
SHIRT_Y = 26
_INK = (11, 14, 24)
_WHITE = (249, 253, 255)
_V = pygame.Vector2


def _center_strip(image):
    """只在中线附近找下巴和领口，忽略两侧垂落的头发、衣袖和半透明采样边。"""
    w, h = image.get_size()
    half = max(1, w//30)
    rect = image.subsurface((w//2-half, 0, 2*half, h)).get_bounding_rect(96)
    return rect.move(0, -(h//2))


def portrait_spacing(head, shirt, preferred):
    # 仰头时透明下沿可能很高。只在展示画面里略降头像，限制露出的颈长。
    chin, collar = _center_strip(head), _center_strip(shirt)
    if not chin or not collar:
        return preferred
    return min(preferred, chin.bottom-collar.top+round(head.get_width()*.15))


@lru_cache(maxsize=192)
def _neck(head, shirt, separation):
    face, collar = _center_strip(head), _center_strip(shirt)
    top, bottom = face.bottom-separation, collar.top
    if not face or not collar or bottom <= top:
        return None
    # 圆头伸到两层图像下方，随头像等比变化，避免接缝露出草坪。
    radius = max(2, round(min(head.get_width(), shirt.get_width())*.12))
    width, height = 2*radius, bottom-top+2*radius
    sprite = pygame.Surface((3*width, 3*height), pygame.SRCALPHA)
    edge = max(2, round(.64*radius))
    # 两端在下巴和领口处稍稍展宽，外轮廓和内侧阴影均沿同一条弧线。
    for color, inset, shade in ((_INK, 0, 0), ((186, 208, 222), edge, 0), (_WHITE, edge, edge)):
        size = 3*radius-inset-shade//2
        x = 3*radius-shade//2
        points = []
        for i in range(13):
            t = i/12
            y = 3*(radius+t*(bottom-top))
            points.append((size-round(2*radius*t*(1-t)), y))
        pygame.draw.circle(sprite, color, (x, points[0][1]), size, draw_top_left=True, draw_top_right=True)
        pygame.draw.circle(sprite, color, (x, points[-1][1]), size, draw_bottom_left=True, draw_bottom_right=True)
        sides = [(x-r, y) for r, y in points]+[(x+r, y) for r, y in reversed(points)]
        pygame.draw.polygon(sprite, color, sides)
    return pygame.transform.smoothscale(sprite, (width, height)), top-radius+height//2


def neck(scene, head, shirt, shirt_pos, separation, angle=0):
    part = _neck(head, shirt, round(separation))
    if part is None:
        return
    sprite, y = part
    x, y = _V(shirt_pos)+_V(0, y).rotate(-angle)
    if angle:
        sprite = pygame.transform.rotozoom(sprite, angle, 1)
    scene.blit(sprite, sprite.get_rect(center=(round(x), round(y))))


@lru_cache(maxsize=128)
def _tilted(image, angle):
    return pygame.transform.rotozoom(image, angle, 1)


def torso(scene, head, shirt, pivot, scale, facing, angle=0):
    """共用身体转轴，坡地、前扑和掉坑时颈部跟着衣领一起转。"""
    head_pos = _V(pivot)+_V(0, (36-HEAD_Y)*scale).rotate(-angle)
    shirt_pos = _V(pivot)+_V(facing*scale, (36-SHIRT_Y)*scale).rotate(-angle)
    neck(scene, head, shirt, shirt_pos, (HEAD_Y-SHIRT_Y)*scale, angle)
    for image, (x, y) in ((shirt, shirt_pos), (head, head_pos)):
        sprite = _tilted(image, angle) if angle else image
        scene.blit(sprite, sprite.get_rect(center=(round(x), round(y))))
    return head_pos


@lru_cache(maxsize=32)
def _boot_colors(foot):
    # 鞋色取自玩家的鞋图，换边时配色跟着玩家走。
    r, _, b, _ = pygame.transform.average_color(foot, consider_alpha=True)
    if r - b > 28:
        return (255, 191, 21), (181, 86, 12), (48, 32, 17)
    return (60, 73, 96), (29, 36, 52), _WHITE


@lru_cache(maxsize=256)
def _legs(foot, scale, dx, dy, injured, powered):
    """脚尖对准足球实际碰撞点，鞋跟向内收。按相对脚位缓存姿势。"""
    toe = _V(dx, dy)
    hip = _V(13,-16)
    reach = toe-hip
    extension = max(0., min(1., (reach.length()-23)/27))
    tilt = min(33, extension*20 + max(0,-dy-14)*.6)
    # 强力射门与变大叠加时，超出正常腿长的触球范围由冲击波表示。
    limit = 56 if powered else 76
    strike = toe
    if reach.length() > limit:
        toe = hip + reach.normalize()*limit
    ankle = toe + _V(-17,-5).rotate(-tilt)
    knee = hip.lerp(ankle, .45) - _V(0,4*math.sin(math.pi*extension)+1)
    left = min(-32, math.floor(strike.x)-34)
    top = min(-34, math.floor(strike.y)-26)
    w = math.ceil((max(54,strike.x+23)-left)*scale)
    h = math.ceil((max(8,strike.y+20)-top)*scale)
    aa = 3
    layer = pygame.Surface((aa*w,aa*h), pygame.SRCALPHA)
    mult = aa*scale

    def pos(p):
        return round((p[0]-left)*mult),round((p[1]-top)*mult)

    def line(ink, points, thickness):
        points = [pos(p) for p in points]
        width = max(1,round(mult*thickness))
        pygame.draw.lines(layer,ink,False,points,width)
        for p in points:
            pygame.draw.circle(layer,ink,p,max(1,width//2))

    main, shade, stripe = _boot_colors(foot)
    if injured:
        main, shade, stripe = (234,238,240), (153,169,186), (126,143,166)
    if strike.distance_to(toe) > .5:
        # 连续的锥形速度线延伸到物理脚圆，最远端即击球位置。
        axis = strike-toe
        normal = axis.normalize().rotate(90)
        for color, spread, width in (((255,133,25,180),10,11), ((255,226,77),6,7), (_WHITE,2,3)):
            pygame.draw.polygon(layer,color,[pos(toe+normal*spread),pos(strike),
                                             pos(toe-normal*spread)])
            line(color, (toe,strike), width)
    if powered and not injured:
        pygame.draw.circle(layer,(255,216,49),pos(strike),round(15*mult),max(1,round(2*mult)))

    def boot(tip, turn, ratio):
        # 鞋尖、鞋带、鞋底和鞋钉共用同一脚踝角度。
        def pt(u,v):
            return tip + _V(u*ratio,v*ratio).rotate(-turn)
        def shape(color, coords):
            pygame.draw.polygon(layer,color,[pos(pt(*p)) for p in coords])
        silhouette = [(-22,-5),(-20,-7),(-14,-6),(-10,-7),(-4,-3),
                      (3,-2),(6,0),(7,3),(5,6),(-20,6),(-23,4)]
        shape(_INK,silhouette)
        for u in (-17,-4,2):
            shape(_INK,[(u-2,5),(u+2,5),(u+1,7),(u-1,7)])
        shape(main,[(-20,-4),(-14,-4),(-10,-5),(-4,-1),(2,0),
                    (4,1),(5,3),(2,4),(-19,4),(-21,2)])
        shape(shade,[(-21,1),(-17,3),(4,2),(4,4),(-20,4)])
        for u in (-14,-10):
            line(stripe,[pt(u,-2.8),pt(u-2.2,1.2)],1.65*ratio)
        line(_WHITE,(pt(-3,-.4),pt(.5,.25)),1.15*ratio)

    # 支撑脚落在另一侧裤管正下方。前腿以胯、膝、踝三点画出连续的球袜。
    line(_INK,((-13,-14),(-14,-6)),11)
    line((185,201,223),((-13,-14),(-14,-6)),7)
    boot(_V(-3,-6),0,.82)
    line(_INK,(hip,knee,ankle),12)
    line((183,198,220),(hip,knee,ankle),8)
    line(_WHITE,(hip-_V(0,1),knee-_V(0,1),ankle-_V(0,1)),5)
    if knee.distance_to(ankle)>9:
        band = (ankle-knee).normalize().rotate(90)*3
        mid = knee.lerp(ankle,.52)
        line(main,(mid-band,mid+band),2)
    boot(toe,tilt,1)
    # 基准点位于身体的碰撞圆心，便于坡面和落水时整体旋转。
    result = pygame.transform.smoothscale(layer,(w,h))
    offset = _V(left*scale+w/2,(top+36)*scale+h/2)
    return result, offset


@lru_cache(maxsize=256)
def _mirror(image):
    return pygame.transform.flip(image,True,False)


def legs(scene, foot, center, scale, facing, foot_pos, angle=0, injured=False, powered=False):
    # 先从世界坐标还原脚在身体局部的位置，避免坡面的倾角重复作用于物理脚。
    relative = (_V(foot_pos)-center).rotate(angle)/scale
    dx = round(relative.x*facing)
    dy = round(relative.y-36)
    sprite, offset = _legs(foot,scale,dx,dy,injured,powered)
    if facing < 0:
        sprite = _mirror(sprite)
        offset = _V(-offset.x,offset.y)
    if angle:
        sprite = pygame.transform.rotozoom(sprite,angle,1)
        offset = offset.rotate(-angle)
    x,y = center+offset
    scene.blit(sprite, sprite.get_rect(center=(round(x),round(y))))
