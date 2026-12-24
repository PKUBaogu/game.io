"""Moonwalk 的照片纹理、星空和道具徽章。照片为 NASA / Bill Anders 的 Earthrise。"""
from functools import lru_cache
import math
import random

import pygame


GRAVITY_SCALE = 1 / 3
SHADOW = (36, 45, 72)


@lru_cache(maxsize=1)
def _textures():
    # 一张原始照片同时提供地球和月表的纹理。校平月面，便于球门和场线对齐。
    photo = pygame.image.load("Resources/Background/Earthrise.jpg")
    earth = photo.subsurface((910, 266, 380, 380)).copy()
    strip = pygame.transform.rotozoom(photo.subsurface((28,800,1310,390)), 6.9, 1)
    cx, cy = strip.get_rect().center
    terrain = strip.subsurface((cx-599, cy-106, 1198, 210)).copy()
    return earth, terrain


def _landscape(width, height, top, planet, diameter):
    scene = pygame.Surface((width,height))
    earth, terrain = _textures()
    horizon = top+round((height-top)*0.18)
    for y in range(min(height,horizon+48)):
        k = min(1,y/horizon)**4
        pygame.draw.line(scene,(5+int(11*k),10+int(34*k),30+int(60*k)),(0,y),(width,y))
    # 独立随机源，让星空与掉落位置、发球速度互不影响。
    rng = random.Random(19681224)
    for i in range(width*horizon//1040):
        x, y = rng.randrange(width), rng.randrange(horizon)
        if math.dist((x,y),planet) < diameter*0.42:
            continue
        lum = rng.randint(75,224)
        color = (lum-22,lum,min(255,lum+40))
        if i % 31 == 0:
            pygame.draw.line(scene, (57,86,142), (x-2,y), (x+2,y))
            pygame.draw.line(scene, (57,86,142), (x,y-2), (x,y+2))
        scene.set_at((x,y),color)
    globe = pygame.transform.smoothscale(earth,(diameter,diameter))
    scene.blit(globe,globe.get_rect(center=planet),special_flags=pygame.BLEND_RGB_MAX)
    ground = pygame.transform.smoothscale(terrain,(width,height-top))
    ground.fill((147,164,191),special_flags=pygame.BLEND_RGB_MULT)
    scene.blit(ground,(0,top),special_flags=pygame.BLEND_RGB_MAX)
    return scene


def icon():
    # 与其他全场道具保持同样的八角星轮廓，内圈展示太空、地球和月面。
    tile = pygame.Surface((200,200), pygame.SRCALPHA)
    for radius, color in ((100,(224,226,230)),(90,(255,243,44))):
        points = []
        for i in range(16):
            r = radius if i%2==0 else radius*0.78
            points.append((100+round(r*math.cos(i*math.pi/8)),100+round(r*math.sin(i*math.pi/8))))
        pygame.draw.polygon(tile,color,points)
    photo = _landscape(128,128,69,(65,45),83)
    mask = pygame.Surface((128,128),pygame.SRCALPHA)
    pygame.draw.circle(mask,"white",(64,64),64)
    mask.blit(photo,(0,0),special_flags=pygame.BLEND_RGB_MULT)
    tile.blit(mask,(36,36))
    return pygame.transform.smoothscale(tile,(100,100))


def field(width, height, ground, training=False):
    mini = height < 300
    if mini:
        top, planet, diameter = 86, (width*2//3,54), 100
    elif training:
        top, planet, diameter = 458, (755,407), 207
    else:
        top, planet, diameter = 458, (728,253), 248
    scene = _landscape(width,height,top,planet,diameter)

    # 月海中的环形山随距离缩小，近景保留月壤和场线。
    horizon = top+round((height-top)*0.25)
    depth = ground-horizon
    bowls = pygame.Surface((2*width,2*height),pygame.SRCALPHA)
    for u,v,r in ((.08,.18,.04),(.29,.05,.018),(.38,.24,.058),(.65,.12,.039),
                  (.85,.32,.065),(.56,.38,.02),(.14,.52,.04),(.71,1.54,.078),(.04,1.36,.035)):
        rect = pygame.Rect(0,0,int(width*r*4),max(6,int(depth*r*7.3)))
        rect.center = round(2*u*width),round(2*(horizon+v*depth))
        pygame.draw.ellipse(bowls,(187,203,229,84),rect.inflate(5,4))
        pygame.draw.ellipse(bowls,(22,30,60,100),rect)
        for i in range(1,9):
            inner = rect.inflate(-i*rect.w//30,-i*rect.h//18)
            inner.move_ip(-i*rect.w//75,i*rect.h//29)
            pygame.draw.ellipse(bowls,(24+i*18,36+i*18,62+i*18,96-i*4),inner)
    scene.blit(pygame.transform.smoothscale(bowls,(width,height)),(0,0))
    return scene
