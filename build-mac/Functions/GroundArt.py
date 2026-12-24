"""地面道具。宽度沿球场横轴量取，纵深按球场中圈的透视比例绘制。"""
from functools import lru_cache
import math
import pygame
from Functions.GroundRules import WIDTHS
from Functions import PlayerArt


@lru_cache(maxsize=12)
def _tile(tag, scale):
    # 在两倍分辨率上绘制边缘和纹理。每种尺寸仅生成一次。
    w, h = WIDTHS[tag], 30 if tag == "Mud" else 76
    image = pygame.Surface((2*w,2*h),pygame.SRCALPHA)
    if tag == "Pit":
        # 裂开的草皮、受光的洞壁与黑色洞底。
        for inset,dy,ink in ((0,0,(13,48,48)), (4,0,(173,146,95)), (8,1,(69,52,44)),
                             (13,3,(33,25,30)), (18,6,(5,5,12)), (26,9,(0,0,0))):
            pygame.draw.ellipse(image,ink,(inset,inset+dy,2*(w-inset),2*(h-inset)))
        for i in range(17):
            a = (i+.1)*math.pi/17
            cx,cy = w-(w-12)*math.cos(a), h-(h-11)*math.sin(a)
            pygame.draw.line(image,(39,30,30),(cx,cy),(cx+3,cy+5+i%3*2),3)
        pygame.draw.arc(image,(255,213,119),(4,4,392,144),3.45,5.99,4)
    elif tag == "Mud":
        # 裂缝、错位的土块及泥水，沥青色描边防止与深色球场混在一起。
        polygon = [(0,19),(12,12),(27,13),(32,4),(54,0),(68,6),(91,6),
                   (99,24),(94,40),(83,47),(62,50),(52,59),(21,54),(5,43)]
        pygame.draw.polygon(image,(67,34,36),polygon)
        pygame.draw.polygon(image,(255,182,83),polygon,4)
        for shape in ([(4,22),(28,16),(41,23),(25,44),(7,40)],
                      [(42,8),(60,6),(71,16),(51,23)],
                      [(36,40),(47,29),(64,29),(55,49),(46,54),(32,49)],
                      [(74,19),(88,12),(94,34),(65,44)]):
            pygame.draw.polygon(image,(153,76,39),shape)
            pygame.draw.lines(image,(243,146,68),False,shape[:3],3)
        for px,py in ((12,24),(42,39),(72,28)):
            pygame.draw.ellipse(image,(246,181,113),(px,py,10,5))
    elif tag == "Pond":
        # 池壁、反光、水波及两枚浮叶。
        for inset,ink in ((0,(17,61,73)),(4,(195,242,252)),(8,(34,131,174)),
                          (14,(88,195,237)),(22,(127,222,255))):
            pygame.draw.rect(image,ink,image.get_rect().inflate(-2*inset,-2*inset),border_radius=9)
        for i in range(3):
            px = 65+i*104
            pygame.draw.polygon(image,(152,231,255),
                                [(px,22),(px+34,22),(px-4,130),(px-38,130)])
        for px,py,r in ((42,111,21),(81,124,13),(350,44,19)):
            pygame.draw.ellipse(image,(39,155,121),(px-r,py-r//2,2*r,r))
            pygame.draw.arc(image,(162,242,150),(px-r,py-r//2,2*r,r),0,math.pi,3)
            pygame.draw.polygon(image,(119,220,251),[(px,py),(px+r,py-4),(px+r,py+5)])
    else:
        raise ValueError(tag)
    return pygame.transform.smoothscale(image,(round(w*scale),round(h*scale)))


@lru_cache(maxsize=32)
def _landscape(tag, x, scale, ramp):
    """横向逐列贴合地面。道具跨过坡底或坡顶时也不会悬空。"""
    tile = _tile(tag,scale)
    width,height = tile.get_size()
    if not ramp:
        return tile, 0
    offsets = [round(ramp.rest_y(x-width//2+i)-ramp.ground) for i in range(width)]
    top = min(offsets)
    if top == max(offsets):
        return tile, top
    result = pygame.Surface((width,height+max(offsets)-top),pygame.SRCALPHA)
    for i,offset in enumerate(offsets):
        result.blit(tile,(i,offset-top),(i,0,1,height))
    return result,top


def draw(scene, tag, x, ground, t, ramp=None, scale=1.0):
    x = round(x)
    image, dy = _landscape(tag,x,scale,ramp)
    height = _tile(tag,scale).get_height()
    scene.blit(image,(x-image.get_width()//2,ground+dy-height//2))
    if tag == "Pond":
        for i in range(6):
            px = x+scale*(i%3*49-62+7*math.sin(2*t+i))
            py = scale*((i//3-.5)*23 + 2*math.sin(4*t+i*2))
            points = []
            for j in range(9):
                xx = px+j*3*scale
                yy = (ramp.rest_y(xx) if ramp else ground)+py+2*scale*math.sin(3*t+1.1*j)
                points.append((xx,yy))
            pygame.draw.lines(scene,(230,253,255),False,points,max(1,round(2*scale)))


def pond_fall(scene, head, shirt, foot, center, ground, direction, age, duration,
              origin, scale=1.0, ramp=None, patch_scale=1.0):
    """从踩水的位置向进攻方向前扑，贴着坡面入水，短暂浮起后保持趴姿。"""
    def surface(x):
        return ramp.rest_y(x) if ramp else ground

    # 短等待也能走完前扑和水花，长等待不放慢落水动作。
    t = max(0, age)/max(.001, min(1, duration))
    progress = min(1, t/.43)
    after = max(0, t-.43)
    bob = math.sin(after*21)*math.exp(-after*7)
    start_x, start_y = origin
    span = max(0, 91*patch_scale-38*scale)
    stop = max(center-span, min(center+span, start_x+direction*52*scale))
    px = start_x+(stop-start_x)*(1-(1-progress)**1.6)
    rise = surface(start_x)-start_y
    py = surface(px)-rise+(rise-17*scale)*progress**2+8*scale*bob
    tilt = ramp.tilt(px,36*scale) if ramp else 0
    turn = progress**1.7
    angle = tilt-direction*(82*turn+12*bob)

    # 前扑时收腿，鞋、膝盖和上身随同一轴旋转。
    pivot = pygame.Vector2(px,py)
    toe = pivot + pygame.Vector2(direction*(35-33*turn),29+10*turn).rotate(-angle)*scale
    PlayerArt.legs(scene,foot,pivot,scale,direction,toe,angle)
    PlayerArt.torso(scene,head,shirt,pivot,scale,direction,angle)

    if t<.29:
        return px
    # 身前的水线贴合池面，水滴按抛物线飞溅。图鉴演示不消耗比赛的随机数。
    spread = min(1,(t-.29)/.14)
    limit = 89*patch_scale
    left = round(max(center-limit,px-56*scale*spread))
    right = round(min(center+limit,px+56*scale*spread))
    if right>left:
        crest = [(x,round(surface(x)+(2+2*math.sin(t*12+x*.25))*patch_scale))
                 for x in range(left,right+1,2)]
        if len(crest)>1:
            trough = [(x,round(surface(x)+22*patch_scale)) for x,_ in reversed(crest)]
            low = min(y for _,y in crest)
            wave = pygame.Surface((right-left+1,max(y for _,y in trough)-low+1),pygame.SRCALPHA)
            pygame.draw.polygon(wave,(53,179,232,155),[(x-left,y-low) for x,y in crest+trough])
            scene.blit(wave,(left,low))
            pygame.draw.lines(scene,(224,253,255),False,crest,2)
    if .39<=t<1:
        for i in range(14):
            q = (t-.39-i*7%13*.008)/(.29+.024*(i*3%9))
            if 0<=q<1:
                side = direction if i%2 else -direction
                offset = (36 if i%2 else 19)+i*13%17
                start = max(center-limit,min(center+limit,stop+side*offset*scale))
                x = start+side*q*(31+i*17%65)*scale
                y = surface(start)-4*q*(1-q)*(22+i*19%52)*scale
                size = max(1,round((2+i%3)*(1-q)*scale))
                pygame.draw.circle(scene,(40,164,217),(x,y),size+1)
                pygame.draw.circle(scene,(220,253,255),(x,y),size)
    return px


@lru_cache(maxsize=12)
def _figure(head, shirt, foot, direction, scale):
    radius = round(83*scale)
    sprite = pygame.Surface((radius*2,radius*2), pygame.SRCALPHA)
    pivot = pygame.Vector2(radius,radius)
    PlayerArt.legs(sprite,foot,pivot,scale,direction,pivot+pygame.Vector2(direction*34,29)*scale)
    PlayerArt.torso(sprite,head,shirt,pivot,scale,direction)
    return sprite


def fall(scene, head, shirt, foot, x, ground, direction, age, scale=1.0, ramp=None,
         origin=None, patch_scale=1.0):
    """以触发时的落点开始，短暂失衡后加速下沉。只投影到洞口前缘以内。"""
    if age<0 or age>=.65:
        return
    progress = age/.65
    depth = progress**2
    size = 1-.89*depth
    sprite = _figure(head,shirt,foot,direction,scale)
    if origin is None or abs(origin[0]-x)>125*patch_scale:
        origin = x, ramp.rest_y(x,36*scale) if ramp else ground-36*scale
    px = origin[0] + (x-origin[0])*(1-(1-progress)**2)
    # 先沿坡面滑向洞心，再加速下落，避免从坡下入坑时提前穿透近侧洞壁。
    surface_y = ramp.rest_y(px) if ramp else ground
    altitude = (ramp.rest_y(origin[0]) if ramp else ground)-origin[1]
    py = surface_y - altitude*(1-depth) + 47*patch_scale*depth - 6*math.sin(2*math.pi*progress)
    lean = direction*(104*depth-14*math.sin(progress*math.pi))
    if ramp:
        lean += ramp.tilt(px,36*scale)*(1-progress)
    sprite = pygame.transform.rotozoom(sprite,lean,size)
    # 遮挡靠近观众的那半圈坑壁。使用局部裁切，地面倾斜时不会穿出坑底。
    rect = sprite.get_rect(center=(round(px),round(py)))
    for i in range(rect.width):
        sx = rect.x+i
        u = (sx-x)/(92*patch_scale)
        bottom = (ramp.rest_y(sx) if ramp else ground)+30*patch_scale*math.sqrt(max(0,1-u*u))
        if bottom<rect.bottom:
            cut = max(0,round(bottom)-rect.top)
            sprite.fill((0,0,0,0),(i,cut,1,rect.height-cut))
    scene.blit(sprite,rect)
    if .12<progress<.91:
        q = (progress-.12)/.79
        for i in range(9):
            dust_x = x + (1 if i%2 else -1)*(20+q*(39+i*5))*patch_scale
            dust_y = (ramp.rest_y(dust_x) if ramp else ground)-(20+7*i)*math.sin(q*math.pi)*patch_scale
            pygame.draw.circle(scene,(231,177,107) if i%2 else (131,87,55),
                               (round(dust_x),round(dust_y)),max(1,round(5*(1-q)*patch_scale)))
