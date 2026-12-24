"""比赛和统计页共用的主场标记。"""
from functools import lru_cache
import os
from pathlib import Path

import pygame
from PIL import Image, ImageDraw, ImageFont

from Functions import Button, Config, FieldArt as art
from Functions.Language import tr


@lru_cache(maxsize=2)
def _pitch(width):
    """用系统彩色 Emoji 字体渲染 🏟️，避免随游戏字体变成方框。"""
    try:
        path = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts/seguiemj.ttf"
        font = ImageFont.truetype(str(path), 128)
        image = Image.new("RGBA",(210,192))
        ImageDraw.Draw(image).text((0,24),"🏟️",font=font,embedded_color=True)
        image = image.crop(image.getbbox())
        image.thumbnail((width,width), Image.Resampling.LANCZOS)
        return pygame.image.frombytes(image.tobytes(),image.size,"RGBA")
    except (OSError, ValueError, AttributeError):
        # 未安装彩色字体时仍然显示带看台的体育场。
        icon = pygame.Surface((120,108),pygame.SRCALPHA)
        for y,h,color in ((30,71,(184,194,202)),(19,65,art.WHITE),(25,52,(77,114,146)),(51,23,(77,192,99))):
            pygame.draw.ellipse(icon,color,(5,y,110,h))
        for x in (22,54,87):
            pygame.draw.line(icon,art.WHITE,(x,5),(x,31),3)
            pygame.draw.polygon(icon,(250,90,54),[(x,2),(x+19,8),(x,17)])
        return pygame.transform.smoothscale(icon,(width,round(width*.9)))


def identity(scene, player, home_player, center, ink, *, size=20, limit=90, width=26):
    """按原始玩家编号显示身份。图标和文字一起居中，切换字体也不挤到比分。"""
    x, y = center
    text = Config.side_label(player)
    if Config.fixture and Config.fixture.hide_home:
        # 主场固定在左时只省略标记，实际主队仍享有主场优势。
        home_player = 0
    if not home_player:
        art.player_tag(scene, text, center, size+6, ink=ink)
        return
    compact = limit < 100
    venue = tr("Home" if player == home_player else "Away")
    gap = 3 if compact else 7
    badge_w = 34 if compact else 45
    icon_w = (min(width,18) if compact else width) if player == home_player else 0
    venue_size = size-2 if compact else size
    available = limit - badge_w - gap - (icon_w + gap if icon_w else 0)
    venue_w = min(Button.GameFont(Config.font, venue_size).size(venue)[0], available)
    start = x - (limit-available+venue_w)//2
    art.player_tag(scene, text, (start+badge_w//2,y), size+5, badge_w, ink)
    start += badge_w+gap
    if icon_w:
        art.stamp(scene, _pitch(icon_w), start+icon_w//2, y)
        start += icon_w+gap
    art.label(scene, venue, (start+venue_w//2,y), venue_size, ink, venue_w)
