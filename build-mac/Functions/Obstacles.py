"""场地预览、碰撞、道具避让与射门图共用圆形障碍、斜板和天花板坐标。"""
from functools import lru_cache
import math

import pygame
import pymunk

from Functions import Config as f, Environment as e


# 预览、碰撞和统计图都使用标准球场坐标。圆为 (x, y, 半径)，
# 胶囊形挡板为 (x1, y1, x2, y2, 半径)，左右对称的场地只需指定左半场。
def _mirror(points=(), rails=()):
    width = e.pitch_width
    return (points + tuple((width-x, y, r) for x, y, r in points),
            rails + tuple((width-ax, ay, width-bx, by, r) for ax, ay, bx, by, r in rails))


CENTER_CIRCLE = 1
LOW_CEILING = 14
OPEN_CEILING = 15
ASYMMETRIC = frozenset((8, 9, 10, 13))
_LAYOUTS = (
    ("None", (), ()),
    ("Center circle", ((525, 260, 90),), ()),
    ("Symmetric · Low", *_mirror(((246, 298, 35), (395, 320, 33)))),
    ("Symmetric · Low", *_mirror(((238, 303, 32),), ((214, 149, 412, 285, 14),))),
    ("Symmetric · Low", *_mirror(((235, 184, 32),), ((218, 319, 421, 211, 14),))),
    # 两行错开布置，保留最大足球也能通过的间隙。
    ("Symmetric · High", *_mirror(((230, 150, 25), (334, 194, 25), (438, 150, 25),
                                  (230, 276, 25), (334, 320, 25), (438, 276, 25)))),
    ("Symmetric boards", *_mirror(rails=((211, 290, 300, 181, 13), (340, 336, 432, 227, 13)))),
    ("Symmetric boards", *_mirror(rails=((220, 202, 427, 217, 13), (221, 305, 431, 340, 13)))),
    ("Asymmetric boards", ((423, 335, 32),),
     ((214, 318, 360, 206, 14), (622, 255, 724, 179, 13), (745, 325, 835, 233, 13))),
    # 高低错位的近竖直闸门分别把球导向外侧与中线。
    ("Offset gates", ((409, 300, 33), (647, 188, 32)),
     ((269, 148, 289, 314, 15), (762, 232, 779, 323, 15))),
    ("Pinwheel", (), ((228, 230, 418, 159, 13), (275, 326, 438, 291, 13),
                      (612, 212, 775, 177, 13), (632, 344, 822, 273, 13))),
    # 低位场地的内侧障碍落在球场下半部，为两侧斜坡及大体型球员留出地面通道。
    ("Low wings", *_mirror(rails=((283, 279, 430, 385, 15),))),
    ("Low steps", *_mirror(rails=((234, 306, 298, 316, 14), (380, 350, 430, 385, 14)))),
    ("Low offset", ((285, 299, 32), (419, 357, 32), (785, 284, 30)),
     ((623, 381, 687, 318, 15),)),
    ("Low ceiling · 30%", (), ()),
    ("Open ceiling", (), ()),
)
NAMES = tuple(name for name, _, _ in _LAYOUTS)
COUNTS = tuple(len(points) for _, points, _ in _LAYOUTS)
BUMPER = 20
MINT = (92, 239, 187)
NAVY = (11, 30, 54)
# 仅边缘抗锯齿使用透明度，障碍实心部分始终与界面底纹同色。
_INK = (*NAVY, 255)


def layout(index):
    return _LAYOUTS[index][1] if 0 <= index < len(_LAYOUTS) else ()


def boards(index):
    return _LAYOUTS[index][2] if 0 <= index < len(_LAYOUTS) else ()


def kickoff_y(index, default=300):
    """中央大圆正下方发球，为足球上抛留出空间。"""
    return 520 if index == CENTER_CIRCLE else default


def clear_spawn(space, x, y, radius):
    """闯入者出生时避开障碍、坡面、球员和足球，优先在原来的中场区域寻找空位。"""
    query = pymunk.ShapeFilter()
    if not space.point_query_nearest((x, y), radius+1, query):
        return x, y
    for height in (120, 210, 300, 390, 480):
        for dx in (0, -100, 100, -200, 200, -50, 50, -150, 150):
            px = e.pitch_width/2 + dx
            py = e.ground_at(px) - height
            if not space.point_query_nearest((px, py), radius+1, query):
                return px, py
    return e.pitch_width/2, 510


