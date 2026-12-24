# -*- coding: utf-8 -*-
"""
Created on Sun Apr  2 21:49:23 2023

@author: YuQirui
"""
import math
import pymunk
import pygame
import random
from Functions import Color
from Functions import Ball
from Functions import Config as f


gravity = 70
# MatchArt 使用 10 对应足球，11..14 对应球员，20 对应场内障碍。
SURFACE = 21
GOAL_FRAME = 22

pitch_width = 1050
pitch_height = 750
ground = 650
slope = None


def ground_at(x, radius=0):
    return slope.rest_y(x, radius) if slope else ground-radius

def goal_posts(zoom):
    """边墙厚度固定，墙内侧到门柱的距离与球员同比例缩放。"""
    depth = 10 + round(115 * zoom)
    return depth, pitch_width - depth


# 在原图拼接缝的局部坐标中，左门两根立柱的脚点为 (67, 195) 和 (-6, 247)。
# 草坪在图内 y=224 处经过物理门线。两脚的连线及其镜像给出整条白线。
GOAL_PERSPECTIVE = (67 + 6) / (247 - 195)
GOAL_ANCHOR = 67 - (224 - 195) * GOAL_PERSPECTIVE
PREVIEW_POST = 78


def goal_position(side, front, image, bar, top, scale):
    """用共同拼接缝对齐球网两层，缩放时只做一次像素取整。"""
    seam = round(bar + (-1 if side == 1 else 1) * GOAL_ANCHOR * scale)
    x = seam if (side == 1) == front else seam - image.get_width()
    # 贴图底端不满一像素时向草坪方向取整，避免在坡顶露出空隙。
    return x, math.ceil(top - 14*scale)


bar1, bar2 = goal_posts(1)
goalline1 = bar1 - Ball.ballr
goalline2 = bar2 + Ball.ballr

floor = (1050,20,0,ground)
environ = [(1050,10,0,0),(10,ground,0,0),(10,ground,1040,0)]
environtri1 = [[(10,10),(10,160),(160,10)],[(890,10),(1040,160),(1040,10)]]
environtri2 = [None, None]

fel = 0.4
ffr = 2.5
bel = 0.5
bfr = 2
eel = 0.3
efr = 0
gel = 0.1

BACKGROUNDS = ("Background1.png", "Background2.png",
               "Stadium1Day.png", "Stadium1Night.png",
               "Stadium2Day.png", "Stadium2Night.png",
               "Stadium3Day.png", "Stadium3Night.png")
bgtotal = len(BACKGROUNDS)
# 仅由赛事分配，不参与菜单、主场编辑器和普通随机背景的循环。
FINAL_BACKGROUNDS = (bgtotal + 1, bgtotal + 2)
bgnum = random.randint(1,bgtotal)


def background(number):
    """所有界面使用同一视角，按原有球场尺寸对齐看台和草坪地平线。"""
    if number in FINAL_BACKGROUNDS:
        from Functions import FinalStadium
        return FinalStadium.render(night=number == FINAL_BACKGROUNDS[1])
    image = pygame.image.load("Resources/Background/"+BACKGROUNDS[number-1])
    if image.get_size() != (pitch_width,pitch_height):
        image = pygame.transform.smoothscale(image,(pitch_width,pitch_height))
    return image


pitchimage = background(bgnum)

g1b = pygame.image.load("./Resources/goal1back.png")
g2b = pygame.image.load("./Resources/goal2back.png")
g1f = pygame.image.load("./Resources/goal1front.png")
g2f = pygame.image.load("./Resources/goal2front.png")


