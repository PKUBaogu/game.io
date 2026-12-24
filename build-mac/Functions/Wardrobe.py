"""两个玩家共用的衣柜。图片、显示名和文件标识相互独立。"""
import json
import time
import unicodedata
import uuid
from dataclasses import dataclass, replace
from functools import cached_property
from math import dist
from typing import Optional
from pathlib import Path

import pygame
from PIL import Image, ImageFilter, ImageOps
from Functions import Language, Storage
from Functions.KitAtlas import CHAMPIONS_KITS, CLUB_COLORS, kit_images
from Functions.Language import tr


ROOT = Path("Resources/Shirt")
CUSTOM = ROOT / "Custom"
SIZE = (72, 64)
NAME_LIMIT = 32
# 文件标识与显示名称分开，改名和排序仍沿用同一个标识。
CLASSIC_KITS = {
    "Barcelona": ("Barcelona", "巴塞罗那", "BAR"),
    "Brazil": ("Brazil", "巴西", "BRA"),
    "Netherlands": ("Netherlands", "荷兰", "NED"),
    "PSG_White": ("Paris Saint-Germain", "巴黎圣日耳曼 · 白", "PSG"),
    "PSG_White_1": ("Paris Saint-Germain White I", "巴黎圣日耳曼 · 白一", "PSA"),
    "PSG_White_2": ("Paris Saint-Germain White II", "巴黎圣日耳曼 · 白二", "PSB"),
}
TEAM_KITS = {
    "ManCity": ("Manchester City", "曼彻斯特城", "MCI"),
    "Bayern": ("Bayern Munich", "拜仁慕尼黑", "BAY"),
    "ManUnited": ("Manchester United", "曼彻斯特联", "MUN"),
    "RealMadrid": ("Real Madrid", "皇家马德里", "RMA"),
    "Chelsea": ("Chelsea", "切尔西", "CHE"),
    "Juventus": ("Juventus", "尤文图斯", "JUV"),
    "Inter": ("Inter Milan", "国际米兰", "INT"),
    "Argentina": ("Argentina", "阿根廷", "ARG"),
    "Spain": ("Spain", "西班牙", "ESP"),
    "PKURed": ("PKU Women Red", "北大女足（红）", "PKR"),
    "PKUBlack": ("PKU Women Black", "北大女足（黑）", "PKB"),
    "LiChaSheng": ("Li Cha Sheng", "理叉生", "LCS"),
    "ZhengXinShe": ("Zheng Xin She", "政信社", "ZXS"),
    "Arsenal": ("Arsenal", "阿森纳", "ARS"),
}
ATLAS_KITS = {
    "AtleticoMadrid": ("Atlético Madrid", "马德里竞技", "ATM"),
    "Dortmund": ("Borussia Dortmund", "多特蒙德", "BVB"),
    "Liverpool": ("Liverpool", "利物浦", "LIV"),
    "ACMilan": ("AC Milan", "AC米兰", "ACM"),
    "England": ("England", "英格兰", "ENG"),
    "Italy": ("Italy", "意大利", "ITA"),
    "Portugal": ("Portugal", "葡萄牙", "POR"),
    "Germany": ("Germany", "德国", "GER"),
}
BUILTINS = {**CLASSIC_KITS, **TEAM_KITS, **ATLAS_KITS, **CHAMPIONS_KITS}
NATIONAL, CLUB, CUSTOM_KIT = range(3)
NATIONAL_KEYS = {"Brazil", "Netherlands", "Argentina", "Spain", "England", "Italy", "Portugal", "Germany"}
CAMPUS_KEYS = {"PKURed", "PKUBlack", "LiChaSheng", "ZhengXinShe"}


def _team_images(path):
    # 从同一张原图分别生成场上尺寸和双倍尺寸预览，避免校名和徽章先缩小再放大。
    with Image.open(path) as source:
        rgba = source.convert("RGBA")
    box = rgba.getchannel("A").point(lambda a: 255 if a >= 80 else 0).getbbox()
    if box is None:
        raise ValueError(f"Empty shirt image: {path.name}")
    cropped = rgba.crop(box).convert("RGBa")
    def render(size):
        jersey = cropped.resize(size, Image.Resampling.LANCZOS).convert("RGBA")
        return pygame.image.frombytes(jersey.tobytes(), size, "RGBA")
    return render((72,58)), render((144,116))


