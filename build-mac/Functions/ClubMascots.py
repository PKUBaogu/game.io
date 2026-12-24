"""原创俱乐部吉祥物。按欧冠名单的固定序号生成左右可镜像的三个比赛状态。"""
from functools import lru_cache
from math import cos, hypot, sin, tau

import pygame


# 动物、毛色、花纹、配色、头饰。顺序不随衣柜或自定义球员的排序改变。
_CLUBS = (
    ('dragon',  '2255CB', 'CB175B', 'FFD647', 'split'),      # Barcelona
    ('eagle',   'FFFFFF', '7045D7', 'FFD04B', 'crown'),      # Real Madrid
    ('bear',    'F1354E', 'FFFFFF', '35B7FE', 'diamonds'),   # Bayern
    ('shark',   '7DD8FF', '243A80', 'FFBE58', 'waves'),      # Manchester City
    ('dino',    'F03549', 'FFFDF3', 'FFC149', 'bolt'),       # Arsenal
    ('lynx',    '324586', 'F42851', 'FFFFFF', 'stripe'),     # Paris
    ('snake',   '2772FF', '16203F', '7CFAF2', 'scales'),     # Inter
    ('raccoon', 'F03A50', '263B83', 'FFFFFF', 'triple'),     # Atlético
    ('ibis',    'E82644', 'FCA41E', '62F4CA', 'plumes'),     # Liverpool
    ('lion',    '4997FF', '1939A6', 'FFD957', 'crown'),      # Chelsea
    ('devil',   'FE344F', '80243D', 'FFD337', 'tuft'),       # Man United
    ('bee',     'FFE432', '22223A', 'FFF693', 'bands'),      # Dortmund
    ('eagle',   'F23D45', 'FFFFFF', 'FFCD46', 'tuft'),       # Benfica
    ('dragon',  '1281F9', 'FFFFFF', '70E8FF', 'stripe'),     # Porto
    ('lion',    '58D9A0', '09785D', 'FFDC4B', 'bands'),      # Sporting
    ('hare',    '3789FF', '1E2544', 'E6F8FF', 'chevron'),    # Atalanta
    ('rooster', 'FEFEFF', '232B61', 'FFD050', 'comb'),       # Tottenham
    ('lion',    'A8E5FF', '8E2E55', 'FFDC6B', 'star'),       # Aston Villa
    ('octopus', 'FFE632', '2257B2', 'F54245', 'bubble'),     # Villarreal
    ('bull',    'FFFFFF', 'E32146', 'FFBB44', 'tuft'),       # Sevilla
    ('lion',    'FFF8E6', '234CAA', 'F13A4B', 'stripe'),     # Lyon
    ('zebra',   'FFFFFF', '25263D', 'FFE190', 'stripes'),    # Juventus
    ('devil',   '394255', 'F52E4B', 'FF7552', 'triple'),     # Milan
    ('cat',     'FAFAFF', 'E32349', 'FFCB42', 'stripe'),     # Ajax
    ('parrot',  '298FF4', 'FDFEFF', 'FFCF41', 'plumes'),     # Espanyol
    ('dolphin', '46C8FC', 'FFFFFF', 'FFCA59', 'star'),       # Marseille
    ('bear',    'FFFEFC', '245BBD', '75C6F6', 'chevron'),    # Copenhagen
    ('stag',    '31C881', '0A675C', 'F33352', 'stripe'),     # Legia
    ('fox',     '3476FF', 'EE3544', 'FFFFFF', 'checks'),     # Dinamo Zagreb
    ('lynx',    'FFDE32', '293048', 'FFF5AE', 'bolt'),       # Bodø
    ('fox',     'F24240', '202D45', 'FFFFFF', 'triple'),     # Eindhoven
    ('panda',   'FFFFFF', 'D62341', '252A44', 'split'),      # Feyenoord
    ('bulldog', 'F2374C', '263A69', 'FFFFFF', 'chevron'),    # Lille
    ('gull',    'FFFFFF', '287CEA', 'FFCA3C', 'waves'),      # Brighton
    ('eagle',   '8EDCFF', 'FFFFFF', 'FFD163', 'plumes'),     # Lazio
    ('wolf',    'B02C3F', '682242', 'FFB030', 'tuft'),       # Roma
    ('wolf',    '82DC4B', '147662', 'F7FFF7', 'chevron'),    # Wolfsburg
    ('bat',     '3E405D', 'FB6842', 'FFCD33', 'stripe'),     # Valencia
    ('hare',    'F9FDFF', '2463D5', 'FFC636', 'crown'),      # Real Sociedad
    ('bulldog', '295BE1', 'FFFAF0', '7CE1FF', 'stripe'),     # Everton
    ('ram',     '9A385B', '9BDCFF', 'FFDE88', 'tuft'),       # West Ham
    ('heron',   'FFB9D8', '342944', 'FA609F', 'plumes'),     # Miami
    ('cheetah', 'FFDC42', '2454BF', 'F8FCFF', 'spots'),      # Al Nassr
    ('whale',   '435574', 'FFFFFF', '58D1FF', 'bubble'),     # Santos
    ('stag',    'EBFFF0', '0FB179', 'FFCD4B', 'clover'),     # Celtic
    ('tiger',   '3178FD', '1D2D70', 'F84756', 'stripes'),    # Rangers
    ('lion',    'FFB634', 'D32347', 'FFE06E', 'tuft'),       # Galatasaray
    ('canary',  'FFE136', '263268', 'FFFFFF', 'plumes'),     # Fenerbahçe
    ('cat',     '444560', 'FFCF36', 'FFED96', 'star'),       # Sheriff
    ('eagle',   '3F445D', 'FFFEFA', 'F23B53', 'chevron'),    # Beşiktaş
)

