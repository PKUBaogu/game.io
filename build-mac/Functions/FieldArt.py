"""比赛、练习场和道具预览共用的球场与特效。所有坐标均为逻辑画布坐标。"""
from functools import lru_cache
from collections import deque
import math
import pygame

from Functions import Button as u, Character as ch, Config as f, Environment as e, GroundArt, Moonwalk, Obstacles, Slope
from Functions.GroundRules import ABSENCE
from Functions import PlayerArt, Trophies
from Functions.Language import tr

NAVY = Obstacles.NAVY
RIM = (115, 150, 173)
MINT = Obstacles.MINT
GOLD = (255, 221, 75)
YELLOW = (255, 247, 0)
WHITE = (249, 252, 255)
PLAYER_COLORS = (WHITE, MINT, (255, 155, 166))
ICE = (189, 242, 255)
LINE = (199, 240, 213)


def mix(color, other, weight):
    return tuple(round(a*(1-weight)+b*weight) for a,b in zip(color[:3], other[:3]))


def accent(color):
    """浅色用于深蓝背景上的文字和描边，色块仍保留球员原色。"""
    # 先保持 RGB 比例提升亮度，纯蓝、暗灰等仍然太暗的颜色再混入白色。
    weights = (0.25,0.64,0.11)
    light = sum(a*b for a,b in zip(color,weights))
    if light >= 164:
        return tuple(color[:3])
    factor = min(164/max(light,1),255/max(1,max(color[:3])))
    bright = tuple(round(c*factor) for c in color[:3])
    light = sum(a*b for a,b in zip(bright,weights))
    return mix(bright, WHITE, max(0,(164-light)/(255-light)))



def home_colors(side):
    """球员在换边前已按本回合左右站位载入，显示身份包含所选人物或球衣的两种颜色。"""
    if f.home_advantage and side in (1,2):
        return (ch.p1 if side == 1 else ch.p2).colors


def _sky(bgnum, colors, lights):
    if bgnum in e.FINAL_BACKGROUNDS:
        from Functions import FinalStadium
        return FinalStadium.render(bgnum == e.FINAL_BACKGROUNDS[1], colors, lights).convert()
    sky = e.background(bgnum).convert()
    if colors:
        from Functions import HomeCrowd
        HomeCrowd.apply(sky, bgnum, colors)
    return sky


@lru_cache(maxsize=3)
def stands(bgnum, colors=None, lights=True):
    """主菜单与统计页只保留日夜看台，底部渐变到深蓝。"""
    sky = _sky(bgnum, colors, lights)
    board = pygame.transform.smoothscale(sky.subsurface((0,0,1050,605)), (1050,750))
    shade = pygame.Surface((1,750), pygame.SRCALPHA)
    for y in range(750):
        bottom = max(0, (y-395)/355)
        alpha = 65+90*(1-y/750)**3+185*bottom**1.35
        shade.set_at((0,y), (*NAVY, min(255,round(alpha))))
    board.blit(pygame.transform.scale(shade,board.get_size()), (0,0))
    return board


@lru_cache(maxsize=12)
def spotlight(color):
    surface = pygame.Surface((380,320),pygame.SRCALPHA)
    glow = accent(color)
    for i in range(96,0,-1):
        rect = pygame.Rect(0,0,round(3.95*i),round(3.3*i))
        rect.center = (190,160)
        pygame.draw.ellipse(surface, (*glow,round(165*(1-i/96)**1.6)),rect)
    return surface


def stamp(scene, image, x, y):
    scene.blit(image, image.get_rect(center=(round(x), round(y))))


@lru_cache(maxsize=230)
def _text(font, value, color, limit):
    image = font.render(value, True, color)
    if limit and image.get_width() > limit:
        image = pygame.transform.smoothscale_by(image, limit/image.get_width())
    return image


def label(scene, text, pos, size, color=WHITE, limit=0):
    stamp(scene, _text(u.GameFont(f.font, size), str(text), tuple(color), limit), *pos)


def panel(scene, rect, border=RIM, radius=16, fill=NAVY):
    pygame.draw.rect(scene, fill, rect, border_radius=radius)
    if border:
        pygame.draw.rect(scene, border, rect, 2, border_radius=radius)


