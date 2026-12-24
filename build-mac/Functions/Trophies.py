"""首页选择奖杯，进赛事时临时切换到该存档的奖杯。"""
from contextlib import contextmanager
from functools import lru_cache
from math import cos, sin, sqrt, tau

import pygame

FILES = ('WorldCup.png', 'ChampionsCup.png', 'PremierCup.png')
SILVER = (192, 224, 255)
GOLD = (255, 192, 42)
selected = 0


def cycle(step):
    global selected
    selected = (selected + step) % len(FILES)


@contextmanager
def using(kind):
    global selected
    previous, selected = selected, kind
    try:
        yield
    finally:
        selected = previous


@lru_cache(maxsize=3)
def _image(kind):
    return pygame.image.load('Resources/' + FILES[kind])


@lru_cache(maxsize=3)
def _print_source(kind):
    """球场印花只采样奖杯本体。大力神杯原图的半透明外晕也要去掉。"""
    source = _image(kind)
    # 使用独立的连续像素缓冲区，预乘透明度时不能沿用原图更长的行跨度。
    body = source.subsurface(source.get_bounding_rect(210 if kind == 0 else 96)).copy()
    if kind == 0:
        mask = pygame.mask.from_surface(body, 209)
        mask.to_surface(body, setsurface=body.copy(), unsetcolor=(0, 0, 0, 0))
    return body.premul_alpha()


