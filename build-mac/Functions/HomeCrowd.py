"""普通比赛球场的主队球迷。只在原看台座席内绘制，保留原有隔板、走道和顶棚。"""
from random import Random

import pygame as pg


# 坐标基于球场原始的 1050 × 750 视图。每档标出若干 (横坐标, 最后排, 第一排)
# 锚点；通道沿透视线从上端 x 倾斜至下端 x，宽度以原图像素为单位。
_WIDTH = 1050
_TOP = 390
_HEIGHT = 217


def _mirror(points):
    return points + tuple((_WIDTH-x, top, bottom) for x,top,bottom in reversed(points[:-1]))


_TIERS = {
    1: (
        (((0,477,518),(135,464,522),(245,447,522),(332,443,522),(655,441,523),
          (769,437,522),(940,446,521),(1018,434,476)),
         ((217,192,15),(295,269,12),(368,348,13),(438,431,9),(610,621,12),
          (679,694,13),(748,780,12),(834,867,12),(864,895,12))),
    ),
    2: (
        (_mirror(((0,398,433),(139,430,461),(264,454,489),(396,471,505),(525,479,508))),
         ((254,233,7),(398,387,6),(625,632,6),(783,806,7))),
        (_mirror(((0,485,560),(173,508,564),(283,521,566),(420,531,567),(525,533,567))),
         ((281,261,7),(404,394,6),(622,631,6),(778,796,7))),
    ),
    3: (
        (_mirror(((0,535,606),(59,548,606),(132,581,606),(150,566,606),
                  (159,555,606),(525,555,606))),
         ((54,54,6),(112,112,5),(135,135,7),(239,215,14),(244,244,5),(389,374,15),
          (395,395,5),(657,657,5),(663,678,15),(807,807,5),(814,836,14),(916,916,7),
          (938,938,5),(995,995,6))),
    ),
    4: (
        (_mirror(((0,517,601),(57,531,601),(134,553,601),(525,554,601))),
         ((3,49,13),(116,116,4),(172,153,16),(201,201,4),(316,299,14),(411,411,5),
          (450,441,14),(597,607,14),(642,642,4),(733,752,14),(850,850,4),
          (874,897,15),(935,935,4),(1044,994,13))),
    ),
    5: (
        (_mirror(((0,412,468),(129,438,487),(254,451,500),(384,458,507),(525,461,509))),
         ((13,65,12),(180,220,12),(337,370,12),(525,525,11),(713,680,12),
          (870,830,12),(1037,985,12))),
        (_mirror(((0,518,588),(139,534,589),(266,540,589),(525,544,589))),
         ((99,125,7),(244,268,6),(399,412,5),(524,524,5),(652,637,5),
          (807,783,6),(947,923,7))),
    ),
    6: (
        (_mirror(((0,438,478),(132,455,496),(255,468,508),(393,476,515),(525,478,516))),
         ((139,168,8),(292,322,9),(439,445,8),(611,606,8),(757,726,9),(906,879,8))),
        (_mirror(((0,512,548),(116,526,556),(268,535,560),(525,539,562))),
         ((81,101,10),(259,277,10),(439,445,8),(610,606,8),(795,775,10),(967,947,10))),
        (_mirror(((0,559,606),(135,567,606),(281,571,606),(525,574,606))), ()),
    ),
    7: (
        (_mirror(((0,448,522),(111,466,533),(255,474,535),(525,474,535))),
         ((5,69,12),(216,166,15),(283,248,15),(377,354,15),(461,450,15),
          (589,599,15),(672,694,15),(764,802,15),(838,886,14),(1045,980,12))),
        (_mirror(((0,557,595),(170,564,595),(525,565,595))),
         ((133,145,7),(288,307,7),(447,435,9),(603,615,9),(761,743,7),(917,905,7))),
    ),
    8: (
        (_mirror(((0,461,506),(103,484,522),(241,498,534),(375,504,537),(525,505,539))),
         ((69,89,7),(195,210,7),(333,343,7),(455,457,6),(592,590,6),
          (717,707,7),(855,840,7),(981,961,7))),
        (_mirror(((0,533,591),(118,548,592),(244,555,593),(525,558,593))), ()),
    ),
}


