"""比赛和道具预览共用的 30° 坡面。side 表示抬高后球门所在的一侧。"""
from dataclasses import dataclass
from functools import lru_cache
import math
import pygame


ANGLE = math.radians(30)
GRADE = math.tan(ANGLE)


@dataclass(frozen=True)
class Ramp:
    side: int
    width: int
    ground: int
    run: int

    @property
    def direction(self):
        return -1 if self.side == 1 else 1

    @property
    def points(self):
        # 从中线起坡，球门下方保持水平，给最大尺寸的球门留出空间。
        edge = 0 if self.side == 1 else self.width
        mid = self.width/2
        top = self.ground-self.run*GRADE
        return [(mid,self.ground), (mid+self.direction*self.run,top),
                (edge,top), (edge,self.ground)]

    def rest_y(self, x, radius=0):
        """圆形碰撞体落地时的圆心高度。半径为零时返回草坪表面。"""
        u = (x-self.width/2)*self.direction
        if u >= self.run:
            offset = self.run*GRADE + radius
        elif u > self.run - radius*math.sin(ANGLE):
            # 圆心经过坡顶前先绕凸角转动，切点不再位于斜面上。
            offset = self.run*GRADE + math.sqrt(radius**2 - (self.run-u)**2)
        else:
            offset = max(radius, u*GRADE + radius/math.cos(ANGLE))
        return self.ground-offset

    def tilt(self, x, radius):
        """用球员脚下这一小段地面的切线，平滑过渡两端与水平草坪之间的夹角。"""
        half = radius*0.64
        rise = self.rest_y(x-half)-self.rest_y(x+half)
        return round(math.degrees(math.atan2(rise,2*half)))


@lru_cache(maxsize=10)
def field(base, ramp, moon=False, ice=None):
    """贴合斜面抬高原草坪、场线与月面，保留上方看台。"""
    width, height = base.get_size()
    horizon = ramp.ground-(27 if height<300 else 60)
    if ice is not None:
        base = base.copy()
        base.blit(ice, (0,horizon))
    scene = base.copy()
    face = (46,61,88) if moon or ice else (17,76,68)
    trim = (128,192,227) if moon or ice else (69,195,136)
    # 草坪保持原来的纵深，下面露出深色的侧面和两条镶边。
    for x in range(width):
        rise = round(ramp.ground-ramp.rest_y(x))
        if rise:
            scene.blit(base, (x,horizon-rise), (x,horizon,1,height-horizon))
            scene.fill(face, (x,height-rise,1,rise))
            scene.fill(trim, (x,height-rise,1,3))
            scene.fill((10,37,51), (x,height-rise+6,1,6))
    # 浅色接触线标出真实的 30° 反弹面。
    pygame.draw.lines(scene, (211,249,245), False, ramp.points[:3], 2)
    return scene


def icon(positive):
    # 与原道具相同的八角星及银边，白箭头与坡面平行。
    tile = pygame.Surface((300,300), pygame.SRCALPHA)
    for radius, color in ((150,(190,190,190)),(135,(0,176,80) if positive else (192,0,0))):
        points = []
        for i in range(16):
            r = radius if i%2 == 0 else radius*0.78
            points.append((150+r*math.cos(i*math.pi/8),150+r*math.sin(i*math.pi/8)))
        pygame.draw.polygon(tile, color, points)
    dark = (16,42,63)
    pygame.draw.polygon(tile, dark, [(62,206),(238,104),(238,215),(62,215)])
    pygame.draw.lines(tile, (255,245,185), False, [(61,204),(238,102)], 12)
    pygame.draw.line(tile, (95,218,213), (171,181), (210,159), 9)
    pygame.draw.line(tile, (95,218,213), (190,193), (210,182), 9)
    pygame.draw.polygon(tile, (255,255,255),
                        [(65,153),(162,97),(151,78),(216,75),(182,131),(171,113),(74,169)])
    if positive:
        tile = pygame.transform.flip(tile, True, False)
    return pygame.transform.smoothscale(tile,(100,100))