def button(scene, center, size, text, font_size, mouse, fill=YELLOW):
    rect = pygame.Rect((0, 0), size)
    rect.center = center
    panel(scene, rect, None, 13, WHITE if rect.collidepoint(mouse) else fill)
    label(scene, text, center, font_size, NAVY, size[0]-20)
    return rect


def stadium(bgnum, width=1050, height=750, ground=650, open_ceiling=False, *, colors=None, lights=True,
            trophy=None):
    """预览与正式比赛使用同一套草坪条纹、中圈和日夜看台。"""
    post = e.PREVIEW_POST if height < 300 else e.goal_posts(f.pitch_zoom())[0]
    return _stadium(bgnum, width, height, ground, open_ceiling, post, colors, lights, trophy)


@lru_cache(maxsize=4)
def _stadium(bgnum, width, height, ground, open_ceiling, post, colors, lights, trophy):
    mini = height < 300
    horizon = ground - (27 if mini else 60)
    sky = _sky(bgnum, colors, lights)
    scene = pygame.Surface((width, height))
    crop = (0,343,1050,264) if mini else (0,0,1050,607)
    scene.blit(pygame.transform.smoothscale(sky.subsurface(crop), (width,horizon)), (0,0))
    if bgnum in e.FINAL_BACKGROUNDS:
        # 决赛场的两个版本分别绘制日光与灯光，只需稍微压暗看台。
        tint = (220,227,234)
    elif bgnum<=2:
        tint = (196,214,235) if bgnum==1 else (100,134,181)
    else:
        tint = (162,185,202) if bgnum%2 else (188,213,239)
    scene.fill(tint,special_flags=pygame.BLEND_RGB_MULT)
    if not mini:
        # 降低看台上部亮度，让悬浮的足球、按钮和计时牌都保持清楚。
        shade = pygame.Surface((1,horizon),pygame.SRCALPHA)
        upper = 92 if bgnum in e.FINAL_BACKGROUNDS else 160
        for y in range(horizon):
            shade.set_at((0,y), (*NAVY, round(upper*(1-y/horizon)**2 + 18)))
        scene.blit(pygame.transform.scale(shade,(width,horizon)),(0,0))
    scene.fill((34,134,96), (0,horizon,width,height-horizon))
    for i in range(0,12,2):
        x0, x1 = round(i*width/12), round((i+1)*width/12)
        pygame.draw.rect(scene, (37,147,107), (x0,horizon,x1-x0,height-horizon))
    _markings(scene, ground, LINE, post, trophy)
    if ground == e.ground:
        _walls(scene, open_ceiling)
    return scene


def _walls(scene, opened):
    for w,h,x,y in Obstacles.walls(0, opened):
        pygame.draw.rect(scene, NAVY, (x,y,w,h))


def lunar_pitch(width=1050, height=750, ground=650, training=False, open_ceiling=False, *, trophy=None):
    post = e.PREVIEW_POST if height < 300 else e.goal_posts(f.pitch_zoom())[0]
    return _lunar_pitch(width, height, ground, training, open_ceiling, post, trophy)


@lru_cache(maxsize=3)
def _lunar_pitch(width, height, ground, training, open_ceiling, post, trophy):
    scene = Moonwalk.field(width,height,ground,training)
    _markings(scene, ground, ICE, post, trophy)
    if ground == e.ground:
        _walls(scene, open_ceiling)
    return scene


