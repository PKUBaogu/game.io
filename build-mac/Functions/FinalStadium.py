"""四强专用球场。双倍分辨率绘制看台，另行叠加照明、球迷人浪和手臂动作。"""
from functools import lru_cache
from math import sin, tau
from random import Random

import pygame as pg

WIDTH, HEIGHT = 2100, 1500
MID = WIDTH // 2


def _mix(a, b, weight):
    return tuple(round(x + (y-x)*weight) for x,y in zip(a,b))


def _glow(surface, x, y, width, height, color, strength):
    light = pg.Surface((160, 160), pg.SRCALPHA)
    for r in range(80,0,-1):
        pg.draw.circle(light, (*color, round(strength*(1-r/80)**2)), (80,80), r)
    surface.blit(pg.transform.smoothscale(light, (width,height)), (x-width//2,y-height//2))


def _sky(surface, night):
    top, horizon = ((14,16,60),(92,95,201)) if night else ((35,151,244),(146,226,255))
    for y in range(740):
        pg.draw.line(surface,_mix(top,horizon,y/740),(0,y),(WIDTH,y))
    rng = Random(441)
    if night:
        _glow(surface,500,420,1900,850,(97,56,213),130)
        _glow(surface,1490,390,800,400,(132,192,255),85)
        for _ in range(440):
            x,y = rng.randrange(WIDTH),rng.randrange(550)
            pg.draw.circle(surface,(161,193,250),(x,y),rng.choice((1,1,1,2)))
        moon = pg.Surface((100,100),pg.SRCALPHA)
        pg.draw.circle(moon,(236,244,255),(50,50),40)
        pg.draw.circle(moon,(0,0,0,0),(67,35),38)
        surface.blit(moon,(1420,283))
        return
    # 远处轻薄的层云和阳光，不在空中绘制容易和足球混淆的小圆形太阳。
    _glow(surface,1480,309,1220,850,(255,249,197),198)
    for x,y,r in ((383,305,84),(676,394,104),(1150,482,60),(1840,294,67)):
        for i in range(8):
            size = int(r*(.25+sin(i*.42)*rng.uniform(.48,1.03)))
            cx = x+round((i-4)*r*.46)
            pg.draw.ellipse(surface,(232,250,255),(cx-size,y-size,2*size,size*1.35))
        pg.draw.ellipse(surface,(208,243,252),(x-3*r,y-20,r*6,48))
    for _ in range(32):
        x,y=rng.randrange(WIDTH),rng.randrange(245,528)
        pg.draw.ellipse(surface,(193,235,249),(x,y,rng.randrange(60,300),rng.randrange(2,8)))


def _arc(x, y, rise):
    """俯视椭圆看台的远端沿两侧抬高。"""
    t = (x-MID)/MID
    return y - round(rise*(.79*t*t + .21*t**4))


def _band(surface, y, rise, depth, color):
    edge = [(x,_arc(x,y,rise)) for x in range(0,WIDTH+1,14)]
    pg.draw.polygon(surface,color,edge+[(x,v+depth) for x,v in reversed(edge)])


def _roof(surface, night):
    shade = (17,36,78) if night else (40,85,115)
    steel = (66,105,164) if night else (154,195,205)
    rim = (131,200,250) if night else (255,248,219)
    deck = (61,54,144) if night else (208,226,229)
    # 环形顶篷及下部横梁。近处的横梁在画面两端张开，远处只露出一截。
    for x in range(-110,WIDTH+110,80):
        outer, inner = x, MID + (x-MID)*1.13
        a = (outer, _arc(outer,524,365))
        b = (outer+80, _arc(outer+80,524,365))
        c = (inner+91,_arc(inner+91,647,262))
        d = (inner,_arc(inner,647,262))
        pg.draw.polygon(surface,shade,[a,b,c,d])
        pg.draw.line(surface,steel,a,d,4)
        pg.draw.line(surface,steel,b,d,2)
        pg.draw.line(surface,shade,d,(d[0],d[1]+88),10)
        pg.draw.line(surface,steel,d,(d[0],d[1]+88),3)
    for y,r,h,c in ((626,254,15,steel),(631,254,11,shade),(599,277,11,steel),(601,277,7,shade),
                    (501,365,60,deck),(500,365,7,rim),(511,365,5,steel),(553,365,30,shade),
                    (558,365,5,steel),(577,365,4,rim)):
        _band(surface,y,r,h,c)
    for i in range(-14,15):
        x = MID+i*79
        y = _arc(x,500,365)
        pg.draw.line(surface,steel,(x,y),(x+(x-MID)*.014,y+53),3)
        # 透视屋面上的三角骨架。
        if i%2:
            right=x+158
            tip=(x+79,_arc(x+79,455,341))
            for pos in (x,right):
                pg.draw.line(surface,rim,(pos,_arc(pos,503,365)),tip,4)
            pg.draw.line(surface,steel,tip,(x+79,_arc(x+79,499,365)),3)
    for i in range(-7,8):
        x=MID+i*151
        y=_arc(x,575,365)
        group=pg.Surface((119,36),pg.SRCALPHA)
        pg.draw.rect(group,(19,38,66),group.get_rect(),border_radius=5)
        for k in range(9):
            for yy in (10,24):
                pg.draw.circle(group,(51,81,118) if night else (107,146,165),(11+12*k,yy),5)
        tilt = 32*(x-MID)/MID
        group=pg.transform.rotozoom(group,tilt,1)
        surface.blit(group,group.get_rect(center=(x,y)))


def _flag(surface, x, y, size, color, flip, stripe=(216,227,244)):
    """以旗杆为基准，沿布面画出迎风起伏的两条色带。"""
    s = -1 if flip else 1
    pg.draw.line(surface,(119,144,167),(x,y),(x,y-size),3)
    for dx in range(size):
        t = dx/size
        top = y-size+round(sin(t*tau)*size*.075)
        ink = stripe if (.42<t<.60) else color
        weight = .28*(1+sin(t*tau+1))*.5
        pg.draw.line(surface,_mix(ink,(33,45,75),weight),(x+dx*s,top),(x+dx*s,top+size*.61))
    # 后排观众不能跳到旗面上。标出旗帜及附近的手臂活动范围。
    return pg.Rect(min(x,x+size*s)-12,y-size-18,size+24,size+36)


def _supporter(surface, x, y, r, kit, skin, hair, hat, cheers, scarf, lift=0):
    # 面部和肩膀上移，腰部留在原位，胳膊举过头顶。
    y-=lift
    pg.draw.rect(surface,kit,(x-r-3,y+r//2,r*2+7,r*2+3+lift),border_radius=r)
    pg.draw.circle(surface,skin,(x,y),r)
    if hat:
        pg.draw.line(surface,kit,(x-r,y-r//2),(x+r+2,y-r//2),r+1)
    else:
        pg.draw.circle(surface,hair,(x,y-r//3),r+1,draw_top_right=True,draw_top_left=True)
    if cheers:
        # 摇臂、举围巾。相邻座席遮挡下半身，保留脸和上衣的色块。
        for side in (-1,1):
            point=x+(r+4)*side,y-r-4-lift//2
            pg.draw.line(surface,skin,(x+side*r,y+r+1),point,max(2,r//2))
            pg.draw.circle(surface,skin,point,max(2,r//3))
        if scarf:
            pg.draw.line(surface,kit,(x-r-7,point[1]),(x+r+7,point[1]),5)


def _crowd(surface, rng, top, bottom, rows, radius, night, home, moving, flags):
    deck = (11,22,50) if night else (14,40,66)
    shade = (27,43,92) if night else (28,60,91)
    # 主场的球迷按区分布，主色和副色的球衣穿插，肤色与头发保持原色。
    colors = home or ((246,89,69),(255,188,37),(68,187,255),(63,96,248),
              (244,116,51),(51,202,197),(233,233,232))
    skin = ((248,202,143),(203,128,80),(136,85,68),(240,174,108))
    blocks = (0,1,0,0,1,0,0,1,0,0,1,0) if home else (1,0,0,4,1,0,3,2,5,3,2,3)
    depth = (.51 if night else .36) + (7-radius)*.025
    shirts = [_mix(c,shade,depth-.17 if home else depth) for c in colors]
    faces = [_mix(c,shade,depth+.09) for c in skin]
    # 两道看台之间留出混凝土过道和阶梯。
    _band(surface,*top,400,deck)
    for i in range(rows):
        t = i / rows
        line = _mix(top,bottom,t)
        size = round(radius*(.83+.2*t))
        for section,block in enumerate(blocks):
            left = section*175 + round((section-6)*(t-.5)*8)
            y = _arc(left,*line)
            pg.draw.rect(surface,shade,(left-10,y,20,3))
            for x in range(left+14+rng.randrange(size*2+4),left+168,size*2+5):
                kit = shirts[block] if rng.random()<.64 else rng.choice(shirts)
                if rng.random()<.12 and not home:
                    kit=shade
                cy=_arc(x,*line)+rng.randint(-4,4)
                skin_color = rng.choice(faces)
                hair = rng.choice(((28,32,49),(89,53,48),(30,43,66),(81,49,25)))
                hat = rng.random()<.23
                cheers = rng.random()<.33
                scarf = size>4 and rng.random()<.42
                live = (i+section)%3==0 and (x//(size*2+5))%3 and 28<x<WIDTH-28
                if live:
                    moving.append((x,cy,size,kit,skin_color,hair,hat,scarf))
                _supporter(surface,x,cy,size,kit,skin_color,hair,hat,cheers and not live,scarf)
    for i in range(15):
        x=rng.randint(24,WIDTH-24)
        y=_arc(x,*_mix(top,bottom,rng.uniform(.5,.93)))
        if i%3==0:
            stripe = shirts[1-blocks[x//175]] if home else (216,227,244)
            flags.append(_flag(surface,x,y,rng.randint(36,58),shirts[blocks[x//175]],x<MID,stripe))


def _ribbon(surface, y, rise, depth, night, upper=False):
    # 上层为玻璃包厢，下层为环形电子屏，中央五星和金色斜纹沿看台弧度展开。
    ink = (255,203,89) if night else (243,189,76)
    edge = (71,155,224) if night else (139,192,207)
    _band(surface,y-6,rise,depth+19,(15,29,57))
    _band(surface,y-4,rise,3,edge)
    if upper:
        _band(surface,y+3,rise,depth-7,(46,71,109))
        _band(surface,y+6,rise,4,(125,158,186))
        for x in range(0,WIDTH,35):
            yy=_arc(x,y,rise)
            pg.draw.line(surface,(18,37,57),(x,yy),(x,yy+depth),7)
        _band(surface,y+depth-3,rise,3,edge)
        return
    _band(surface,y,rise,depth,(40,61,155) if night else (33,89,139))
    _band(surface,y+depth,rise,2,ink)
    for i in range(-6,7):
        x = MID+i*175
        cy = _arc(x, y+depth//2, rise)
        for side in (-1,1):
            for j in range(3):
                x0=x+side*(22+j*21)
                xx=x0+side*10
                pg.draw.lines(surface,ink,False,[(x0,_arc(x0,y+4,rise)),(xx,_arc(xx,y+depth//2,rise)),
                                                  (x0,_arc(x0,y+depth-4,rise))],4)
        star=[]
        for n in range(10):
            a=tau*n/10
            r=depth*(.21 if n%2 else .45)
            star.append((x+r*sin(a),cy-r*sin(a+tau/4)))
        pg.draw.polygon(surface,(242,225,145),star)


@lru_cache(maxsize=2)
def _base(night, colors):
    """用固定局部随机序列保持同一座球场的座席和看台结构，不消耗赛事随机数。"""
    scene = pg.Surface((WIDTH,HEIGHT))
    rng = Random(791)
    _sky(scene,night)
    _roof(scene,night)
    moving,flags=[],[]
    _crowd(scene,rng,(682,260),(833,141),12,4,night,colors,moving,flags)
    _ribbon(scene,833,141,27,night,upper=True)
    _crowd(scene,rng,(875,134),(992,76),7,5,night,colors,moving,flags)
    _ribbon(scene,992,76,30,night)
    _crowd(scene,rng,(1040,66),(1185,7),7,7,night,colors,moving,flags)
    for x, color in ((288,(210,74,53)),(632,(217,160,44)),(1320,(58,175,202)),(1765,(57,112,224))):
        primary, stripe = colors or (color,(216,227,244))
        flags.append(_flag(scene,x,_arc(x,713,260),77,primary,x>MID,stripe))
    moving=[p for p in moving if not any(flag.collidepoint(p[0],p[1]) for flag in flags)]
    if not night:
        _glow(scene,1460,334,1430,1280,(255,235,164),119)
    # 降低看台中密集的细节对比度，让前景的角色和运动中的球更容易辨认。
    haze=pg.Surface((1,1214),pg.SRCALPHA)
    for y in range(400,1214):
        alpha=round(54*min(1,(y-400)/420))
        haze.set_at((0,y),(19,38,70,alpha))
    scene.blit(pg.transform.scale(haze,(WIDTH,1214)),(0,0))
    pg.draw.rect(scene,(21,39,64),(0,1176,WIDTH,38))
    for x in range(0,WIDTH,75):
        pg.draw.line(scene,(70,113,151),(x,1182),(x+68,1182),3)
    pg.draw.rect(scene,(34,134,96),(0,1214,WIDTH,HEIGHT-1214))
    return pg.transform.smoothscale(scene,(WIDTH//2,HEIGHT//2)), moving


@lru_cache(maxsize=2)
def _lights(night):
    """分别缓存日场和夜场的泛光灯。关闭时保留球场本身的日光或月色。"""
    light=pg.Surface((WIDTH,1214),pg.SRCALPHA)
    for i in range(-7,8):
        x=MID+i*151
        y=_arc(x,575,365)
        if abs(i) in (2,4,6):
            aim=round(MID+(x-MID)*.68)
            pg.draw.polygon(light,(132,192,254,26 if night else 12),
                            [(x-47,y),(x+47,y),(aim+165,1214),(aim-165,1214)])
        group=pg.Surface((119,36),pg.SRCALPHA)
        for dx in range(11,113,12):
            for dy in (10,24):
                pg.draw.circle(group,(238,249,255),(dx,dy),5)
        turned=pg.transform.rotozoom(group,32*(x-MID)/MID,1)
        light.blit(turned,turned.get_rect(center=(x,y)))
        _glow(light,x,y,450,235,(115,214,255),178 if night else 95)
        _glow(light,x,y,250,95,(246,253,255),195 if night else 135)
    return pg.transform.smoothscale(light,(1050,607))


@lru_cache(maxsize=4)
def render(night, colors=None, lights=True):
    """比赛和统计页复用同一个底图。灯光只叠加在副本，开关不影响其他场次。"""
    surface, _ = _base(night,colors)
    if not lights:
        return surface
    scene=surface.copy()
    scene.blit(_lights(night),(0,0))
    return scene


@lru_cache(maxsize=2)
def _supporter_groups(night, colors):
    """每组球迷预绘三档欢呼姿势。从原图映射到比赛裁剪后的真实座位。"""
    _, fans=_base(night,colors)
    groups={}
    for x,y,r,kit,skin,hair,hat,scarf in fans:
        key = (x//88,(y//22+x*7)%5)
        poses = groups.setdefault(key,([],[],[]))
        # 将看台的薄雾、球场色调和暗部一起计入，避免起身时肤色忽然变亮。
        kit=_mix(kit,(18,35,65),.32)
        skin=_mix(skin,(18,35,65),.32)
        pos = x//2-8, round(y*590/1214)-13
        for i,items in enumerate(poses,1):
            sprite=pg.Surface((32,40),pg.SRCALPHA)
            _supporter(sprite,16,26,r,kit,skin,hair,hat,i>1,scarf,round(.35*r*i))
            items.append((pg.transform.smoothscale(sprite,(16,20)),pos))
    return groups


@lru_cache(maxsize=1)
def _flash():
    flare=pg.Surface((19,19),pg.SRCALPHA)
    _glow(flare,9,9,19,19,(169,215,255),180)
    pg.draw.circle(flare,(196,227,250,210),(9,9),1)
    return flare


def animate(scene, night, colors, elapsed_ms, lights=True):
    """比赛时钟控制分区人浪和相机亮点，暂停时帧不变。只在当前场景上绘制。"""
    t=elapsed_ms/1000
    groups=_supporter_groups(night,colors)
    for (block,phase),poses in groups.items():
        wave = max(0,sin(1.35*t-block*.28))**6
        cheer = sin(t*(3.5+.42*phase)+phase*1.52+block*.9)
        level = round(.55 + cheer*.9 + 2*wave)
        if level>0:
            scene.blits(poses[min(3,level)-1],doreturn=False)
    if lights:
        # 相机的瞬间亮点局限在观众席，不落到球场和计时牌。
        _, fans=_base(night,colors)
        for i in range(15):
            pulse=(t*.9+i*.618)
            if pulse%1<.13:
                x,y=fans[(int(pulse)*37+i*71)%len(fans)][:2]
                scene.blit(_flash(),(x//2-9,round(y*590/1214)-9))
