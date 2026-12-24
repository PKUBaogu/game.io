"""黄色场地道具图标，沿用全场道具的银边八角星。"""
import math

import pygame

TAGS = ("Pit", "Mud", "Pond")


def icon(tag):
    tile = pygame.Surface((300,300),pygame.SRCALPHA)
    for radius,color in ((150,(190,190,190)),(135,(255,239,0))):
        points = []
        for i in range(16):
            r = radius if i%2==0 else .78*radius
            points.append((150+r*math.cos(i*math.pi/8),150+r*math.sin(i*math.pi/8)))
        pygame.draw.polygon(tile,color,points)
    outline = (15,34,54)
    if tag=="Pit":
        pygame.draw.ellipse(tile,outline,(49,133,202,83))
        pygame.draw.ellipse(tile,(68,82,101),(57,141,186,63))
        pygame.draw.ellipse(tile,(3,6,12),(62,157,176,52))
        # 朝洞内的下落箭头。
        pygame.draw.polygon(tile,outline,[(123,58),(177,58),(177,110),(215,110),
                                         (150,181),(85,110),(123,110)])
        pygame.draw.polygon(tile,(247,250,255),[(134,69),(166,69),(166,120),(190,120),
                                                (150,163),(110,120),(134,120)])
    elif tag=="Mud":
        pygame.draw.polygon(tile,outline,[(61,99),(126,80),(206,91),(241,159),
                                         (213,208),(145,232),(70,199),(51,143)])
        for color,piece in (
                ((185,102,47),[(69,107),(119,92),(131,125),(107,149),(62,138)]),
                ((145,68,35),[(137,92),(197,102),(211,128),(177,166),(140,123)]),
                ((215,135,71),[(64,151),(107,162),(124,211),(80,190)]),
                ((124,53,31),[(118,158),(136,136),(167,173),(146,218),(136,215)]),
                ((197,102,46),[(181,179),(219,144),(228,159),(204,198),(162,214)])):
            pygame.draw.polygon(tile,color,piece)
        pygame.draw.line(tile,(255,193,125),(74,112),(108,102),6)
        pygame.draw.line(tile,(255,193,125),(151,102),(190,109),6)
    else:
        pygame.draw.rect(tile,outline,(68,72,164,163),border_radius=17)
        pygame.draw.rect(tile,(77,202,252),(79,83,142,141),border_radius=9)
        for y in (111,148,185):
            points=[(91+i,y+round(9*math.sin(i*math.pi/30))) for i in range(0,121,3)]
            pygame.draw.lines(tile,(12,116,190),False,[(x,h+7) for x,h in points],12)
            pygame.draw.lines(tile,(233,254,255),False,points,10)
    return pygame.transform.smoothscale(tile,(100,100))