def _markings(scene, ground, ink, post, trophy=None):
    width, height = scene.get_size()
    mini = height < 300
    # 白线经过 (post, ground)，前后两端按照球门贴图的透视延伸。
    top = ground - (24 if mini else 57)
    base = min(height-(8 if mini else 28), ground + int((post-6)/e.GOAL_PERSPECTIVE))
    inset = round(post + (ground-top)*e.GOAL_PERSPECTIVE)
    front = round(post - (base-ground)*e.GOAL_PERSPECTIVE)
    # 放大视角使用稍宽的奇数线宽，坡顶转角也能贴住立柱，白线仍以门线为中心。
    thick = 3 if mini else (7 if post > e.goal_posts(1)[0] else 5)
    pygame.draw.lines(scene, ink, True, [(inset,top),(width-inset,top),
                      (width-front,base),(front,base)], thick)
    mid = width//2
    ring = pygame.Rect(0,0,140,39) if mini else pygame.Rect(0,0,212,77)
    ring.center = mid, (top+base)//2
    if trophy is None:
        pygame.draw.line(scene, ink, (mid,top), (mid,base), thick-1)
    else:
        # 以两条门线向远端延伸的交点为消失点。中圈内留给印花，中线与圆弧相接。
        vanishing_y = ground - (mid-post) / e.GOAL_PERSPECTIVE
        print_layer = Trophies.pitch_print(trophy, *ring.size, ring.centery-vanishing_y)
        scene.blit(print_layer, ring, special_flags=pygame.BLEND_PREMULTIPLIED)
        pygame.draw.line(scene, ink, (mid,top), (mid,ring.top+1), thick-1)
        pygame.draw.line(scene, ink, (mid,ring.bottom-2), (mid,base), thick-1)
    pygame.draw.ellipse(scene, ink, ring, thick-1)


def shadow(scene, x, radius, ground=None, moon=False, ramp=None):
    on_print = ground is None and getattr(f.fixture, 'is_final', False)
    if ground is None:
        ground, ramp = e.ground, e.slope
    ink = Moonwalk.SHADOW if moon else (22,83,74)
    # 决赛的投影只压暗地面，在球和球员经过时保留杯身的金属纹理。
    left = top = 0
    target = scene
    if on_print:
        half = math.ceil(radius)+6
        left, top = round(x)-half, round(e.ground_at(x))-half
        target = pygame.Surface((2*half,2*half), pygame.SRCALPHA)
        ink = (5, 20, 40, 88)
    if ramp:
        # 将椭圆投影到坡面，在坡顶与坡底也不浮空。
        points = []
        for i in range(24):
            a = math.tau*i/24
            sx = x+radius*math.cos(a)
            points.append((sx-left,ramp.rest_y(sx)+4*math.sin(a)-top))
        pygame.draw.polygon(target,ink,points)
    else:
        pygame.draw.ellipse(target,ink,(x-radius-left,ground-4-top,2*radius,9))
    if on_print:
        scene.blit(target,(left,top))


def rolling_ball(image, radians):
    # 固定在球心旋转，角度只影响贴图，不改变物理碰撞半径。
    return _rotation(image, round(-math.degrees(radians)) % 360)


@lru_cache(maxsize=720)
def _rotation(image, degrees):
    return pygame.transform.rotozoom(image, degrees, 1) if degrees else image


@lru_cache(maxsize=3)
def frost(scale=1):
    block = pygame.Surface((96, 110), pygame.SRCALPHA)
    pygame.draw.rect(block, (42,182,251,130), block.get_rect(), border_radius=12)
    pygame.draw.rect(block, ICE, block.get_rect(), 3, border_radius=12)
    for x,y in ((9,37),(10,60),(60,98)):
        pygame.draw.line(block,(248,255,255,185),(x,y),(x+25,y-25),4)
    return pygame.transform.smoothscale_by(block, scale)


