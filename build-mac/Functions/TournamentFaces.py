"""在赛事名单不足时，为其余球队绘制不同的足球队徽。保留旧档中的队伍标识。"""
from functools import lru_cache
from math import cos, sin, tau

import pygame

from Functions import Character as ch


# 英文队名、中文队名、记分牌简称、主色。顺序对应 reserve-01 至 reserve-36。
_CLUBS = (
    ('Bolts', '闪电', 'BLT', '3198ff'),
    ('Orbit', '星环', 'ORB', 'b58aff'),
    ('Blaze', '烈焰', 'BLZ', 'ff5954'),
    ('Summit', '雪峰', 'SUM', '1ac6bd'),
    ('Royals', '金冠', 'RYL', 'ffc43e'),
    ('Luna', '弯月', 'LUN', '6276ff'),
    ('Sails', '轻舟', 'SAI', '3ad8ff'),
    ('Clover', '四叶草', 'CLV', '37ce6d'),
    ('Comets', '彗星', 'CMT', 'ff7655'),
    ('Harbor', '海港', 'HBR', '4f84ff'),
    ('Frost', '冰晶', 'FRS', '4bd3ec'),
    ('Ruby', '红宝石', 'RBY', 'f34388'),
    ('Solar', '旭日', 'SOL', 'ff9835'),
    ('Pines', '青松', 'PNE', '14c394'),
    ('Nova', '新星', 'NVA', '8365ff'),
    ('Bloom', '繁花', 'BLM', 'ff80ba'),
    ('Fort', '城堡', 'FRT', '5288ea'),
    ('Cherries', '樱桃', 'CHR', 'f3495b'),
    ('Kites', '纸鸢', 'KTE', '66b141'),
    ('Ocean', '海浪', 'OCN', '258dec'),
    ('Rocket', '火箭', 'RKT', 'fa6225'),
    ('Compass', '罗盘', 'CMP', '27d1c0'),
    ('Sound', '旋律', 'SND', 'b867e3'),
    ('Wings', '飞翼', 'WNG', '70bfff'),
    ('Arrows', '神箭', 'ARW', 'e34363'),
    ('Trident', '三叉戟', 'TID', '346bdd'),
    ('Dawn', '晨曦', 'DWN', 'ffc046'),
    ('Reef', '珊瑚', 'REF', 'fe735f'),
    ('Lotus', '莲花', 'LOT', 'eb5fad'),
    ('Bridge', '虹桥', 'BRG', '65be97'),
    ('Rings', '同心', 'RNG', '8d73dc'),
    ('Rain', '雨滴', 'RAN', '48b5fb'),
    ('Bamboo', '翠竹', 'BAM', '9acc3e'),
    ('Wind', '旋风', 'WND', 'fc9931'),
    ('Beacon', '灯塔', 'BCN', '4389ce'),
    ('Gold Cup', '金杯', 'CUP', 'e89a39'),
)
_INK = (9, 21, 39)
_WHITE = (255, 254, 242)
_GOLD = (255, 219, 80)


def _mix(a, b, amount):
    return tuple(round(x+(y-x)*amount) for x, y in zip(a, b))


def _ring(x, y, radius, n, angle=-tau/4):
    return tuple((x+radius*cos(angle+tau*i/n), y+radius*sin(angle+tau*i/n)) for i in range(n))


def _star(x, y, radius, n=5, inner=.47):
    outer = _ring(x, y, radius, n)
    inset = _ring(x, y, radius*inner, n, -tau/4+tau/(2*n))
    return [pt for pair in zip(outer, inset) for pt in pair]