def valid_code(value):
    return isinstance(value, str) and 1 <= len(value) <= 3 and value.isascii() and value.isalpha()


def _palette(colors):
    if isinstance(colors, (tuple, list)) and len(colors) == 2 and all(
            isinstance(rgb, (tuple, list)) and len(rgb) == 3 and
            all(type(c) is int and 0 <= c <= 255 for c in rgb) for rgb in colors):
        return tuple(tuple(rgb) for rgb in colors)
    return ()


def detect_colors(image):
    """略过透明背景和黑色描边，合并阴影及缩放形成的相近颜色。"""
    rgba = Image.frombytes("RGBA", image.get_size(), pygame.image.tobytes(image, "RGBA"))
    rgba.thumbnail((144, 128))
    alpha = rgba.getchannel("A")
    pad = round(min(rgba.size) / 19)
    core = ImageOps.expand(alpha, pad).filter(ImageFilter.BoxBlur(pad))
    core = core.crop((pad, pad, pad+rgba.width, pad+rgba.height))
    if core.getextrema()[1] < 240:
        core = alpha
    threshold = min(252, core.getextrema()[1])
    if not threshold:
        return (255, 255, 255), (12, 30, 54)
    mask = core.point(lambda a: 255 if a >= threshold else 0)
    pixels = Image.new("RGBA", rgba.size)
    pixels.paste(rgba.convert("RGB"), mask=mask)
    indexed = pixels.quantize(64, method=Image.Quantize.FASTOCTREE).convert("RGBA")
    groups = {}
    for count, (r, g, b, a) in sorted(indexed.getcolors(), reverse=True):
        if not a:
            continue
        rgb = r, g, b
        key = next((color for color in groups if dist(color, rgb) < 80), rgb)
        groups[key] = groups.get(key, 0) + count
    primary = max(groups, key=groups.get)
    # 小徽章和抗锯齿噪点不单独成色。纯色款两种标志色相同。
    minimum = .035 * sum(groups.values())
    accents = [rgb for rgb, count in groups.items() if count >= minimum and dist(rgb, primary) > 100]
    second = max(accents, key=lambda color: groups[color]*(1+max(color)/512), default=primary)
    return primary, second


@dataclass(frozen=True)
class Outfit:
    key: str
    name: str
    image: pygame.Surface
    preview: Optional[pygame.Surface] = None
    zh_name: str = ""
    code: str = ""
    palette: tuple = ()

    @property
    def category(self):
        # 依据固定标识分组，编辑球衣图案或中英文名不影响分组。
        if self.key in NATIONAL_KEYS:
            return NATIONAL
        if self.key in CAMPUS_KEYS or self.key not in BUILTINS:
            return CUSTOM_KIT
        return CLUB

    @property
    def english_name(self):
        return self.name or (BUILTINS[self.key][0] if self.key in BUILTINS else self.key)

    @property
    def chinese_name(self):
        return self.zh_name or (BUILTINS[self.key][1] if self.key in BUILTINS else self.english_name)

    @property
    def display_name(self):
        return self.chinese_name if Language.current == "zh" else self.english_name

    @property
    def nick(self):
        if valid_code(self.code):
            return self.code.upper()
        if self.key in BUILTINS:
            return BUILTINS[self.key][2]
        letters = "".join(c for c in self.english_name if c.isascii() and c.isalpha())
        return letters[:3].upper() or "KIT"

    @cached_property
    def colors(self):
        return self.palette or detect_colors(self.preview or self.image)


def _read(folder, base=None):
    info = json.loads((folder / "profile.json").read_text("utf-8-sig"))
    name = info["name"]
    zh_name = info.get("zh_name", "")
    if not isinstance(name, str) or not isinstance(zh_name, str):
        raise ValueError("Invalid outfit name")
    name, zh_name = name.strip(), zh_name.strip()
    if not base:
        if not (name or zh_name):
            raise ValueError("Invalid outfit name")
        # 旧自定义球衣没有内置译名，沿用原来的单名。
        name, zh_name = name or zh_name, zh_name or name
    elif "zh_name" not in info:
        # 旧版内置款只存一个改名。含汉字的名字归入中文栏，另一栏沿用内置名。
        if any(unicodedata.name(char, "").startswith("CJK ") for char in name):
            name, zh_name = "", name
        elif base.key == "LiChaSheng" and name.casefold() == "lichadi":
            zh_name = Language.ZH["Lichadi"]
    path = folder / "shirt.png"
    fields = dict(name=name, zh_name=zh_name, code=info.get("nick", ""), palette=_palette(info.get("colors")))
    if base and not path.exists():
        return replace(base, **fields)
    return Outfit(folder.name, image=pygame.image.load(path), **fields)


