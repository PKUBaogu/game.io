# -*- coding: utf-8 -*-
"""
Created on Wed Mar 29 14:54:54 2023

@author: YuQirui
"""
def Red():
    return (255,0,0)
def Yellow():
    return (255,255,0)
def Green():
    return (0,255,0)
def Blue():
    return (0,0,255)
def Black():
    return (0,0,0)
def White():
    return (255,255,255,60)
def Grey():
    return (127,127,127)
def LightGrey(i):
    return (223,223,223,i) 

def Transparent(i):
    return (255,255,255,i) 

"""
Name = (R,G,B)
"""

#人物颜色
YuQirui = (255,128,0)
#YuQirui=(255,128,0)
def Panda(i):
    if i == 1:
        color = Blue()
    elif i == 2:
        color = Red()
    return color
LiuHanyuan=(244,0,2)
LiuYiding=(0,0,102)
TangMingchuan=(0,204,204)
ChenSixing=(255,244,153)
ZhaoMingrui= (204,0,0)
DaiWentao=(153,153,255)
WangZekai=(130,137,75)
ZhangZhichao=(176,196,222)
ZhuJunkai=(0,0,0)
ZhongShuling = (223,175,255)
WangYuxiang = (46,139,87)
FuPengyu = (128,0,128)
ZhangXu = (255,105,180)
CaoHaoyu = (255,255,0)

#球衣字体颜色
Barcelona = (206,0,134)
Barcelona2 = (0,42,255)

Brazil = (223,255,0)
Brazil2 = Blue()

Netherlands = (255,181,0)
Netherlands2 = White()

PSG_White = (235,235,235)
PSG_White_1 = (235,235,235)
PSG_White_2 = (235,235,235)
PSG_White2 = (0,0,155)
PSG_White_12 = (0,0,155)
PSG_White_22 = (0,0,155)

def daynight(num):
    if num == 1:
        col = Black()
    else:
        col = White()
    return col

def daynightlight(num):
    if num == 1:
        col = Blue()
    else:
        col = Yellow()
    return col