@lru_cache(maxsize=18)
def pitch_print(kind, width, height, distance):
    """从中圈椭圆、圆心到消失点的距离反求草地平面上的奖杯贴图。"""
    source = _print_source(kind)
    # 单位圆在场地平面内的坐标为 (u,v)，屏幕上的椭圆归一化后为 (x,y)。
    # y=(v-k)/(1-k*v)，x=u*sqrt(1-k*k)/(1-k*v)。靠近观众的一端更宽。
    k = height / (2 * distance)
    aspect = source.get_width() / source.get_height()
    half = .74
    # 远端和近端的缩放不同，按投影后的上下边界居中。
    center = k * (1-half*half)
    scale = 4
    w, h = width * scale, height * scale
    surface = pygame.Surface((w, h), pygame.SRCALPHA)
    for row in range(h):
        y = (2*row+1)/h - 1
        v = (y+k) / (1+k*y) - center
        if abs(v) >= half:
            continue
        tex_y = int((v/half+1) * source.get_height()/2)
        length = max(1, round(w * half * aspect * (1+k*y)/sqrt(1-k*k)))
        strip = source.subsurface((0, tex_y, source.get_width(), 1))
        pixels = pygame.transform.smoothscale(strip, (length, 1))
        surface.blit(pixels, ((w-length)//2, row), special_flags=pygame.BLEND_PREMULTIPLIED)
    # 预乘颜色和透明度同步衰减，让底层草坪的深浅条纹透出，避免发光白边。
    ink = pygame.transform.smoothscale(surface, (width, height))
    ink.fill((225,)*4, special_flags=pygame.BLEND_RGBA_MULT)
    return ink


def icon(height, kind=None):
    """赛事菜单、签表和决赛计时牌只绘制常亮辉光，闪光由首页和颁奖单独叠加。"""
    return _sprite(selected if kind is None else kind, height)


@lru_cache(maxsize=48)
def _sprite(kind, height):
    source = _image(kind)
    width = round(height * source.get_width() / source.get_height()) if kind else height//2
    sprite = pygame.transform.smoothscale(source, (width, height))
    if not kind:
        # 大力神杯的原图已包含半透明的金色光晕。
        return sprite
    # 先在低分辨率上扩散透明轮廓，银色背光沿杯耳、狮子及底座延伸。
    small = pygame.transform.smoothscale(sprite, (18, 27))
    small.fill((*SILVER, 0), special_flags=pygame.BLEND_RGBA_MAX)
    small.fill((255, 255, 255, 105), special_flags=pygame.BLEND_RGBA_MULT)
    blur = pygame.Surface((18, 27), pygame.SRCALPHA)
    for offset in ((-1,0),(1,0),(0,-1),(0,1)):
        blur.blit(small, offset)
    glow = pygame.transform.smoothscale(blur, (width, height))
    glow.blit(sprite, (0,0))
    return glow


@lru_cache(maxsize=64)
def _glint(r, color=SILVER):
    star = pygame.Surface((4*r+1, 4*r+1), pygame.SRCALPHA)
    center = 2*r
    for radius in range(2*r, 0, -1):
        pygame.draw.circle(star, (*color, round(180*(1-radius/(2*r))**2)),
                           (center, center), radius)
    pygame.draw.polygon(star, (255,255,255),
                        [(center+round(x*r), center+round(y*r)) for x,y in
                         ((0,-1),(.16,-.16),(.85,0),(.16,.16),(0,1),(-.16,.16),(-.85,0),(-.16,-.16))])
    return star


@lru_cache(maxsize=24)
def _gold_layers(h):
    """柔光集中在地球和底座后方。缓存光晕和倾斜的反光带，保留奖杯原图。"""
    w = round(h*.88)
    halo = pygame.Surface((w,h), pygame.SRCALPHA)
    for y, rx, ry, opacity in ((.5,.44,.5,180),(.305,.43,.305,228),(.80,.29,.2,162)):
        layer = pygame.Surface((w,h), pygame.SRCALPHA)
        for i in range(64,0,-1):
            f = i/64
            rect = pygame.Rect(0,0,round(h*rx*f*2),round(h*ry*f*2))
            rect.center = w//2, round(y*h)
            ink = (255, round(237-98*f), round(118-108*f), round(opacity*(1-f*f)**3))
            pygame.draw.ellipse(layer, ink, rect)
        halo.blit(layer, (0,0))

    stripe = pygame.Surface((h//2, max(1,round(.54*h))), pygame.SRCALPHA)
    half = max(1,round(h*.106))
    for k in range(-half,half+1):
        intensity = (1-abs(k)/half)**2
        color = (round(95*intensity), round(90*intensity), round(70*intensity), 0)
        pygame.draw.line(stripe, color, (0,round(.417*h)+k), (h//2,round(.119*h)+k))
    return halo, stripe


def _gold_cup(sprite, t):
    h = sprite.get_height()
    halo, stripe = _gold_layers(h)
    frame = pygame.Surface(halo.get_size(), pygame.SRCALPHA)
    x = frame.get_width()//2
    pulse = .5 + .5*cos(t*tau/3.6)
    # 各层单独调透明度，避免小图标过亮或缓存带入上一帧的高光。
    light = halo.copy()
    light.set_alpha(round(158+92*pulse))
    frame.blit(light, (0,0))
    if h >= 96:
        # 两侧金色光束和上浮的光尘，组间交错明灭。
        rays = pygame.Surface(frame.get_size(), pygame.SRCALPHA)
        for i in range(14):
            phase = t*1.9 + i*2.4
            side = 1 if i%2 else -1
            angle = (i//2-3)*.31 + .065*sin(phase)
            r = h*(.33+.072*cos(phase))
            start = x+side*h*.08, h*.36
            end = x+side*r*cos(angle), h*.36+r*sin(angle)
            width = h*(.009+.005*sin(phase))
            pygame.draw.polygon(rays, (255,225,103,round(48+26*cos(phase))),
                                [start, (end[0],end[1]-width), (end[0],end[1]+width)])
        rays.blit(halo, (0,0), special_flags=pygame.BLEND_RGBA_MULT)
        frame.blit(rays, (0,0))
        for i in range(16):
            age = (t*(.31+.037*(i%4))+i*.618)%1
            px = x+round(h*(1 if i%2 else -1)*(.15+.16*(i*.382%1)+.034*sin(t*2+i)))
            py = round(h*(.92-.84*age))
            r = round(min(5,h*.016)*sin(age*tau/2)**2)
            if r:
                spark = _glint(r, GOLD)
                frame.blit(spark, spark.get_rect(center=(px,py)))
    # 从底座向杯顶掠过，RGB 加亮不改变原图的透明度。
    sweep = (t+.2)%3.6
    if sweep < 1.32 and h >= 48:
        sprite = sprite.copy()
        sprite.blit(stripe, (0,round(h*(1-1.54*sweep/1.32))), special_flags=pygame.BLEND_RGB_ADD)
    frame.blit(sprite, sprite.get_rect(center=(x,h//2)))
    if h >= 48:
        for i,(dx,y) in enumerate(((-.107,.134),(.095,.496),(.129,.306),(-.095,.842))):
            r = round(min(26,h*.092)*max(0,cos(t*3.4-i*tau/4))**2)
            if r >= 2:
                spark = _glint(r, GOLD)
                frame.blit(spark, spark.get_rect(center=(x+round(dx*h),round(y*h))))
    return frame


def cup(height, kind=None, elapsed=None):
    kind = selected if kind is None else kind
    sprite = _sprite(kind, height)
    seconds = pygame.time.get_ticks()/1000 if elapsed is None else elapsed
    if kind == 0:
        return _gold_cup(sprite, seconds)
    if height < 48:
        return sprite
    # 每座杯使用各自的金属高光位置。闪烁不改变图标尺寸或原有缓存。
    points = (((.23, .061), (.76, .267), (.31, .535), (.62, .915)),
              ((.50, .072), (.76, .404), (.34, .325), (.38, .848)))[kind-1]
    frame = sprite.copy()
    for i, (u,v) in enumerate(points):
        radius = round(min(23, height*.088)*max(0, cos(seconds*3.5+i*1.57))**3)
        if radius >= 2:
            star = _glint(radius)
            frame.blit(star, star.get_rect(center=(round(u*frame.get_width()), round(v*height))))
    return frame