def load_outfits():
    outfits, teams, defaults = [], [], []
    for key in BUILTINS:
        path = ROOT / (key + ".png")
        if key in TEAM_KITS and not path.is_file():
            continue
        if key in ATLAS_KITS or key in CHAMPIONS_KITS:
            try:
                item = Outfit(key, "", *kit_images(key), palette=CLUB_COLORS.get(key, ()))
            except FileNotFoundError:
                continue
        elif key in ("PSG_White_1", "PSG_White_2"):
            item = Outfit(key, "", pygame.image.load(path))
        else:
            item = Outfit(key, "", *_team_images(path))
        defaults.append(item)
        if (CUSTOM / "Deleted" / key).is_dir():
            continue
        folder = CUSTOM / key
        if (folder / "profile.json").exists():
            try:
                item = _read(folder, item)
            except (OSError, ValueError, TypeError, KeyError, pygame.error) as error:
                print(f"Using original outfit {key}  {error}")
        (outfits if key in CLASSIC_KITS else teams).append(item)
    for path in sorted(CUSTOM.glob("outfit-*/profile.json")):
        try:
            outfits.append(_read(path.parent))
        except (OSError, ValueError, TypeError, KeyError, pygame.error) as error:
            print(f"Skipping unreadable outfit {path.parent.name}  {error}")
    # 首次升级时将新球衣排到原有自定义衣物后面。之后按用户保存的顺序展示。
    return Storage.ordered(outfits + teams or defaults, CUSTOM)


def _check_name(value, outfits, original, field, label):
    if not value or not value.isprintable() or len(value) > NAME_LIMIT:
        raise ValueError(tr("{} must contain 1 to {} printable characters.", tr(label), NAME_LIMIT))
    # 新增内置款有可能与旧资料重名，没改动这一栏时允许原样保留。
    if original and value == getattr(original, field):
        return
    if any(getattr(other, field).casefold() == value.casefold() for other in outfits if other is not original):
        raise ValueError(tr("{} is already in use. Choose another.", tr(label)))


def save(outfits, original, name, image, *, zh_name=None, nick=None, colors=None):
    if original and zh_name is None:
        # 兼容旧的单名调用，只改当前界面的语言。
        if Language.current == "zh":
            name, zh_name = original.english_name, name
        else:
            zh_name = original.chinese_name
    # 老版本的调用只有一个名称。新界面传入两栏时分别校验，避免把空栏当作译名。
    if zh_name is None:
        zh_name = name
    name, zh_name = name.strip(), zh_name.strip()
    _check_name(name, outfits, original, "english_name", "English name")
    _check_name(zh_name, outfits, original, "chinese_name", "Chinese name")
    if nick is None:
        nick = original.nick if original else ""
    elif not valid_code(nick):
        raise ValueError(tr("Use 1–3 English letters for the short name."))
    if colors is None:
        colors = original.palette if original and image is original.image else ()
    elif not _palette(colors):
        raise ValueError(tr("Choose a valid color."))
    if image is None:
        raise ValueError(tr("Choose an outfit image."))
    if original:
        index = outfits.index(original)
        key = original.key
    else:
        key = f"outfit-{time.time_ns()}-{uuid.uuid4().hex}"
    images = {}
    fields = dict(name=name, zh_name=zh_name, code=nick.upper(), palette=_palette(colors))
    if not original or image is not original.image:
        if image.get_size() != SIZE or not image.get_bounding_rect():
            raise ValueError(tr("Choose an outfit image."))
        images["shirt.png"] = image
        item = Outfit(key, image=image, **fields)
    else:
        item = replace(original, **fields)
    info = dict(name=name, zh_name=zh_name, nick=item.nick, colors=item.colors)
    Storage.write_profile(CUSTOM / key, info, images)
    if original:
        outfits[index] = item
    else:
        outfits.append(item)
    return item
