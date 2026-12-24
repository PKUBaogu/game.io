"""Read the classic 2×2 and Champions League 3×3 uniform sheets."""
from functools import lru_cache
from pathlib import Path

import pygame
from PIL import Image

CHAMPIONS_KITS = {
    # Champions1.png
    'Benfica': ('Benfica', '本菲卡', 'SLB'),
    'Porto': ('FC Porto', '波尔图', 'FCP'),
    'SportingCP': ('Sporting CP', '葡萄牙体育', 'SCP'),
    'Atalanta': ('Atalanta', '亚特兰大', 'ATA'),
    'Tottenham': ('Tottenham Hotspur', '托特纳姆热刺', 'TOT'),
    'AstonVilla': ('Aston Villa', '阿斯顿维拉', 'AVL'),
    'Villarreal': ('Villarreal', '比利亚雷亚尔', 'VIL'),
    'Sevilla': ('Sevilla', '塞维利亚', 'SEV'),
    'Lyon': ('Olympique Lyonnais', '里昂', 'LYO'),
    # Champions2.png
    'Ajax': ('Ajax', '阿贾克斯', 'AJA'),
    'Espanyol': ('Espanyol', '西班牙人', 'RCD'),
    'Marseille': ('Olympique Marseille', '马赛', 'OM'),
    'Copenhagen': ('FC Copenhagen', '哥本哈根', 'CPH'),
    'LegiaWarsaw': ('Legia Warsaw', '华沙莱吉亚', 'LEG'),
    'DinamoZagreb': ('Dinamo Zagreb', '萨格勒布迪纳摩', 'DIN'),
    'BodoGlimt': ('Bodø/Glimt', '博德闪耀', 'BOD'),
    'PSV': ('PSV Eindhoven', '埃因霍温', 'PSV'),
    'Feyenoord': ('Feyenoord', '费耶诺德', 'FEY'),
    # Champions3.png
    'Lille': ('Lille', '里尔', 'LIL'),
    'Brighton': ('Brighton', '布莱顿', 'BHA'),
    'Lazio': ('Lazio', '拉齐奥', 'LAZ'),
    'Roma': ('Roma', '罗马', 'ROM'),
    'Wolfsburg': ('Wolfsburg', '沃尔夫斯堡', 'WOB'),
    'Valencia': ('Valencia', '瓦伦西亚', 'VAL'),
    'RealSociedad': ('Real Sociedad', '皇家社会', 'RSO'),
    'Everton': ('Everton', '埃弗顿', 'EVE'),
    'WestHam': ('West Ham United', '西汉姆联', 'WHU'),
    # Champions4.png
    'InterMiami': ('Inter Miami', '迈阿密国际', 'MIA'),
    'AlNassr': ('Al Nassr', '利雅得胜利', 'NSR'),
    'Santos': ('Santos', '桑托斯', 'SAN'),
    'Celtic': ('Celtic', '凯尔特人', 'CEL'),
    'Rangers': ('Rangers', '格拉斯哥流浪者', 'RAN'),
    'Galatasaray': ('Galatasaray', '加拉塔萨雷', 'GAL'),
    'Fenerbahce': ('Fenerbahçe', '费内巴切', 'FEN'),
    'Sheriff': ('Sheriff Tiraspol', '蒂拉斯波尔警长', 'SHF'),
    'Besiktas': ('Beşiktaş', '贝西克塔斯', 'BES'),
}

# A thin coloured collar can occupy less area than the black outline or
# shorts. Keep club colours on the scoreboard and in the home stands for
# those kits. An edited outfit always uses the player's choice instead.
CLUB_COLORS = {
    'SportingCP': ((0, 109, 55), (255, 255, 255)),
    'Atalanta': ((7, 70, 214), (16, 16, 18)),
    'Villarreal': ((255, 212, 4), (9, 33, 86)),
    'Sevilla': ((255, 255, 255), (225, 0, 26)),
    'Marseille': ((255, 255, 255), (0, 177, 232)),
    'DinamoZagreb': ((0, 39, 172), (255, 202, 0)),
    'Roma': ((143, 0, 33), (255, 159, 0)),
    'Valencia': ((255, 255, 255), (20, 20, 21)),
    'RealSociedad': ((0, 82, 211), (255, 255, 255)),
    'Celtic': ((0, 121, 62), (255, 255, 255)),
    'Fenerbahce': ((0, 22, 57), (255, 206, 1)),
}

# Transparent gutters on the four 1254 × 1254 sheets, in row-major order.
_GUTTERS = {
    'Champions1.png': ((440, 813), (420, 820)),
    'Champions2.png': ((432, 821), (422, 827)),
    'Champions3.png': ((430, 823), (425, 843)),
    'Champions4.png': ((431, 823), (417, 828)),
}
SHEETS = {
    'ClubsAtlas.png': ('AtleticoMadrid', 'Dortmund', 'Liverpool', 'ACMilan'),
    'NationsAtlas.png': ('England', 'Italy', 'Portugal', 'Germany'),
    **{name: tuple(CHAMPIONS_KITS)[i*9:i*9+9] for i, name in enumerate(_GUTTERS)},
}


@lru_cache(maxsize=1)
def _sheet(path, modified):
    # A wardrobe load reads adjacent sprites from the same PNG. Close the
    # file immediately and retain only the most recently decoded sheet.
    with Image.open(path) as source:
        return source.convert('RGBA')


def kit_images(key):
    sheet, index = next((name, keys.index(key)) for name, keys in SHEETS.items() if key in keys)
    path = Path('Resources/Shirt', sheet).resolve()
    source = _sheet(path, path.stat().st_mtime_ns)
    if sheet in _GUTTERS:
        xs, ys = _GUTTERS[sheet]
        xs = (0, *(round(x * source.width / 1254) for x in xs), source.width)
        ys = (0, *(round(y * source.height / 1254) for y in ys), source.height)
    else:
        xs = (0, source.width // 2, source.width)
        ys = (0, source.height // 2, source.height)
    row, col = divmod(index, len(xs)-1)
    tile = source.crop((xs[col], ys[row], xs[col+1], ys[row+1]))
    bounds = tile.getchannel('A').point(lambda v: 255 if v >= 80 else 0).getbbox()
    if not bounds:
        raise ValueError(f'Empty shirt in {sheet}: {key}')
    cropped = tile.crop(bounds).convert('RGBa')

    def render(size):
        scaled = cropped.resize(size, Image.Resampling.LANCZOS).convert('RGBA')
        return pygame.image.frombytes(scaled.tobytes(), size, 'RGBA')

    return render((72, 58)), render((144, 116))
