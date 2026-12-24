"""赛事名单与捧杯仪式。动画使用独立时钟和随机数，不影响赛果。"""
import math
import random

import pygame

from Functions import Button, Character, Config, Display, Environment, GoalSound, Language, PlayerArt
from Functions import FieldArt as art, Trophies
from Functions.TournamentFaces import reserves


__all__ = ("reserves", "celebrate")
_GOLD = (255, 212, 77)
_CREAM = (255, 243, 176)
_BRONZE = (172, 100, 31)
_INK = (9, 21, 43)
_CENTER = Environment.pitch_width // 2
_V = pygame.Vector2


def _progress(value):
    p = min(1, max(0, value))
    return p*p*(3-2*p)


def _star(scene, x, y, r, points=5, color=_GOLD):
    vertices = []
    for i in range(2*points):
        radius = r if i % 2 == 0 else r*(.46 if points == 5 else .24)
        a = i*math.pi/points
        vertices.append((round(x+radius*math.sin(a)), round(y-radius*math.cos(a))))
    pygame.draw.polygon(scene, color, vertices)


def _laurel(scene):
    # 在舞台两侧布置相向的金色月桂。每片叶子沿枝条切线展开。
    for sign in (-1, 1):
        stem = [_V(_CENTER+sign*(150+126*math.sin(t/14*1.85)),
                   552-350*t/14) for t in range(15)]
        pygame.draw.lines(scene, _BRONZE, False, stem, 5)
        pygame.draw.lines(scene, _GOLD, False, stem, 2)
        for i in range(14):
            for direction in (-1, 1):
                axis = (stem[i+1]-stem[i]).normalize().rotate(direction*37)
                base = stem[i]
                tip = base+axis*(46-i)
                center = base.lerp(tip, .47)
                spread = axis.rotate(90)*(9-i*.24)
                points = [base, center+spread, tip, center-spread]
                pygame.draw.polygon(scene, _GOLD, points)
                pygame.draw.polygon(scene, _CREAM, points[:3])


def _stadium(player, europe=False):
    if europe:
        from Functions import ChampionsTheme
        background = ChampionsTheme.background().copy()
    else:
        background = art.stands(Environment.bgnum).copy()
        background.fill((112, 137, 161), special_flags=pygame.BLEND_RGB_MULT)
    glow = pygame.transform.smoothscale(art.spotlight(player.col), (830, 602))
    art.stamp(background, glow, _CENTER, 381)
    rays = pygame.Surface(background.get_size(), pygame.SRCALPHA)
    for step in range(-8, 9):
        edge = _V(_CENTER, 503)+_V(0, -970).rotate(step*12)
        pygame.draw.polygon(rays, (*_CREAM, 12), [(_CENTER, 503), edge+_V(-50, 0), edge+_V(50, 0)])
    background.blit(rays, (0, 0))
    _laurel(background)
    # 深色台座上沿的高光映出球员的落点。
    for y, h, color in ((503, 83, _BRONZE), (499, 82, _GOLD), (494, 80, _INK),
                        (485, 72, _GOLD), (485, 67, _CREAM), (489, 64, (50, 80, 103))):
        pygame.draw.ellipse(background, color, (309, y, 432, h))
    return background


def _title(text):
    font = Button.GameFont(Config.font, 89)
    label = font.render(text, True, art.WHITE)
    label = label.subsurface(label.get_bounding_rect()).copy()
    w, h = label.get_size()
    shadow = font.render(text, True, _BRONZE)
    shadow = shadow.subsurface(shadow.get_bounding_rect())
    for y in range(h):
        ink = art.mix(_CREAM, _GOLD, y/max(1, h-1))
        label.fill(ink, (0, y, w, 1), pygame.BLEND_RGB_MULT)
    image = pygame.Surface((w+240, h+8), pygame.SRCALPHA)
    image.blit(shadow, (120, 5))
    image.blit(label, (120, 0))
    for sign in (-1, 1):
        for i, radius in enumerate((19, 13, 8)):
            x = image.get_width()//2+sign*(w/2+36+i*36)
            _star(image, x, h/2, radius)
    return image