def _mix(a,b,t):
    return tuple(round(c+(d-c)*t) for c,d in zip(a,b))


def _tier(layer, points, aisles, colors, night, rng):
    """双倍分辨率绘制上衣、围巾、帽子和手臂，沿看台曲线逐排覆盖。"""
    def point(x, y):
        return (2*x,2*(y-_TOP))

    # 插值左右边缘之间每一列的座席范围。相同的轮廓用于最后裁边。
    bounds = [None]*(_WIDTH+1)
    for (x,a,b),(right,c,d) in zip(points,points[1:]):
        for i in range(x,right+1):
            t = (i-x)/(right-x)
            bounds[i] = (a+(c-a)*t, b+(d-b)*t)
    shape = ([point(x,top) for x,top,_ in points] +
             [point(x,bottom) for x,_,bottom in reversed(points)])
    mask = pg.Surface(layer.get_size(),pg.SRCALPHA)
    pg.draw.polygon(mask,(255,255,255,255),shape)
    for start,end,width in aisles:
        a, b = bounds[start][0], bounds[end][1]
        pg.draw.polygon(mask,(0,0,0,0),[point(x+dx,y) for x,y,dx in
                        ((start,a-3,-width/2),(start,a-3,width/2),
                         (end,b+3,width/2),(end,b+3,-width/2))])
    shade = (15,23,51) if night else (30,48,69)
    ambient = (119,144,185) if night else (198,209,219)
    skins = ((224,158,101),(249,202,141),(145,87,62),(175,121,84))
    layer.fill((0,0,0,0))
    pg.draw.polygon(layer,(*_mix(shade,colors[0],.14),159),shape)
    steps = max(5, round(max(b-a for _,a,b in points)/3.4))
    for i in range(steps):
        depth = (i+.5)/steps
        # 较远的最后几排压在屋檐阴影之下，前排上衣与围巾更亮。
        light = .65+.35*depth if not night else .49+.45*depth
        palette = [[_mix(shade,_mix(color,ambient,gloss),light*power)
                    for gloss,power in ((.02,1),(.13,.85),(.05,.60),(.25,1))]
                   for color in colors]
        faces = [_mix(shade,c,light*.7) for c in skins]
        size = 4 if depth<.3 else 5 if depth<.8 else 6
        for x in range(points[0][0]+rng.randrange(size),points[-1][0],size):
            a,b = bounds[x]
            px = 2*x+rng.randrange(-2,3)
            py = round(2*(a+depth*(b-a)-_TOP))+rng.randrange(-3,4)
            # 每隔两个主色区穿插一片副色，看台内保留自然的交错。
            secondary = ((x+round(depth*10))//106)%3 == 1
            index = int(secondary if rng.random()<.77 else not secondary)
            shirt = rng.choice(palette[index])
            skin = rng.choice(faces)
            pg.draw.rect(layer,shirt,(px-size+1,py,size*2-1,7),border_radius=3)
            pg.draw.circle(layer,skin,(px,py-1),2)
            pg.draw.line(layer,shade if rng.random()<.8 else palette[1-index][0],
                         (px-2,py-3),(px+1,py-3),2)
            if rng.random()<.13:
                for side in (-1,1):
                    pg.draw.line(layer,skin,(px+side*3,py+2),(px+side*5,py-5),2)
                if rng.random()<.4:
                    pg.draw.line(layer,palette[index][0],(px-6,py-5),(px+6,py-5),2)
    layer.blit(mask,(0,0),special_flags=pg.BLEND_RGBA_MULT)


def apply(sky, bgnum, colors):
    """在球场的原始画布上绘制本场观众，不修改共享球场资源或比赛随机序列。"""
    if not colors or bgnum not in _TIERS:
        return sky
    rng = Random(4500+bgnum)
    layer = pg.Surface((2*_WIDTH,2*_HEIGHT),pg.SRCALPHA)
    for points, aisles in _TIERS[bgnum]:
        _tier(layer,points,aisles,colors,bgnum%2==0,rng)
        fans = pg.transform.smoothscale(layer,(_WIDTH,_HEIGHT))
        fans.set_alpha(223)
        sky.blit(fans,(0,_TOP))
    return sky
