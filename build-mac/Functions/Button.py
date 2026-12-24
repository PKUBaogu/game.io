# -*- coding: utf-8 -*-
"""
Created on Fri Mar 31 21:06:06 2023

@author: YuQirui
"""

import os
import sys
import pygame
from Functions import Display as display
from Functions import Environment as e
from Functions import Color, Config as f
from Functions.GamePaths import SETTINGS

from functools import lru_cache


from pathlib import Path
import json


# 文件位置相对游戏根目录，首项沿用原版风格。比例用于协调字体的行高。
_MAPLE = (f.DEFAULTS.font_name, "Resources/Fonts/MapleMono/MapleMono-NF-CN-ExtraBold.ttf")
_WINDOWS = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
_FONTS = {
    "en": [
        ("Algerian", "Resources/ALGER.TTF", 1.0),
        ("Barlow ExtraBold", "Resources/BarlowSemiCondensed-ExtraBold.ttf", 0.96),
        ("Cooper Black", "Resources/COOPBL.TTF", 0.92),
        (*_MAPLE, 0.88),
    ],
    "zh": [
        ("微软雅黑", str(_WINDOWS / "msyhbd.ttc"), 0.80),
        ("站酷庆科黄油体", "Resources/Fonts/ZCOOL/ZCOOLQingKeHuangYou-Regular.ttf", 0.89),
        ("等线粗体", str(_WINDOWS / "Dengb.ttf"), 0.83),
        ("黑体", str(_WINDOWS / "simhei.ttf"), 0.84),
        (*_MAPLE, 0.79),
    ],
}
if sys.platform == "darwin":
    _FONTS["zh"].append(("苹方", "/System/Library/Fonts/PingFang.ttc", 0.80))
FONTS = {key: {name: (path, factor) for name, path, factor in rows if Path(path).is_file()}
         for key, rows in _FONTS.items()}
FONT_FILE = SETTINGS / "fonts.json"


def _preferences():
    try:
        data = json.loads(FONT_FILE.read_text("utf8"))
    except (ValueError, OSError):
        return {}
    return data if isinstance(data, dict) else {}


def default_fonts():
    return {lang: f.DEFAULTS.font_name if f.DEFAULTS.font_name in options else next(iter(options), "")
            for lang, options in FONTS.items()}


def load_fonts():
    data = _preferences()
    fonts = default_fonts()
    for lang, options in FONTS.items():
        if isinstance(data.get(lang), str) and data[lang] in options:
            fonts[lang] = data[lang]
    return fonts


selected_fonts = load_fonts()
all_caps = _preferences().get("all_caps", f.DEFAULTS.all_caps) is True


def save_fonts():
    try:
        FONT_FILE.parent.mkdir(exist_ok=True)
        pending = FONT_FILE.with_suffix(".json.tmp")
        pending.write_text(json.dumps(dict(selected_fonts, all_caps=all_caps), ensure_ascii=False), "utf8")
        pending.replace(FONT_FILE)
        return True
    except OSError:
        return False


@lru_cache(maxsize=96)
def _face(lang, name, size):
    path, factor = FONTS[lang].get(name, (None, 0.8))
    pixels = max(1, round(size*factor))
    try:
        return pygame.font.Font(path, pixels)
    except (pygame.error, OSError):
        return pygame.font.SysFont("microsoftyahei" if lang == "zh" else "arial", pixels, bold=True)


class _GameFont:
    def __init__(self, size, en, zh, uppercase):
        self.uppercase = uppercase
        self.pixels = size
        self.en, self.zh = en, zh

    def face(self, text):
        if text.isascii():
            return _face("en", self.en, self.pixels)
        font = _face("zh", self.zh, self.pixels)
        # 个别装饰字体不包含全部汉字或标点，缺字时整行回退。
        if not _covers(font, text):
            for alternate in ("微软雅黑", _MAPLE[0], "苹方", "站酷庆科黄油体"):
                if alternate in FONTS["zh"] and alternate != self.zh:
                    other = _face("zh", alternate, self.pixels)
                    if _covers(other, text):
                        return other
        return font

    def get_height(self):
        return _face("en", self.en, self.pixels).get_height()

    def size(self, text):
        text = text.upper() if self.uppercase else text
        return self.face(text).size(text)

    def render(self, text, antialias, color, background=None):
        text = text.upper() if self.uppercase else text
        return self.face(text).render(text, antialias, color, background)


@lru_cache(maxsize=512)
def _covers(font, text):
    return all(metric is not None for metric in font.metrics(text))


@lru_cache(maxsize=96)
def _game_font(size, en, zh, uppercase):
    return _GameFont(size, en, zh, uppercase)


def GameFont(path, size):
    return _game_font(size, selected_fonts["en"], selected_fonts["zh"], all_caps)