def goal_geometry(side, scale, ramp=None, zoom=None):
    """给比赛和射门图共用的门框、门内挡板与顶棚坐标。计算时不改动当前场地。"""
    height, radius = 210 * scale, 8 * scale
    if zoom is None:
        zoom = f.pitch_zoom()
    wall = 10 if side == 1 else pitch_width-10
    bar = goal_posts(zoom)[side-1]
    inset = wall + (75 if side == 1 else -75)*zoom
    top = (ramp.rest_y(bar) if ramp else ground) - height
    back = [(wall, top), (wall, top+140*scale), (inset, top)]
    roof = [(wall, top-10*zoom), (wall, top), (bar, top)]
    return height, radius, top, back, roof


def set_goal(side, scale):
    """scale 为包含场地缩放的绘制倍率。道具只改变门高和贴图，不平移门线。"""
    global bar1, bar2, goalline1, goalline2
    global goal1scale, goal2scale, goal_height1, goal_height2, gh1, gh2
    global barr1, barr2, barheight1, barheight2, environgoal1, environgoal2
    global goal1back, goal1front, goal2back, goal2front
    bar1, bar2 = goal_posts(f.pitch_zoom())
    goalline1, goalline2 = bar1 - Ball.radius(), bar2 + Ball.radius()
    height, radius, top, back, roof = goal_geometry(side, scale, slope)
    environtri2[side-1] = back

    def scaled(image):
        return pygame.transform.smoothscale(image, (round(image.get_width()*scale),
                                                   round(image.get_height()*scale)))
    if side == 1:
        goal1scale, goal_height1, gh1 = scale, height, top
        barr1, barheight1, environgoal1 = radius, top+radius, roof
        goal1back, goal1front = scaled(g1b), scaled(g1f)
    else:
        goal2scale, goal_height2, gh2 = scale, height, top
        barr2, barheight2, environgoal2 = radius, top+radius, roof
        goal2back, goal2front = scaled(g2b), scaled(g2f)


set_goal(1, 1)
set_goal(2, 1)


def net_at(x, y, radius):
    """整球越过门框靠球网一侧的边缘才算进门。返回球门侧，不改变点球站位。"""
    if x + radius <= bar1 - barr1 and y >= gh1:
        return 1
    if x - radius >= bar2 + barr2 and y >= gh2:
        return 2
    return 0


#定义多边形(环境)
def rect(m,n,x,y,el,fr,space):
    body = pymunk.Body(body_type=pymunk.Body.STATIC)
    shape = pymunk.Poly.create_box(body,size=(m,n))
    body.position = (x+m/2,y+n/2)
    shape.elasticity = el
    shape.friction = fr
    space.add(body,shape)
    return shape

def triangle(points,el,fr,space):
    body = pymunk.Body(body_type=pymunk.Body.STATIC)
    shape = pymunk.Poly(body,points)
    shape.elasticity = el
    shape.friction = fr
    space.add(body,shape)
    return shape

def circ(x,y,r,el,fr,space):
    body = pymunk.Body(body_type=pymunk.Body.STATIC)
    shape = pymunk.Circle(body,r)
    body.position = x,y
    shape.elasticity = el
    shape.friction = fr
    space.add(body,shape)
    return shape       

def ready(pitch,rectset):
    pitch.blit(pitchimage,(0,0))
    pygame.draw.line(pitch,Color.White(),(155+28,612-20),(85-70,662+50),8)
    pygame.draw.line(pitch,Color.White(),(1050-155-28,612-20),(1050-85+70,662+50),8)
    pygame.draw.line(pitch,Color.White(),(155+28,612-20),(1050-155-28,612-20),6)
    pygame.draw.line(pitch,Color.White(),(85-70,662+50),(1050-85+70,662+50),8)
    pygame.draw.line(pitch,Color.White(),(525,612-20),(525,662+50),8)
    for loc in rectset:
        pygame.draw.rect(pitch,Color.Black(),pygame.Rect(loc[2],loc[3],loc[0],loc[1]))
    for i in range(len(environtri1)):
        pygame.draw.polygon(pitch,Color.Black(),environtri1[i])
    pygame.draw.polygon(pitch,Color.Black(),environgoal1)
    pygame.draw.polygon(pitch,Color.Black(),environgoal2)