_INK = (18, 19, 42)
_WHITE = (255, 255, 253)
_ICE = (224, 240, 255)
_LEMON = (255, 222, 60)
_BIRDS = {'eagle', 'ibis', 'rooster', 'parrot', 'gull', 'heron', 'canary'}
_SCALE = 8


def _mix(a, b, t):
    return tuple(round(x+(y-x)*t) for x, y in zip(a, b))


def _path(x, y, *segments):
    """两项表示直线终点，四项表示二次贝塞尔的控制点和终点。"""
    points = [(x, y)]
    for segment in segments:
        if len(segment) == 4:
            cx, cy, x1, y1 = segment
            for n in range(1, 13):
                t = n/12
                u = 1-t
                points.append((u*u*x+2*u*t*cx+t*t*x1, u*u*y+2*u*t*cy+t*t*y1))
        else:
            points.append(segment)
        x, y = segment[-2:]
    return points


def _ring(x, y, radii, n, rot=0):
    return [(x+radii[i % len(radii)]*sin(tau*i/n+rot),
             y-radii[i % len(radii)]*cos(tau*i/n+rot)) for i in range(n)]


def _pixel(x, y):
    # 脸部中线在 x=39，较宽的鬃毛和翅膀需要在左右两边都留出透明像素。
    return round((x+1)*_SCALE), round(y*_SCALE)