def _crest(code, color, mood):
    # 画布四倍采样，全部图形只用矢量轮廓，缩到积分榜的小图标仍有清晰的外框。
    image = pygame.Surface((320, 360), pygame.SRCALPHA)

    def point(x, y):
        return round(4*x), round(4*y)

    def disc(c, x, y, r):
        pygame.draw.circle(image, c, point(x, y), round(4*r))

    def poly(c, *points):
        pygame.draw.polygon(image, c, [point(*p) for p in points])

    def line(c, width, *points):
        path = [point(*p) for p in points]
        pygame.draw.lines(image, c, False, path, round(width*4))
        for p in path:
            pygame.draw.circle(image, c, p, round(width*2))

    rim = (_WHITE, _GOLD, (139, 190, 228))[mood]
    if mood == 2:
        color = _mix(color, (79, 98, 132), .52)
    dark = _mix(color, _INK, .62)
    field = _mix(color, _INK, .34)
    crest = ((40, 3), (55, 9), (74, 11), (77, 12), (77, 37), (75, 50), (70, 62),
             (61, 73), (50, 81), (40, 87), (30, 81), (19, 73), (10, 62), (5, 50),
             (3, 37), (3, 12), (6, 11), (25, 9))
    for fraction, fill in ((1, _INK), (.92, rim), (.85, dark), (.79, color)):
        poly(fill, *((40+(x-40)*fraction, 44+(y-44)*fraction) for x, y in crest))
    poly(field, (11, 20), (40, 34), (69, 20), (69, 37), (67, 49), (63, 57),
         (55, 66), (40, 77), (25, 66), (17, 57), (13, 49), (11, 37))
    # 中央纹章与下方足球互相搭接，两边露出球衣主色。
    disc(dark, 40, 37, 23)
    disc(field, 40, 37, 20.8)
    disc(dark, 40, 37, 19.4)
    a = _GOLD if mood == 1 else _mix(color, _WHITE, .42)
    w = _WHITE
    if code == 'BLT':
        poly(w, (40, 20), (52, 20), (42, 33), (52, 33), (32, 55), (37, 40), (29, 40))
    elif code == 'ORB':
        disc(w, 40, 37, 12)
        line(field, 5, (25, 46), (38, 42), (49, 36), (55, 31))
        line(a, 3, (26, 39), (23, 43), (24, 45), (30, 45), (42, 40), (54, 33), (57, 29), (54, 28))
    elif code == 'BLZ':
        poly(w, (41, 19), (39, 28), (45, 34), (48, 26), (54, 40), (51, 47),
             (44, 53), (35, 53), (28, 47), (26, 37), (32, 31), (32, 37))
        poly(color, (38, 33), (46, 44), (44, 50), (38, 52), (33, 45))
    elif code == 'SUM':
        poly(a, (22, 46), (33, 29), (46, 46))
        poly(w, (30, 46), (44, 23), (58, 46))
        poly(field, (38, 46), (44, 36), (50, 46))
        disc(_GOLD, 31, 26, 3.5)
    elif code == 'RYL':
        poly(_GOLD, (24, 29), (33, 36), (40, 24), (47, 36), (56, 29), (51, 44), (29, 44))
        for x,y in ((24, 29), (40, 24), (56, 29)):
            disc(w, x, y, 2.5)
        line(w, 3, (31, 48), (49, 48))
    elif code == 'LUN':
        disc(w, 39, 37, 15)
        disc(dark, 45, 31, 13)
        poly(_GOLD, *_star(46, 31, 8, 4))
    elif code == 'SAI':
        poly(w, (39, 20), (39, 41), (25, 41))
        poly(a, (43, 25), (54, 41), (43, 41))
        poly(w, (24, 44), (56, 44), (49, 50), (31, 50))
    elif code == 'CLV':
        for x,y in _ring(40, 37, 8.7, 4, tau/8):
            disc(w, x, y, 7.8)
        disc(color, 40, 37, 3)
    elif code == 'CMT':
        for offset in (-6, 1, 8):
            line(a, 3, (33+offset, 36+offset), (46+offset, 23+offset))
        disc(dark, 35, 42, 12)
        poly(w, *_star(35, 42, 12))
    elif code == 'HBR':
        disc(w, 40, 26, 6)
        disc(dark, 40, 26, 2.6)
        line(w, 4, (40, 31), (40, 51))
        line(w, 4, (32, 35), (48, 35))
        line(w, 4, (26, 40), (30, 46), (40, 51), (50, 46), (54, 40))
    elif code == 'FRS':
        for x,y in _ring(40, 37, 16, 6):
            line(w, 3.3, (40,37), (x,y))
            disc(a, x,y,2.8)
        poly(w, *_ring(40,37,8,6))
        disc(field,40,37,3)
    elif code == 'RBY':
        poly(w, (23, 33), (31, 24), (49, 24), (57, 33), (40, 52))
        line(color, 2, (26, 34), (54, 34))
        line(color, 2, (39, 49), (33, 34), (40, 25), (47, 34), (41, 49))
    elif code == 'SOL':
        poly(_GOLD, *_star(40,37,18,10,.65))
        disc(dark,40,37,10)
        disc(w,40,37,8)
    elif code == 'PNE':
        line(a, 4, (40,45), (40,51))
        for i in range(3):
            y = 20+7*i
            poly(w, (40,y), (49+i*3,y+12), (31-i*3,y+12))
    elif code == 'NVA':
        poly(w, *_star(40,38,18))
        poly(color, *_star(40,38,8))
    elif code == 'BLM':
        for x,y in _ring(40,37,10,6):
            disc(w,x,y,6)
        disc(dark,40,37,8)
        disc(_GOLD,40,37,5.5)
    elif code == 'FRT':
        poly(w, (27,25),(33,25),(33,30),(37,30),(37,25),(43,25),(43,30),(47,30),
             (47,25),(53,25),(53,35),(50,35),(52,49),(28,49),(30,35),(27,35))
        line(dark, 8, (40,43), (40,49))
    elif code == 'CHR':
        line(a, 3.5, (31,42),(41,26),(48,42))
        poly(a, (40,27),(46,22),(54,24),(48,29))
        for x in (31,48):
            disc(w,x,43,7.5)
            disc(color,x-2,41,2)
    elif code == 'KTE':
        poly(w, (40,20),(53,30),(40,47),(27,30))
        poly(color, (40,23),(49,30),(40,30),(40,42),(31,30),(40,30))
        line(w, 3, (40,45),(45,48),(41,52))
    elif code == 'OCN':
        for y in (30,38,46):
            line(w if y==38 else a, 4, (26,y),(32,y-3),(40,y+1),(48,y-3),(54,y))
    elif code == 'RKT':
        poly(a,(34,34),(26,40),(26,47),(40,42),(54,47),(54,40),(46,34))
        poly(w,(40,19),(33,30),(33,43),(47,43),(47,30))
        disc(field,40,32,4)
        poly(_GOLD,(36,46),(44,46),(40,54))
    elif code == 'CMP':
        disc(a,40,37,14)
        disc(dark,40,37,11)
        poly(w,(53,24),(45,42),(27,50),(35,32))
        poly(color,(45,42),(27,50),(35,32))
    elif code == 'SND':
        poly(w,(31,28),(51,23),(51,31),(31,36))
        for x,y in ((33,46),(49,42)):
            line(w,3.5,(x,y),(x,y-16))
            disc(w,x-4,y,5.5)
    elif code == 'WNG':
        for d in (-1,1):
            for i in range(3):
                y = 30+i*6
                line(w, 4, (40+d*5,y+3), (40+d*(15-3*i),y-2))
        poly(_GOLD, *_star(40,37,8))
    elif code == 'ARW':
        line(w, 5,(29,48),(46,31))
        poly(w,(53,24),(49,39),(38,28))
        poly(a,(26,40),(33,38),(39,44),(37,51),(26,51))
    elif code == 'TID':
        line(w,4,(40,23),(40,51))
        line(w,4,(28,29),(28,39),(40,42),(52,39),(52,29))
        for x,y in ((28,26),(40,19),(52,26)):
            poly(w,(x,y),(x-5,y+7),(x+5,y+7))
    elif code == 'DWN':
        disc(_GOLD,40,39,11)
        poly(dark,(25,39),(55,39),(55,47),(25,47))
        for i in range(3):
            line(w, 2.5, (25+4*i,40+4*i),(55-4*i,40+4*i))
        for x,y in _ring(40,39,16,8):
            if y<39:
                disc(w,x,y,2)
    elif code == 'REF':
        line(w,5,(40,23),(40,50))
        for d in (-1,1):
            line(w,4,(40,43),(28 if d<0 else 52,38),(40+d*12,29))
            line(w,3,(40,34),(40+d*6,29),(40+d*6,25))
        line(w,4,(33,49),(47,49))
    elif code == 'LOT':
        poly(w,(40,20),(47,33),(40,47),(33,33))
        for d in (-1,1):
            poly(a,(40,49),(40+d*13,44),(40+d*17,30),(40+d*9,34))
    elif code == 'BRG':
        for x in (31,49):
            line(w, 4,(x,27),(x,47))
        line(w, 3,(24,36),(31,29),(36,34),(44,34),(49,29),(56,36))
        line(a, 4,(25,42),(55,42))
    elif code == 'RNG':
        disc(w,34,37,11)
        disc(dark,34,37,7)
        disc(a,46,37,11)
        disc(dark,46,37,7)
        line(w, 4,(40,30),(43,36))
    elif code == 'RAN':
        disc(w,40,41,11.5)
        poly(w,(40,20),(29,37),(51,37))
        line(color,3,(34,41),(35,45),(39,47))
    elif code == 'BAM':
        line(w,4,(36,25),(36,50))
        for x,y in ((35,28),(35,40)):
            poly(a,(x,y),(x+9,y-7),(x+16,y-6),(x+11,y-1))
            poly(w,(x,y+5),(x-6,y-3),(x-11,y-2),(x-7,y+4))
    elif code == 'WND':
        for turn in range(3):
            points = [(40+r*cos(turn*tau/3+r*.09),37+r*sin(turn*tau/3+r*.09)) for r in range(3,17)]
            line(w,5,*points)
        disc(a,40,37,5)
    elif code == 'BCN':
        poly(w,(34,30),(46,30),(49,50),(31,50))
        poly(color,(34,38),(46,34),(47,40),(33,45))
        line(w, 3,(32,29),(40,22),(48,29))
        for d in (-1,1):
            poly(_GOLD,(40+9*d,33),(40+16*d,29),(40+16*d,37))
    elif code == 'CUP':
        line(w,3,(31,29),(25,29),(28,37),(40,41),(52,37),(55,29),(49,29))
        poly(_GOLD,(30,24),(50,24),(48,37),(40,44),(32,37))
        line(_GOLD,4,(40,42),(40,49))
        line(w,3,(33,49),(47,49))

    # 足球缝线简化为中央五边形和五条边缝，不依赖字体或额外图片。
    disc(_INK,40,65,10)
    disc(w,40,65,8.4)
    pentagon = _ring(40,65,4,5)
    poly(_INK,*pentagon)
    for p,q in zip(pentagon,_ring(40,65,8,5)):
        line(_INK,1.2,p,q)
        disc(_INK,*q,2.2)
    for d in (-1,1):
        if mood == 1:
            poly(_INK,*_star(40+29*d,12,10))
            poly(_GOLD,*_star(40+29*d,12,8))
            poly(w,*_star(40+26*d,53,5,4))
        elif mood == 2:
            line(rim,3,(40+28*d,24),(40+25*d,31))
    return pygame.transform.smoothscale(image, ch.PORTRAIT_SIZE)


@lru_cache(maxsize=36)
def _sprites(index):
    _, _, code, hex_color = _CLUBS[index]
    color = tuple(bytes.fromhex(hex_color))
    return color, tuple(_crest(code, color, mood) for mood in range(3))


def reserves(roster, count):
    """按稳定编号生成候补队徽，不改动已有的球员、队名或简称。"""
    used = {s.casefold() for p in roster for s in (p.name, p.zh_name, p.nick)}

    def unique(label):
        candidate = label
        n = 1
        while candidate.casefold() in used:
            n += 1
            candidate = label + str(n)
        used.add(candidate.casefold())
        return candidate

    squad = []
    codes = (f"{prefix}{n:02d}" for prefix in "RSTUV" for n in range(1, 100))
    for i in range(count):
        name, chinese, nick, _ = _CLUBS[i]
        if nick.casefold() in used:
            nick = next(code for code in codes if code.casefold() not in used)
        color, faces = _sprites(i)
        # 球队换边时保持队徽的方向，避免左右镜像改变图案。
        squad.append(ch.Character(f"reserve-{i+1:02d}", unique(name), unique(nick),
                                  color, (faces, faces), unique(chinese)))
    return squad
