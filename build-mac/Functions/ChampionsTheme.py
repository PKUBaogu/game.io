"""欧洲冠军联赛蓝色舞台。共用一个缓存背景，普通锦标赛保留自己的看台。"""
from functools import lru_cache
from math import pi, cos, sin
from random import Random

import pygame

WHITE = (250, 253, 255)
ICE = (187, 225, 255)
INK = (4, 15, 68)
DEEP = (6, 27, 98)
BLUE = (12, 52, 153)
RIM = (65, 128, 229)
BRIGHT = (24, 97, 235)
CYAN = (104, 226, 255)
SELECT = (20, 81, 196)


def star(surface, cx, cy, r, angle, color):
    pts = [(cx+r*cos(angle+i*2*pi/5), cy+r*sin(angle+i*2*pi/5)) for i in range(5)]
    inner = [(cx+.39*r*cos(angle+(i+.5)*2*pi/5), cy+.39*r*sin(angle+(i+.5)*2*pi/5)) for i in range(5)]
    pygame.draw.polygon(surface, color, [p for pair in zip(pts,inner) for p in pair])


@lru_cache(maxsize=1)
def background():
    # 先在低分辨率画各个光源，再平滑拉到画布大小。
    small = pygame.Surface((210,150))
    for y in range(150):
        for x in range(210):
            a = 1/(1+((x-40)/43)**2+((y-38)/64)**2)
            b = 1/(1+((x-208)/40)**2+((y-100)/47)**2)
            c = 1/(1+((x-125)/92)**2+((y-158)/13)**2)
            small.set_at((x,y), (int(3+7*a+40*b), int(9+45*a+16*b+62*c), int(53+139*a+149*b+96*c)))
    scene = pygame.transform.smoothscale(small,(1050,750))
    rng = Random(72)
    for _ in range(450):
        x,y = rng.randrange(1050),rng.randrange(750)
        amount = rng.random()**4
        scene.set_at((x,y), (int(32+165*amount),int(80+150*amount),int(178+65*amount)))
    foil = pygame.Surface((2100,1500), pygame.SRCALPHA)
    for x,y,r,angle in ((67,159,210,-.51),(979,166,160,-1.25),(861,520,324,-1.1),
                        (158,674,218,-1.7),(473,248,130,-.38)):
        star(foil,2*x,2*y,2*r,angle,(105,177,255,22))
    for direction in (-1,1):
        for k in range(11):
            curve = []
            for x in range(-4,1060,3):
                u = (x if direction>0 else 1050-x)/1050
                y = 730-520*(u-1)**2+k*(2+16*(1-u)**2)-20*direction
                curve.append((2*x,round(y*2)))
            pygame.draw.lines(foil,(87,177,255,97 if not k else 33),False,curve,3 if not k else 1)
    scene.blit(pygame.transform.smoothscale(foil,scene.get_size()),(0,0))
    return scene


@lru_cache(maxsize=8)
def arena(w, h):
    from Functions import FieldArt
    image = pygame.Surface((w,h), pygame.SRCALPHA)
    stamp = pygame.transform.smoothscale(FieldArt.spotlight((59,141,255)),(w,h))
    image.blit(stamp,(0,0))
    ring = pygame.Surface((w*2,h*2), pygame.SRCALPHA)
    for j in range(8):
        a = pi/4*j - .22
        radius = min(w,h)*.79
        x,y = w+radius*cos(a), h+radius*sin(a)
        star(ring,x,y,radius*.22,a,(175,222,255,72))
    image.blit(pygame.transform.smoothscale(ring,(w,h)),(0,0))
    return image