def is_open(index):
    return index == OPEN_CEILING


def ceiling_drop(index):
    """原有效高度为地面到天花板下沿的距离。"""
    return round((e.ground - e.environ[0][1]) * .30) if index == LOW_CEILING else 0


def walls(drop, open_ceiling=False):
    if open_ceiling:
        # 月球低重力等效果下人可能跳出画面。两侧墙向上延伸，仍可自然落回场内。
        extra = 2*e.pitch_height
        return tuple((w,h+extra,x,y-extra) for w,h,x,y in e.environ[1:])
    width, thickness, x, y = e.environ[0]
    return ((width, thickness + drop, x, y), *e.environ[1:])


@lru_cache(maxsize=4)
def upper_corners(drop, open_ceiling=False):
    if open_ceiling:
        return ()
    return tuple(tuple((x, y + drop) for x, y in tri) for tri in e.environtri1)


def clear_ceiling(space, group, drop):
    """坡面抬升球门时，把被夹在门顶与低天花板间的整组物体移到场内。"""
    if not drop or not group:
        return
    height = e.environ[0][1] + drop
    edge = sum(upper_corners(drop)[0][1])
    x = group[0].body.position.x
    left = x < e.pitch_width / 2
    direction = 1 if left else -1
    bar = e.bar1 + (e.barr1 if left else e.barr2)
    dy = max(0, max(height + p.radius - p.body.position.y for p in group))
    dx = 0
    for part in group:
        x, y = part.body.position
        distance = x if left else e.pitch_width - x
        # 圆心到上角 45° 斜面的距离不得小于碰撞半径。
        dx = max(dx, edge + math.sqrt(2)*part.radius - distance - y - dy)
    if dx or dy:
        # 场地高度不足时让开门柱，避免在门框本体中间落下。
        for part in group:
            x = part.body.position.x
            dx = max(dx, bar + part.radius + 1 - (x if left else e.pitch_width - x))
        for part in group:
            part.body.position += (direction * dx, dy)
            space.reindex_shapes_for_body(part.body)


def _bounce(arbiter, space, data):
    bumper, other = arbiter.shapes
    # 所有动态碰撞体受阻。只有足球需要防止静止在圆顶。
    if other.collision_type != 10:
        return True
    if isinstance(bumper, pymunk.Segment):
        x, y = bumper.a if bumper.a.y < bumper.b.y else bumper.b
    else:
        x, y = bumper.offset
    body = other.body
    vx, vy = body.velocity
    # 极少数正好停在圆顶的死球，轻推向中场，左右场做镜像处理。
    if body.position.y < y and abs(body.position.x - x) < 1 and abs(vx) < 1 and abs(vy) < 3:
        body.velocity = (8 if x < e.pitch_width / 2 else -8, vy)
    return True


def install(space, index):
    points = layout(index)
    rails = boards(index)
    if points or rails:
        space.add_wildcard_collision_handler(BUMPER).pre_solve = _bounce
        shapes = [pymunk.Circle(space.static_body, r, (x, y)) for x, y, r in points]
        shapes.extend(pymunk.Segment(space.static_body, (ax, ay), (bx, by), r)
                      for ax, ay, bx, by, r in rails)
        for shape in shapes:
            shape.collision_type = BUMPER
            shape.elasticity = .4  # 高弹球的组合恢复系数也低于 1。
            shape.friction = .1
            space.add(shape)
    return points


@lru_cache(maxsize=32)
def _block(dx, dy, radius):
    """用相同透明度一次性填充中段和两端，接缝处不重复混色。"""
    w, h = abs(dx) + 2 * radius, abs(dy) + 2 * radius
    tile = pygame.Surface((4 * w, 4 * h), pygame.SRCALPHA)
    a = pygame.Vector2(radius - min(0, dx), radius - min(0, dy)) * 4
    b = a + pygame.Vector2(dx, dy) * 4
    tile.fill((*_INK[:3], 0))
    r = 4 * radius
    if a != b:
        normal = pygame.Vector2(-dy, dx).normalize() * r
        pygame.draw.polygon(tile, _INK, (a + normal, b + normal, b - normal, a - normal))
        pygame.draw.circle(tile, _INK, b, r)
    pygame.draw.circle(tile, _INK, a, r)
    return pygame.transform.smoothscale(tile, (w, h))