def _banner(scene, player, kit, top):
    for sign in (-1, 1):
        x = _CENTER+230*sign
        pygame.draw.polygon(scene, _BRONZE, [(x, top+15), (x+sign*101, top+15),
                            (x+sign*80, top+43), (x+sign*101, top+71), (x, top+71)])
    art.panel(scene, (272, top, 506, 72), _CREAM, 8, _GOLD)
    art.label(scene, player.display_name, (_CENTER, top+36), 52, _INK, 468)
    art.label(scene, kit.nick if Config.shirt_names else kit.display_name, (_CENTER, top+99), 27, art.WHITE, 560)


def _arm(scene, shoulder, elbow, wrist, sleeve):
    # 细斜线在两倍分辨率上绘制，避免举杯时手臂边缘闪烁。
    points = (shoulder, elbow, wrist)
    left, top = (min(axis)-20 for axis in zip(*points))
    width, height = (max(axis)-min(axis)+40 for axis in zip(*points))
    canvas = pygame.Surface((width*2, height*2), pygame.SRCALPHA)
    shoulder, elbow, wrist = (((x-left)*2, (y-top)*2) for x, y in points)
    for color, thick in ((_INK, 23), (sleeve, 16), (art.WHITE, 8)):
        pygame.draw.lines(canvas, color, False, (shoulder, elbow, wrist), thick*2)
        pygame.draw.circle(canvas, color, elbow, thick)
    pygame.draw.circle(canvas, _INK, wrist, 38)
    pygame.draw.circle(canvas, (183, 209, 217), wrist, 30)
    pygame.draw.circle(canvas, art.WHITE, (wrist[0]-2, wrist[1]-6), 24)
    scene.blit(pygame.transform.smoothscale(canvas, (width, height)), (left, top))