def language_icon():
    """重叠的两张翻译卡片，固定字形避免受界面字体或大小写开关影响。"""
    icon = pygame.Surface((160, 160), pygame.SRCALPHA)
    navy = (14, 34, 59)
    for text, rect, paper, ink in (
            ("文", (9, 13, 91, 93), (244, 250, 255), navy),
            ("A", (65, 59, 86, 90), (88, 226, 196), navy)):
        box = pygame.Rect(rect)
        pygame.draw.rect(icon, navy, box.inflate(10, 10), border_radius=19)
        pygame.draw.rect(icon, paper, box, border_radius=15)
        glyph = _face("zh", _MAPLE[0], 80).render(text, True, ink)
        glyph = glyph.subsurface(glyph.get_bounding_rect())
        icon.blit(glyph, glyph.get_rect(center=box.center))
    return pygame.transform.smoothscale(icon, (40, 40))


def day_night_icon():
    icon = pygame.Surface((160, 160), pygame.SRCALPHA)
    sun, moon = (255, 201, 57), (220, 242, 255)
    center = pygame.Vector2(59, 61)
    for angle in range(0, 360, 45):
        ray = pygame.Vector2(1, 0).rotate(angle)
        pygame.draw.line(icon, sun, center+ray*40, center+ray*53, 11)
    pygame.draw.circle(icon, sun, center, 30)
    pygame.draw.circle(icon, (0, 0, 0, 0), (103, 102), 56)
    pygame.draw.circle(icon, moon, (103, 102), 48)
    pygame.draw.circle(icon, (0, 0, 0, 0), (124, 82), 41)
    return pygame.transform.smoothscale(icon, (39, 39))


@lru_cache(maxsize=80)
def outlined(font, label, color):
    """给球场上方的文字加细描边，提高两种背景下的对比度。"""
    ink = font.render(label, True, color)
    border = (24, 30, 35) if sum(color[:3]) >= 380 else (245, 241, 223)
    edge = font.render(label, True, border)
    edge.set_alpha(175)
    result = pygame.Surface(ink.get_size(), pygame.SRCALPHA)
    r = 2 if font.get_height() >= 60 else 1
    for delta in ((-r, 0), (r, 0), (0, -r), (0, r)):
        result.blit(edge, delta)
    result.blit(ink, (0, 0))
    return result


#定义各种文本
def context(font,size,abc,color,fact,x,y,q,max_width=None,outline=False):
    font = GameFont(font, size)
    text = outlined(font, abc, color) if outline else font.render(abc, fact, color)
    if max_width and text.get_width() > max_width:
        text = pygame.transform.smoothscale(text, (max_width, round(text.get_height()*max_width/text.get_width())))
    center = text.get_rect()
    q.blit(text,(e.pitch_width/2-center[2]/2+x,y))
    return center

def rectbutton(q,m,n,x,y,lightimg,img,q0):
    button0 = pygame.draw.rect(q,Color.Transparent(0),(e.pitch_width/2+x-m/2,y-n/2,m,n),0)
    if button0.collidepoint(display.mouse_pos()):
        q.blit(lightimg,(e.pitch_width/2+x-m/2,y-n/2))    
    else:
        q.blit(img,(e.pitch_width/2+x-m/2,y-n/2)) 
    q0.blit(q,(0,0)) 
    return button0

def circbutton(q,x,y,r,lightimg,img,q0):
    button0 = pygame.draw.circle(q,Color.Transparent(0),(e.pitch_width/2+x,y),r)
    if button0.collidepoint(display.mouse_pos()):
        q.blit(lightimg,(e.pitch_width/2+x-r/2,y-r/2))    
    else:
        q.blit(img,(e.pitch_width/2+x-r/2,y-r/2)) 
    q0.blit(q,(0,0)) 
    return button0

def textbutton(font,size,abc,colorlight,color,fact,x,y,q,q0,outline=False):
    font = GameFont(font, size)
    button = pygame.Rect((0, 0), font.size(abc))
    button.center = (e.pitch_width//2 + x, y)
    ink = colorlight if button.collidepoint(display.mouse_pos()) else color
    text = outlined(font, abc, ink) if outline else font.render(abc, fact, ink)
    q.fill((0, 0, 0, 0), button)
    q.blit(text, button)
    q0.blit(q,(0,0))
    return button


def transrect(m,n,i,x,y,pitch):
    bg = pygame.Surface((m,n),pygame.SRCALPHA)
    bg.fill(Color.Transparent(i))
    pitch.blit(bg,(x,y))

pauseimg = pygame.image.load("./Resources/Pause.png")
pauselightimg = pygame.image.load("./Resources/Pauselight.png")
leftimg = pygame.image.load("./Resources/Left.png")
leftlightimg = pygame.image.load("./Resources/Leftlight.png")
rightimg = pygame.image.load("./Resources/Right.png")
rightlightimg = pygame.image.load("./Resources/Rightlight.png")
replayimg = pygame.image.load("./Resources/Replay.png")
replaylightimg = pygame.image.load("./Resources/Replaylight.png")