class _Head:
    def __init__(self, index):
        self.image = pygame.Surface((80*_SCALE, 90*_SCALE), pygame.SRCALPHA)
        self.kind, a, b, c, self.trim = _CLUBS[index]
        self.base, self.mark, self.accent = map(tuple, map(bytes.fromhex, (a, b, c)))
        self.shade = _mix(self.base, (21, 26, 85), .32)
        self.light = _mix(self.base, _WHITE, .43)
        self.bird = self.kind in _BIRDS

    def oval(self, ink, x, y, rx, ry=None, border=0):
        ry = rx if ry is None else ry
        a = _SCALE
        if border:
            self.oval(_INK, x, y, rx+border/2, ry+border/2)
            rx, ry = rx-border/2, ry-border/2
        rect = pygame.Rect(*_pixel(x-rx, y-ry), round(rx*2*a), round(ry*2*a))
        pygame.draw.ellipse(self.image, ink, rect)

    def stroke(self, ink, w, points, close=False):
        # 有斜率的线段按法线扩展成四边形，避免 pygame.draw.lines 在尖角处忽粗忽细。
        radius = max(1, round(.5*w*_SCALE))
        coords = [_pixel(x, y) for x, y in points]
        for p in coords:
            pygame.draw.circle(self.image, ink, p, radius)
        if close:
            coords.append(coords[0])
        for (x, y), (u, v) in zip(coords, coords[1:]):
            length = hypot(u-x, v-y)
            if not length:
                continue
            dx, dy = round((y-v)*radius/length), round((u-x)*radius/length)
            pygame.draw.polygon(self.image, ink, [(x+dx, y+dy), (u+dx, v+dy),
                                                   (u-dx, v-dy), (x-dx, y-dy)])

    def patch(self, ink, points, border=0):
        pygame.draw.polygon(self.image, ink, [_pixel(x, y) for x, y in points])
        if border:
            self.stroke(_INK, border, points, True)

    def silhouette(self):
        k, a, b, c = self.kind, self.base, self.mark, self.accent
        if k == 'lion':
            self.patch(b, _ring(39, 48, (38, 34), 24), 2.8)
            self.patch(_mix(b, _INK, .23), _ring(39, 50, (34, 28), 24))
        if k == 'shark' or k == 'dolphin':
            self.patch(a, _path(19, 27, (19, 13, 8, 7), (33, 7, 44, 24)), 3)
            self.patch(self.shade, _path(19, 11, (24, 15, 24, 25), (38, 25)))
        for d in (-1, 1):
            def side(points):
                return [(39+d*x, y) for x, y in points]

            def shape(color, points, border=0):
                self.patch(color, side(points), border)

            def line(color, width, points):
                self.stroke(color, width, side(points))

            if k in ('bear', 'panda', 'cheetah', 'tiger', 'lion'):
                x = 39+d*(23 if k == 'lion' else 22)
                y = 27 if k == 'lion' else 21
                self.oval(a if k != 'panda' else c, x, y, 12, border=2.8)
                self.oval(b, x, y+1, 6.9)
            elif k in ('cat', 'lynx', 'wolf', 'fox', 'raccoon', 'bat', 'stag', 'zebra'):
                tip = 4 if k in ('bat', 'lynx', 'wolf') else 9
                shape(a, _path(6, 26, (15, 14, 30, tip), (36, 22, 31, 42)), 3)
                shape(b, [(12, 27), (28, tip+7), (29, 32)])
                if k in ('lynx', 'bat'):
                    shape(c, [(22, 17), (28, tip+9), (28, 25)])
            elif k == 'hare':
                shape(a, _path(6, 26, (13, -1, 23, 3), (34, 5, 25, 36)), 2.8)
                shape(b, _path(12, 26, (16, 7, 23, 8), (29, 9, 21, 31)))
            elif k == 'bee':
                line(_INK, 3.5, _path(8, 23, (12, 9, 23, 9)))
                self.oval(b, 39+23*d, 9, 5.2, border=2.4)
                self.oval(self.light, 38+23*d, 7, 1.6)
                shape(_ICE, _path(24, 47, (40, 32, 38, 52), (36, 66, 20, 63)), 2.8)
            elif k in ('dragon', 'devil', 'bull'):
                horn = c if k == 'dragon' else _WHITE if k == 'bull' else b
                shape(horn, _path(9, 24, (27, 21, 31, 5), (40, 25, 25, 35)), 3)
                shape(_mix(horn, _INK, .28), _path(18, 25, (28, 23, 31, 14), (31, 30)))
                if k == 'dragon':
                    shape(b, [(23, 33), (37, 27), (34, 40), (38, 43), (27, 54)], 2.5)
            elif k == 'bulldog':
                shape(b, _path(7, 24, (18, 11, 33, 18), (40, 23, 35, 41), (24, 38)), 3)
                shape(_mix(b, _INK, .28), [(17, 21), (32, 23), (34, 36)])
            elif k == 'ram':
                x = 39+24*d
                self.oval(b, x, 28, 13, 17, 3)
                line(_INK, 2.4, _path(21, 37, (39, 23, 25, 20), (18, 19, 22, 28)))
            elif k == 'octopus':
                line(_INK, 13, _path(19, 67, (32, 80, 32, 61)))
                line(a, 7.6, _path(19, 67, (32, 80, 32, 61)))
                self.oval(self.light, 39+32*d, 61, 2)
            elif self.bird:
                shape(b, [(24, 36), (36, 32), (32, 45), (37, 44), (26, 59)], 2.6)
            if k == 'stag':
                for color, width in ((_INK, 8), (b, 3.4)):
                    line(color, width, _path(8, 29, (15, 18), (14, 7)))
                    line(color, width, [(15, 18), (23, 11)])
        if k in ('zebra', 'dino', 'dragon'):
            color = b if k != 'dino' else c
            self.patch(color, [(16, 23), (12, 11), (24, 13), (24, 4), (37, 10),
                               (41, 5), (53, 22), (37, 27)], 2.8)

    def coat(self):
        k, a, b, c = self.kind, self.base, self.mark, self.accent
        rx = 28 if k in ('lion', 'bee', 'octopus') else 31.5
        if k == 'snake':
            rx = 34
        self.oval(self.shade, 39, 50, rx, 32.8, 3.1)
        self.oval(a, 39, 47.5, rx-1.6, 28.7)
        self.stroke(self.light, 1.65, _path(20, 28, (25, 22, 35, 21.5)))
        if k in ('wolf', 'fox', 'lynx', 'raccoon', 'cat', 'cheetah', 'tiger', 'bat'):
            for d in (-1, 1):
                tips = [(29, 48), (35, 45), (32, 58), (37, 59), (25, 69)]
                edge = [(39+x*d, y) for x, y in tips]
                self.patch(a, edge)
                self.stroke(_INK, 3, edge)
                self.patch(a, [(39+x*d, y) for x, y in ((21, 46), (29, 45), (30, 59), (24, 70), (17, 59))])
                self.patch(b, [(39+x*d, y) for x, y in ((22, 56), (33, 50), (30, 56))])
        if k in ('wolf', 'fox', 'raccoon', 'lynx', 'stag', 'zebra'):
            self.patch(_ICE, _path(10, 58, (26, 57, 37, 64), (52, 55, 68, 58),
                                   (64, 78, 41, 79), (20, 79, 10, 58)))
        if (k == 'bear' and self.trim == 'diamonds') or k in ('parrot', 'canary', 'ibis', 'heron'):
            for x in (31, 56):
                self.oval(_mix(a, _WHITE, .78), x, 51, 12, 16)
        if k in ('dolphin', 'shark', 'whale', 'octopus'):
            self.patch(_WHITE, _path(39-rx+4, 59, (45, 63, 39+rx-3, 53),
                                     (66, 77, 43, 80), (19, 81, 39-rx+4, 59)))
        if k in ('bulldog', 'panda', 'raccoon'):
            for x in (30, 56):
                self.oval(c if k == 'panda' else b, x, 49, 13, 13.5)
        if k in ('dino', 'dragon'):
            for x, y, r in ((16, 39, 2), (14, 44, 1.6), (20, 36, 1.4), (20, 40, 1)):
                self.oval(c, x, y, r)
        if k == 'snake':
            for y in (42, 51, 60):
                self.patch(b, [(10, y-5), (18, y), (10, y+4)])

    def decoration(self):
        k, b, c, t = self.kind, self.mark, self.accent, self.trim
        if t == 'crown':
            self.patch(_LEMON, [(24, 8), (34, 14), (41, 4), (48, 14), (58, 8), (54, 25),
                                (28, 25)], 2.6)
            self.stroke((238, 140, 35), 2.3, [(30, 22), (52, 22)])
            self.patch(b, _ring(41, 17, (4.2,), 4))
        elif t in ('plumes', 'comb', 'tuft'):
            color = b if t == 'comb' else self.base if t == 'plumes' else c
            if t == 'comb':
                self.patch(b, _path(23, 23, (9, 5, 26, 11), (26, 0, 38, 8),
                                    (51, 0, 50, 14), (63, 11, 52, 26)), 2.9)
            else:
                plumes = _path(25, 26, (20, 14, 10, 12), (18, 8, 29, 14), (28, 9, 22, 5),
                               (34, 3, 41, 13), (43, 9, 51, 9), (46, 15, 54, 24))
                self.patch(color, plumes)
                self.stroke(_INK, 2.7, plumes)
                self.stroke(_mix(color, _WHITE, .6), 2, _path(31, 9, (36, 11, 38, 16)))
        elif t == 'stripe':
            self.patch(_WHITE, [(33, 20), (49, 21), (48, 32), (36, 32)])
            self.patch(b, [(36, 19), (46, 20), (46, 33), (39, 33)])
        elif t == 'split':
            self.patch(b, _path(37, 19, (62, 19, 68, 43), (47, 39), (46, 31), (39, 34)))
        elif t == 'triple':
            color = b if k == 'devil' else c
            for x, y in ((27, 22), (38, 19), (49, 21)):
                self.patch(color, [(x, y), (x+5, y), (x+8, 33), (x+3, 33)])
        elif t == 'stripes':
            for x, y in ((25, 24), (35, 19), (47, 21)):
                self.patch(b, [(x, y), (x+8, y-1), (x+5, 34)])
        elif t == 'diamonds':
            for i in range(3):
                self.patch(c if i == 1 else b, _ring(32+8*i, 27, (5, 4), 4))
        elif t == 'checks':
            for i in range(4):
                for j in range(2):
                    x, y = 29+i*5, 22+j*5
                    self.patch(c if (i+j) % 2 else b, [(x, y), (x+5, y), (x+5, y+5), (x, y+5)])
        elif t == 'bolt':
            self.patch(c, [(36, 14), (49, 14), (42, 23), (50, 23), (32, 34),
                           (37, 25), (30, 25)], 1.9)
        elif t == 'star':
            self.patch(c if k != 'cat' else b, _ring(40, 24, (11, 5.7), 10), 1.8)
        elif t == 'chevron':
            self.stroke(b, 4.2, [(25, 25), (41, 31), (54, 25)])
        elif t == 'waves':
            self.stroke(b, 3.5, _path(25, 29, (30, 23, 36, 28), (41, 32, 47, 27), (51, 24, 55, 27)))
        elif t == 'bubble':
            for x, y, r in ((18, 18, 5), (29, 10, 3.8), (36, 18, 2)):
                self.oval((89, 205, 252), x, y, r, border=1.7)
                self.oval(_WHITE, x-r*.2, y-r*.3, r*.26)
        elif t == 'bands':
            color = b if k == 'bee' else _WHITE
            self.stroke(color, 4.1, _path(21, 28, (38, 22, 57, 28)))
            self.stroke(color, 2.3, _path(29, 32, (39, 29, 51, 32)))
        elif t == 'clover':
            self.stroke(b, 3, [(40, 23), (44, 33)])
            for x, y in ((34, 23), (46, 23), (40, 17)):
                self.oval(b, x, y, 6)
        elif t == 'spots':
            for x, y, r in ((27, 29, 2), (33, 24, 2), (40, 30, 3), (48, 24, 2), (53, 30, 1.6)):
                self.oval(b, x, y, r)
        elif t == 'scales':
            for x, y in ((31, 26), (47, 26), (39, 29)):
                self.patch(b, _ring(x, y, (5,), 4))

    def eyes(self, mood):
        for d, x in ((-1, 30), (1, 56)):
            def brow(points, width, ink=_INK):
                self.stroke(ink, width, [(x+d*dx, y) for dx, y in points])

            if mood == 1:
                self.oval((255, 136, 130), x+4*d, 55, 5.3, 2.3)
                brow(_path(-6.5, 49, (0, 35, 6.5, 49)), 6.4, _mix(self.light, _WHITE, .57))
                brow(_path(-6.5, 49, (0, 35, 6.5, 49)), 4.6)
                brow(_path(-5, 37, (0, 33, 5, 36)), 2.5)
                continue
            rx = 9.6 if d < 0 else 8.8
            self.oval(_ICE, x, 47.7, rx, 10.9, 2.45)
            self.oval(_WHITE, x, 46.4, rx-1.35, 8.1)
            px, py = (x+2.25, 47.7) if mood == 0 else (x+.6, 49)
            self.oval(_INK, px, py, 5.8, 7.5)
            self.oval(_mix(self.accent, _INK, .42), px+.1, py+3.2, 4, 3)
            self.oval(_INK, px+.2, py, 4.1, 5.2)
            self.oval(_WHITE, px-1.6, py-3.6, 2.2)
            self.oval(_WHITE, px+2.1, py+2, 1)
            if mood == 0:
                curve = _path(-8, 40, (-1, 39.1, 8, 34))
            else:
                curve = _path(-7, 33, (-2, 38, 8, 39))
                self.oval((133, 224, 255), x, 55, 5.5, 1.45)
            brow(curve, 5.8, _mix(self.light, _WHITE, .48))
            brow(curve, 3.75)

    def mouth(self, mood):
        k = self.kind
        reptile = k in ('dragon', 'snake', 'dino', 'shark', 'whale', 'dolphin')
        snout = k in ('zebra', 'bull', 'bulldog')
        if snout:
            self.oval((255, 203, 177), 44, 65, 17, 12, 2.1)
        elif reptile:
            if k in ('dragon', 'snake', 'dino'):
                self.oval(_mix(self.light, _WHITE, .4), 44, 65, 17, 11)
        elif not self.bird and k not in ('bee', 'devil', 'octopus'):
            self.oval((255, 248, 221), 44, 67, 15, 11)
            for x in (37, 51):
                self.oval((255, 250, 233), x, 62, 8.7, 6.9)
            self.patch(_INK, _path(38, 58, (44, 55, 50, 58), (50, 61, 44, 64),
                                   (38, 61, 38, 58)))
            self.oval((137, 144, 169), 42, 58.6, 2.3, .85)
        if snout or k in ('dragon', 'snake', 'dino'):
            for x in (39.5, 48.5):
                self.oval(_INK, x, 59, 1.7, 2.3)
        if self.bird:
            point = 60 if k in ('heron', 'ibis') else 56
            self.patch((255, 173, 38), _path(33, 62, (37, 49, 49, 56), (55, 58, point, 63),
                                            (47, 78, 33, 62)), 2.4)
            self.patch(_LEMON, _path(35, 61, (43, 50, point-2, 62)))
            if mood == 0:
                self.stroke(_INK, 2.25, _path(34, 62, (44, 66, point, 62)))
                return
            if mood == 2:
                self.stroke(_INK, 2.35, _path(35, 64, (44, 59, point-1, 64)))
                return
        if mood == 1:
            # 露出牙齿和舌头，闭眼时仍能在缩略图中辨认出笑脸。
            self.patch(_INK, _path(31, 63, (44, 66, 57, 62), (57, 76, 44, 77),
                                   (34, 77, 31, 63)), 1.8)
            self.patch((255, 96, 123), _path(36, 72, (44, 67, 53, 72), (44, 80, 36, 72)))
            self.patch(_WHITE, _path(34, 64, (44, 66, 55, 63), (54, 66),
                                     (44, 69, 35, 67)))
        elif mood == 2:
            self.stroke(_mix(self.light, _WHITE, .6), 4.8, _path(36, 70, (44, 61, 53, 70)))
            self.stroke(_INK, 3.2, _path(36, 70, (44, 61, 53, 70)))
        elif k == 'octopus':
            self.oval(self.mark, 44, 64, 8, 7.5, 2.3)
            self.oval(_INK, 44, 64, 4.8, 3.6)
        elif k in ('shark', 'dragon', 'devil', 'dino', 'bat'):
            self.patch(_INK, _path(32, 63, (43, 68, 57, 61), (48, 78, 32, 63)), 1.9)
            for x in (38, 50):
                self.patch(_WHITE, [(x-2, 64), (x+1, 68), (x+3, 63)])
        else:
            self.stroke(_INK, 2.8, _path(37, 66, (45, 70, 53, 64)))
            if k in ('hare', 'bee'):
                self.patch(_WHITE, [(42, 68), (49, 67), (48, 72), (43, 72)], 1.6)

    def expression(self, mood):
        img = self.image
        self.image = img.copy()
        self.mouth(mood)
        self.eyes(mood)
        if mood == 2:
            for x, y, r in ((20, 53, 6), (65, 53, 4.5)):
                self.patch((63, 198, 255), _path(x, y, (x+r*2, y+2*r, x, y+2.6*r),
                                                 (x-r*2, y+2*r, x, y)), 1.7)
                self.oval(_WHITE, x-r*.4, y+r*1.6, r*.24, r*.4)
        elif mood == 1:
            for x, y, r in ((10, 36, 8), (70, 27, 6.8), (68, 67, 6)):
                self.patch(_LEMON, _ring(x, y, (r, r*.4), 8), 1.9)
                self.patch(_WHITE, _ring(x, y, (r*.56, r*.18), 8))
        result = pygame.transform.smoothscale(self.image, (320, 360))
        self.image = img
        return result


@lru_cache(maxsize=len(_CLUBS))
def sprites(index):
    """返回从零编号的俱乐部头像。三张透明图依次为常态、进球、丢球。"""
    if not 0 <= index < len(_CLUBS):
        raise IndexError(index)
    head = _Head(index)
    head.silhouette()
    head.coat()
    head.decoration()
    return tuple(head.expression(mood) for mood in range(3))