@lru_cache(maxsize=2)
def ice_floor(width,height):
    ice = pygame.Surface((width,height), pygame.SRCALPHA)
    ice.fill((173,221,255,190))
    for i in range(width*height//2500):
        x, y = i*37%width, i*23%height
        pygame.draw.line(ice, WHITE, (x,y), (x-40,y+6), 2)
    return ice


def raised_goal(scene, x, old_y, new_y):
    pygame.draw.line(scene, GOLD, (x,old_y), (x,new_y), 4)
    pygame.draw.lines(scene, GOLD, False, [(x-8,new_y+9),(x,new_y),(x+8,new_y+9)], 4)


def speed_lines(scene, x, base, behind, scale=1):
    for i,length in enumerate((34,57,40)):
        y = base-(28+i*15)*scale
        x0 = x+behind*36*scale
        pygame.draw.line(scene, GOLD, (x0,y), (x0+behind*length*scale,y), 4)


def no_shot(scene, center, scale=1):
    x,y = center
    r = round(16*scale)
    d = round(10*scale)
    pygame.draw.circle(scene,(255,72,66),center,r,4)
    pygame.draw.line(scene,(255,72,66),(x-d,y-d),(x+d,y+d),4)


def fireball(scene, points, scale=1):
    for i,p in enumerate(points,1):
        pygame.draw.circle(scene,(255,213-12*i,54),p,round((15-i*2)*scale))


def weather(scene, layer, tag, target, t):
    """各层分别合成，可以在同一场比赛里同时起风、下雨或刮沙。"""
    w,h = layer.get_size()
    mini = h < 300
    if tag == "Rain":
        layer.fill((72,114,169,80))
        for i in range(135 if mini else 390):
            x = (i*157-t*106)%w
            y = (i*73+t*460)%(h+20)-15
            pygame.draw.line(layer,(216,240,255,190),(x,y),(x-3,y+14),2)
    elif tag == "Sand":
        layer.fill((233,170,67,154))
        for i in range(100 if mini else 310):
            x = (i*137+t*(174+i%5*64))%w
            y = (i*39+8*math.sin(i+3*t))%h
            pygame.draw.line(layer,(251,219,139,195),(x,y),(x+i%21,y-1),2)
    elif tag == "Wind":
        layer.fill((0,0,0,0))
        direction = 1 if target==1 else -1
        for i in range(13 if mini else 29):
            x = (i*239+direction*t*270)%w
            y = 15+(i*39)%127 if mini else 112+(i*83)%492
            pygame.draw.line(layer,(235,255,255,180),(x-65*direction,y),(x,y),3)
            pygame.draw.lines(layer, WHITE, False, [(x-10*direction,y-6),
                              (x,y),(x-10*direction,y+6)],3)
    scene.blit(layer, (0,0))


def player_tag(scene, who, center, height=26, width=None, ink=WHITE):
    """P1、P2 取固定的底色。传入的是玩家身份，和换边、球队主题色无关。"""
    text = f"P{who}" if isinstance(who, int) else who
    width = width or round(height*1.6)
    if text not in ("P1", "P2"):
        label(scene, text, center, height-3, ink, width)
        return
    rect = pygame.Rect(0, 0, width, height)
    rect.center = center
    panel(scene, rect, None, min(8, height//4), PLAYER_COLORS[int(text[1])])
    label(scene, text, rect.center, height-2, NAVY, width-4)


def player_line(scene, who, text, center, size, ink, limit):
    """玩家标记独立于文字缩放，长名字或按键说明只压缩右边的文字。"""
    if not who:
        label(scene, text, center, size, ink, limit)
        return
    x, y = center
    height = size + 2
    tag_width = round(height*1.62)
    gap = 7 if text else 0
    width = min(limit-tag_width-gap, u.GameFont(f.font,size).size(text)[0])
    player_tag(scene, who, (x-(width+gap)//2, y), height, tag_width)
    if text:
        label(scene, text, (x+(tag_width+gap)//2, y), size, ink, width)


def nameplate(player, side):
    who = f.side_label(side)
    if who == "CPU":
        return _text(u.GameFont(f.font, 20), f"{who}  {player.display_name}", WHITE, 184)
    text = _text(u.GameFont(f.font, 20), player.display_name, WHITE, 147)
    image = pygame.Surface((text.get_width()+37, max(22, text.get_height())), pygame.SRCALPHA)
    cy = image.get_height()//2
    player_tag(image, who, (16, cy), 20, 32)
    image.blit(text, text.get_rect(midleft=(37,cy)))
    return image


def color_bar(scene, rect, colors):
    """名牌和记分卡使用同一条色标，主色在上、副色在下。"""
    rect = pygame.Rect(rect)
    r = rect.width // 2
    if colors[0] == colors[1]:
        pygame.draw.rect(scene, colors[0], rect, border_radius=r)
        return
    top = rect.height // 2
    pygame.draw.rect(scene, colors[0], (*rect.topleft, rect.width, top),
                     border_top_left_radius=r, border_top_right_radius=r)
    pygame.draw.rect(scene, colors[1], (rect.x, rect.y+top, rect.width, rect.height-top),
                     border_bottom_left_radius=r, border_bottom_right_radius=r)


def badge(scene, image, x, y, highlighted=False, color=None, secondary=None):
    rect = image.get_rect(center=(round(x),round(y))).inflate(22,6)
    if color is None:
        panel(scene, rect, MINT if highlighted else None, 10)
    else:
        panel(scene, rect, accent(color), 10, mix(NAVY,color,0.22))
        if secondary:
            color_bar(scene, (rect.left+5, rect.top+5, 4, rect.height-10), (color, secondary))
        if highlighted:
            pygame.draw.rect(scene, GOLD, rect.inflate(6,6), 2, border_radius=12)
    scene.blit(image, image.get_rect(center=rect.center))


def _player_lift(player, foot):
    if not e.slope:
        return 0
    x, y = player.body.position
    fx, fy = foot.body.position
    return min(e.ground_at(x, player.radius)-y, e.ground_at(fx, foot.radius)-fy)


def _player_tilt(ramp, x, scale, lift):
    air = max(0, lift or 0)
    return round(ramp.tilt(x,36*scale)*max(0,1-air/(34*scale)))


def player_art(scene, head, shirt, foot, x, base, scale, direction, foot_pos,
               ramp=None, lift=None, powered=False, frozen=False, injured=False):
    """用碰撞体中心作转轴，保持头、衣服、鞋和道具特效的相对位置。"""
    anchor = x,base-36*scale
    angle = 0
    if ramp:
        radius = 36*scale
        # 预览直接提供草坪高度。实战在身体或脚离地后逐渐恢复直立。
        air = max(0,lift or 0)
        angle = _player_tilt(ramp, x, scale, air)
        if angle:
            pivot = pygame.Vector2(x,base-radius)
            contact = ramp.rest_y(x,radius)-air
            anchor = pygame.Vector2(x,pivot.y + (contact-pivot.y)*abs(angle)/30)
    PlayerArt.legs(scene,foot,pygame.Vector2(anchor),scale,direction,foot_pos,angle,injured,powered)
    head_pos = PlayerArt.torso(scene,head,shirt,anchor,scale,direction,angle)
    if frozen:
        stamp(scene,_rotation(frost(scale),angle),*head_pos)
    if injured:
        no_shot(scene,foot_pos,scale)
    return anchor


class GoalBurst:
    """光环留在进球点，足球跟随仍在运动的物理球体。"""
    def __init__(self, side, position):
        self.side = side
        self.origin = tuple(round(v) for v in position)
        player = ch.p1 if side==1 else ch.p2
        self.color = player.col
        self.bright = accent(self.color)
        self.secondary = player.secondary or self.bright
        self.sparks = pygame.Surface((420,420),pygame.SRCALPHA)

    def draw(self, pitch, elapsed):
        p = min(1, elapsed/0.95)
        if p < 1:
            layer = self.sparks
            layer.fill((0,0,0,0))
            center = (210,210)
            radius = round(22+91*(1-(1-p)**3))
            pygame.draw.circle(layer, (*self.color,round(126*(1-p))), center, radius)
            pygame.draw.circle(layer, (*self.bright,round(240*(1-p))),center,radius,max(1,round(7*(1-p))))
            pygame.draw.circle(layer, (*WHITE,round(210*(1-p))),center,round(radius*0.73),2)
            # 用固定角度生成色带和碎片，不消耗比赛中生成道具的随机数。
            palette = (self.bright,WHITE,self.color,self.secondary,GOLD)
            for i in range(36):
                a = i*2.39996
                dx,dy = math.cos(a), math.sin(a)
                distance = 19+(69+i*23%94)*(1-(1-p)**2)
                x = 210+distance*dx
                y = 210+distance*dy-95*p+110*p*p
                color = palette[i%len(palette)]
                if i%3==0:
                    length = 3+27*(1-p)
                    pygame.draw.line(layer,color,(x,y),(x+dx*length,y+dy*length),4)
                else:
                    v = pygame.Vector2(5+2*(i%2),0).rotate(i*31+elapsed*350)
                    pygame.draw.line(layer,color,(x-v.x,y-v.y),(x+v.x,y+v.y),3+i%3)
            layer.set_alpha(round(255*min(1,(1-p)*2.2)))
            stamp(pitch,layer,*self.origin)


def expressions(winner=0, left_hurt=False, right_hurt=False):
    """按场上左右顺序返回表情编号。0 为正常，1 为进球，2 为丢球。"""
    if winner:
        return (1,2) if winner == 1 else (2,1)
    if left_hurt or right_hurt:
        return (2 if left_hurt else 1, 2 if right_hurt else 1)
    return 0,0


@lru_cache(maxsize=3)
def _streaker(zoom):
    return ch.skrimg if zoom == 1 else pygame.transform.smoothscale_by(ch.skrimg, zoom)


class MatchArt:
    """比赛与帮助练习场的实时绘制。只读取碰撞和速度，动画时钟随暂停停止。"""
    # 同一脚可能引发多次微小的分离和重碰。与场内点球的明确离球距离一致。
    RELEASE_GAP = 12

    def __init__(self, space, swapped=False):
        self.veil = pygame.Surface((e.pitch_width,e.pitch_height),pygame.SRCALPHA)
        self.names = (nameplate(ch.p1,2 if swapped else 1),nameplate(ch.p2,1 if swapped else 2))
        self.numbers = (2,1) if swapped else (1,2)
        self.falls = {}
        self.pond_side = 0
        self.pond_fall = None
        self.pond_x = None
        self.show_result = False
        self.last_visible = {}
        self.time = 0
        self.last = pygame.time.get_ticks()
        self.trail = deque(maxlen=30)
        self.last_ball = None
        self.roll = 0.0
        self.moon = False
        self.kick = self.touch = None
        self.until = 0
        # 10 为足球，11/12 为左右脚，13/14 为左右球员的头身碰撞体。
        self._touching = set()
        for part in (11,12,13,14):
            space.add_collision_handler(10,part).post_solve = self._contact

    def _contact(self, arbiter, space, data):
        ball, part = arbiter.shapes
        self.touch = part.collision_type-10
        self.impact = ball.body.position
        self.contacts.setdefault(self.touch, self.impact)
        # 脚与身体共用一次触球，只保存第一次碰撞的位置和顺序。
        index = (self.touch-1) % 2
        if index not in self._touching:
            self.impacts.append((index+1, self.impact))
            self._touching.add(index)

    def release_contacts(self):
        # 按物理子步检查，跨帧贴球不会重复记录，球真正离开后也能马上补射。
        if not self._touching:
            return
        ball = self.last_ball
        center = ball.body.position
        for index in tuple(self._touching):
            if all(center.get_dist_sqrd(part.body.position) > (ball.radius + part.radius + self.RELEASE_GAP*f.pitch_zoom())**2
                   for part in self._parts[index]):
                self._touching.remove(index)

    def reset_contacts(self):
        self._touching.clear()

    def prepare(self, ball, player1, player2, foot1, foot2):
        self._parts = ((player1,foot1), (player2,foot2))
        self.contacts = {}
        self.impacts = []
        self.touch = None
        self.start_x = ball.body.position.x
        if self.last_ball is not ball:
            self.trail.clear()
            self.kick = None
            self.last_ball = ball
            ball.collision_type = 10
        if foot1.collision_type != 11:
            foot1.collision_type = 11
            player1.collision_type = 13
        if foot2.collision_type != 12:
            foot2.collision_type = 12
            player2.collision_type = 14

    def advance(self, running, shots, active):
        now = pygame.time.get_ticks()
        if running:
            self.time += (now-self.last)/1000
            # 保持滚动角连续。进球、换向和大小球道具沿用本帧之前的角度。
            dx = self.last_ball.body.position.x - self.start_x
            self.roll = (self.roll + dx/self.last_ball.radius) % math.tau
        self.last = now
        if self.touch is not None:
            side = self.touch
            if side in (1,2) and shots[side-1] and (side,"Power") in active:
                if self.kick != side:
                    self.trail.clear()
                    self.trail.appendleft(self.impact)
                self.kick = side
                self.until = self.time+0.85
            elif side != self.kick:
                self.kick = None
        if self.time > self.until or (self.kick,"Power") not in active:
            self.kick = None

    def pitch(self, scene, active, training=False):
        self.moon = (0,"Moonwalk") in active
        opened = Obstacles.is_open(f.obstacle_layout)
        colors = None if training else home_colors(f.home_side)
        # 中立场也可承办半决赛、季军赛，只有决赛使用存档指定的奖杯。
        trophy = Trophies.selected if not training and getattr(f.fixture, 'is_final', False) else None
        base = (lunar_pitch(training=training, open_ceiling=opened, trophy=trophy) if self.moon
                else stadium(e.bgnum, open_ceiling=opened, colors=colors, lights=f.stadium_lights,
                             trophy=trophy))
        ice = ice_floor(e.pitch_width,160) if (0,"Slippery") in active else None
        if e.slope:
            scene.blit(Slope.field(base,e.slope,self.moon,ice), (0,0))
        else:
            scene.blit(base, (0,0))
            if ice is not None:
                scene.blit(ice, (0,590))
        special = not self.moon and e.bgnum in e.FINAL_BACKGROUNDS
        if special:
            from Functions import FinalStadium
            # 动画画到本帧，不修改缓存底图。斜坡升起时只动画未被草坪遮挡的看台。
            clip = scene.get_clip()
            if e.slope:
                scene.set_clip(clip.clip((0,0,e.pitch_width,int(e.slope.points[1][1])-60)))
            FinalStadium.animate(scene, e.bgnum == e.FINAL_BACKGROUNDS[1], colors,
                                 round(1000*self.time), f.stadium_lights)
            scene.set_clip(clip)
        if ice is not None or e.slope or special:
            _walls(scene, opened)
        for side,bar,top in ((1,e.bar1,e.gh1),(2,e.bar2,e.gh2)):
            if (side,"Biggoal") in active:
                raised_goal(scene, bar+(48 if side==1 else -48)*f.pitch_zoom(),
                            e.ground_at(bar)-210*f.pitch_goals()[side-1],top)

    def ground_effects(self, scene, patches, falls, now):
        """时间值来自比赛时钟，暂停或中场休息时不推进落坑动画和倒计时。"""
        self.falls = falls
        self.ground_time = now
        for tag,center in patches.items():
            GroundArt.draw(scene,tag,center,e.ground,now,e.slope)

    def ball(self, scene, ball, image):
        x,y = ball.body.position
        shadow(scene, x, ball.radius, moon=self.moon)
        if self.kick:
            # 沿球实际经过的折线等距插值，避免高速射门或低帧率时拖尾断成散点。
            tip = ball.body.position
            if ball.body.velocity.length > 24:
                dots = []
                spacing = ball.radius * 0.9
                gap = spacing
                for sample in self.trail:
                    segment = sample-tip
                    length = segment.length
                    while length >= gap and len(dots) < 7:
                        dots.append(tip+segment*(gap/length))
                        gap += spacing
                    if len(dots) == 7:
                        break
                    gap -= length
                    tip = sample
                fireball(scene, dots, ball.radius/15)
            if not self.trail or (ball.body.position-self.trail[0]).length >= 4:
                self.trail.appendleft(ball.body.position)
        else:
            self.trail.clear()
        stamp(scene,image,x,y)

    def players(self, scene, players, feet, active, result):
        # 进球和终场表情优先于道具效果。
        self.pond_x = None
        if self.show_result or result:
            faces = expressions(result)
        else:
            faces = expressions(self.pond_side,
                                1 in self.falls or (1,"Freeze") in active or (1,"Disable") in active,
                                2 in self.falls or (2,"Freeze") in active or (2,"Disable") in active)
        for side, (player, foot) in enumerate(zip(players,feet),1):
            x,y = player.body.position
            vx,vy = player.body.velocity
            base = y+player.radius
            scale = player.radius/36
            direction = 1 if side==1 else -1
            heads,shirt,shoe = ((ch.p1scaled,ch.shirtnew1,ch.foot1image) if side==1
                                else (ch.p2scaled,ch.shirtnew2,ch.foot2image))
            head = heads[3*faces[side-1]]
            if side in self.falls:
                center,started = self.falls[side]
                GroundArt.fall(scene,head,shirt,shoe,center,e.ground,direction,
                               self.ground_time-started,scale,e.slope,self.last_visible.get(side))
                continue
            if self.pond_fall and self.pond_fall[0]==side:
                _,center,age,duration = self.pond_fall
                self.pond_x = GroundArt.pond_fall(scene,head,shirt,shoe,center,e.ground,direction,
                                                  age,duration,(x,y),scale,e.slope)
                continue
            shadow(scene,x,40*scale,moon=self.moon)
            if (side,"Speedaug") in active and abs(vx)>12:
                speed_lines(scene,x,base,-1 if vx>0 else 1,scale)
            if (side,"Jumpaug") in active and vy < -12:
                for dx, length in ((-14,16),(0,27),(14,16)):
                    pygame.draw.line(scene, GOLD,(x+dx,base+4),(x+dx,base+length),3)
            fx,fy = foot.body.position
            lift = _player_lift(player, foot)
            self.last_visible[side] = player_art(
                scene,head,shirt,shoe,x,base,scale,direction,(fx,fy),e.slope,lift,
                (side,"Power") in active,(side,"Freeze") in active,(side,"Disable") in active)

    def finish(self, scene, players, active, streaker):
        if (0,"Streaker") in active:
            x,y = streaker.body.position
            shadow(scene, x, 31*f.pitch_zoom(),moon=self.moon)
            stamp(scene,_streaker(f.pitch_zoom()),x,y)
        for tag in ("Rain","Sand"):
            if (0,tag) in active:
                weather(scene,self.veil,tag,0,self.time)
        for side in (1,2):
            if (side,"Wind") in active:
                weather(scene,self.veil,"Wind",side,self.time)
        # 两人靠近时左右错开名牌，在边线处也保持可见。
        x1,x2 = (self.falls[i][0] if i in self.falls else
                 self.pond_x if i==self.pond_side and self.pond_x is not None else p.body.position.x
                 for i,p in enumerate(players,1))
        half = max(n.get_width() for n in self.names)//2+14
        if self.falls:
            half = max(half,60)
        gap = 2*half+6
        left = max(half,min(x1,x2))
        right = min(max(x1,x2),e.pitch_width-half)
        if right-left < gap:
            mid = min(max((x1+x2)/2,half+gap/2),e.pitch_width-half-gap/2)
            left,right = mid-gap/2,mid+gap/2
        for side,x in enumerate((left,right) if x1<=x2 else (right,left),1):
            player = ch.p1 if side==1 else ch.p2
            color = player.col
            if side in self.falls:
                _,started = self.falls[side]
                seconds = min(ABSENCE,max(0,ABSENCE-(self.ground_time-started)))
                ink = accent(color)
                cx,cy = round(x),round(e.ground_at(x))+53
                panel(scene,(cx-54,cy-18,108,36),ink,12)
                clock = pygame.Rect(cx-44,cy-11,22,22)
                pygame.draw.circle(scene,(52,73,95),clock.center,11,3)
                if seconds:
                    pygame.draw.arc(scene,ink,clock,math.pi/2,math.pi/2+math.tau*seconds/ABSENCE,3)
                player_tag(scene, f.side_label(self.numbers[side-1]), (cx-1,cy), 21, 31, ink)
                label(scene,f'{math.ceil(seconds)}"',(cx+33,cy),22,GOLD,32)
                continue
            highlighted = any(s==side and tag not in ("Wind","Biggoal","Slope") for s,tag in active)
            offset = 54 if side==self.pond_side and self.pond_x is not None else 40
            badge(scene,self.names[side-1],x,e.ground_at(x)+offset,highlighted,color,player.secondary)