class _Ceremony:
    def __init__(self, player, kit, subtitle, europe=False):
        player = Character.identity(player, kit)
        self.player, self.kit, self.subtitle = player, kit, subtitle
        self.title = _title("冠  军" if Language.current == "zh" else "CHAMPION")
        self.stage = _stadium(player, europe)
        self.trophy = Trophies.selected
        self.head = Character.portrait(player.sides[0][1], (148, 166))
        self.shirt = PlayerArt.match_kit(kit, 2.12, 1.86)
        self.spacing = PlayerArt.portrait_spacing(self.head, self.shirt, 121)
        self.foot = Character.shoe_image(1, False, False)
        self.sleeve = art.accent(kit.colors[0])
        palette = (_GOLD, _CREAM, art.MINT, art.WHITE, (242, 89, 112), art.accent(player.col))
        rng = random.Random(712)
        self.streamers = [(rng.randrange(1050), rng.randrange(910), rng.uniform(104, 240),
                           rng.uniform(2, 7), rng.choice(palette)) for _ in range(208)]
        self.bursts = [(t, x, rng.randint(150, 355), rng.choice(palette))
                       for t, x in ((.2, 168), (.4, 850), (1.48, 912), (1.6, 104),
                                    (2.4, 202), (3.1, 884), (3.8, 137), (4.8, 910), (5.6, 154))]

    def _fireworks(self, scene, t):
        for start, x, y, color in self.bursts:
            age = t-start
            if not 0 < age < 1.25:
                continue
            origin = _V(x, y+72*age**2)
            distance = 128*(1-math.exp(-3*age))
            for i in range(42):
                direction = _V(0, distance*(1-.17*(i % 3))).rotate(i*360/42)
                tip = origin+direction
                pygame.draw.line(scene, color, origin+direction*(.78+.17*age), tip, 2 if age < .8 else 1)
                if age < .82:
                    pygame.draw.circle(scene, _CREAM, tip, 2)

    def _confetti(self, scene, t):
        for x, y, speed, spin, color in self.streamers:
            angle = spin*t+x
            px = x+32*math.sin(angle*.47)
            py = (y+t*speed) % 910-145
            if 0 < py < 700 and (abs(px-_CENTER) > 296 or 173 < py < 559):
                offset = _V(0, 5).rotate(angle*32)
                pos = _V(px, py)
                pygame.draw.line(scene, color, pos-offset, pos+offset, round(1+3*abs(math.cos(angle))))

    def draw(self, scene, t):
        scene.blit(self.stage, (0, 0))
        self._fireworks(scene, t % 6.85)
        self._confetti(scene, t)
        # 奖杯先在屏幕正中显现，再与入场的获胜者一起举起。
        entry = _progress((t-.83)/.75)
        lift = _progress((t-1.48)/.47)
        age = max(0, t-1.58)
        # 每跳留出短暂的触地时间，落地再蹬起。脚下的影子随离地高度收缩。
        step = min(1, age % .82 / .71)
        hop = 4*step*(1-step)*(34 if age < .82 else 29)
        x = round(474+4*math.sin(age*6))
        base = round(524-hop+445*(1-entry))
        wrist = (x+135, round(base-83-74*lift+5*math.sin(age*5)))
        inset = round(hop*.85)
        pygame.draw.ellipse(scene, _INK, (388+inset, 513, 228-2*inset, 21))
        if entry > 0:
            clip = scene.get_clip()
            scene.set_clip((0, 0, scene.get_width(), 532))
            PlayerArt.legs(scene, self.foot, (x, base-72), 2, 1, (x+56, base-11-hop*.5))
            _arm(scene, (x-47, base-88), (x-94, base-73),
                 (x-114, round(base-115-22*math.sin(age*7))), self.sleeve)
            _arm(scene, (x+48, base-88), (x+103, base-78-round(19*lift)), wrist, self.sleeve)
            PlayerArt.neck(scene, self.head, self.shirt, (x, base-82), self.spacing)
            art.stamp(scene, self.shirt, x, base-82)
            art.stamp(scene, self.head, x, base-82-self.spacing)
            scene.set_clip(clip)
        h = round(88+268*_progress(t/.64)-157*entry)
        cup_x = round(_CENTER+(wrist[0]-_CENTER)*entry)
        cup_y = round(365+(wrist[1]-h*.41-365)*entry-53*math.sin(math.pi*entry))
        art.stamp(scene, art.spotlight(Trophies.SILVER if self.trophy else _GOLD), cup_x, cup_y)
        art.stamp(scene, Trophies.cup(h, self.trophy, t), cup_x, cup_y)
        offset = round(210*(1-_progress(t/.61)))
        art.label(scene, self.subtitle, (_CENTER, 48-offset), 33, art.MINT, 800)
        art.stamp(scene, self.title, _CENTER, 118-offset)
        banner_top = 574+round(188*(1-_progress((t-.58)/.57)))
        _banner(scene, self.player, self.kit, banner_top)
        skip = "点击或按空格继续" if Language.current == "zh" else "Click or press Space to continue"
        art.label(scene, skip, (_CENTER, banner_top+142), 20, (180, 204, 229), 610)


def celebrate(player, kit, subtitle, europe=False):
    """不依赖当前玩家站位，可为模拟决出的电脑冠军播放相同的仪式。"""
    scene = Display.open_page((Environment.pitch_width, Environment.pitch_height))
    ceremony = _Ceremony(player, kit, subtitle, europe)
    clock = pygame.time.Clock()
    start = pygame.time.get_ticks()
    cheer = None
    lifted = False
    while True:
        elapsed = (pygame.time.get_ticks()-start)/1000
        for event in Display.events():
            if event.type == pygame.QUIT:
                pygame.quit()
                raise SystemExit
            if ((event.type == pygame.KEYDOWN and not getattr(event, "repeat", False) and event.key in
                 (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_ESCAPE, pygame.K_SPACE))
                    or (event.type == pygame.MOUSEBUTTONDOWN and event.button == 1)):
                if cheer:
                    cheer.fadeout(220)
                return
        if not lifted and elapsed > 1.6:
            cheer = GoalSound.finish(1, 0)
            lifted = True
        ceremony.draw(scene, elapsed)
        Display.present()
        clock.tick(60)