def draw(pitch, points, boards=(), *, drop=None, open_ceiling=False):
    """比赛、练习、模式小图和统计图共用此绘制入口。"""
    if drop is not None:
        draw_corners(pitch,drop=drop,open_ceiling=open_ceiling)
    for x, y, r in points:
        pitch.blit(_block(0, 0, r), (x - r, y - r))
    for ax, ay, bx, by, r in boards:
        image = _block(bx - ax, by - ay, r)
        pitch.blit(image, (min(ax, bx) - r, min(ay, by) - r))


@lru_cache(maxsize=4)
def _corner(points):
    """缓存普通和低顶棚下的左右上角。"""
    xs, ys = zip(*points)
    x, y = int(min(xs)), int(min(ys))
    w, h = math.ceil(max(xs))-x, math.ceil(max(ys))-y
    tile = pygame.Surface((4*w, 4*h), pygame.SRCALPHA)
    tile.fill((*_INK[:3], 0))
    vertices = [(round((px-x)*4),round((py-y)*4)) for px,py in points]
    pygame.draw.polygon(tile, _INK, vertices)
    return pygame.transform.smoothscale(tile, (w,h)), (x,y)


@lru_cache(maxsize=1)
def _ceiling(drop):
    tile = pygame.Surface((e.pitch_width, drop), pygame.SRCALPHA)
    tile.fill(_INK)
    return tile


def draw_corners(pitch, scales=None, ramp=None, drop=0, open_ceiling=False):
    """只显示顶棚与左右上角。门后和门顶三角形仍由 Items.change_goal 注册碰撞。"""
    if open_ceiling:
        return
    if drop:
        pitch.blit(_ceiling(drop), (0, e.environ[0][1]))
    for points in upper_corners(drop):
        pitch.blit(*_corner(points))


def scaled_layer(points, rails, drop, open_ceiling, size):
    """仅缩放一次障碍遮罩。缩图的整数舍入会降低不透明色块的 RGB 和 A 值。"""
    layer = pygame.Surface((e.pitch_width, e.ground), pygame.SRCALPHA)
    layer.fill((*_INK[:3], 0))
    draw(layer,points,rails,drop=drop,open_ceiling=open_ceiling)
    image = pygame.transform.smoothscale(layer, size)
    # 只修正实心区域。边缘保持平滑，显示颜色不再受下方网格或预览线影响。
    image.fill(_INK,special_flags=pygame.BLEND_RGB_MAX)
    pygame.mask.from_surface(image, 240).to_surface(image,setcolor=_INK,unsetcolor=None)
    return image


@lru_cache(maxsize=len(COUNTS))
def _mini(index, size):
    return scaled_layer(layout(index),boards(index),ceiling_drop(index),is_open(index),size)


def preview(pitch, rect, index):
    """模式小图同步显示场地障碍、低顶棚或敞开的上边界。"""
    rect = pygame.Rect(rect)
    # 亮色场地与深藏蓝色块形成对比，最小预览也能看清挡板间隙。
    background = (148, 192, 211)
    pygame.draw.rect(pitch, background, rect, border_radius=7)
    field = rect.inflate(-6, -6)
    pygame.draw.line(pitch, (119, 166, 187), field.midtop, field.midbottom)
    pygame.draw.line(pitch, (31, 131, 106), field.bottomleft, field.bottomright, 2)
    depth = round(field.width * e.goal_posts(f.pitch_zoom())[0] / e.pitch_width)
    for side, scale in enumerate(f.pitch_goals()):
        x = field.left if not side else field.right
        start = x + (1 if not side else -1) * depth
        top = field.bottom - round(field.height * 210 * scale / e.ground)
        pygame.draw.lines(pitch, (246, 253, 255), False,
                          [(x, top), (start, top), (start, field.bottom - 1)])
    pitch.blit(_mini(index, field.size), field)
    pygame.draw.rect(pitch, (188, 218, 231), rect, 1, border_radius=7)
    if is_open(index):
        pygame.draw.line(pitch,background,(rect.left+7,rect.top),(rect.right-8,rect.top))
        x, y = rect.midtop
        pygame.draw.line(pitch, NAVY, (x,y+28), (x,y+5), 3)
        pygame.draw.lines(pitch, NAVY, False, [(x-7,y+12),(x,y+5),(x+7,y+12)], 3)
