# -*- coding: utf-8 -*-
"""
Created on Tue Mar 28 20:44:06 2023

@author: YuQirui
"""
import json
import time
import uuid
from dataclasses import dataclass, replace
from functools import lru_cache
from itertools import product
from string import ascii_uppercase
from pathlib import Path
from typing import NamedTuple
import pygame
import pymunk
import platform
import random
from Functions import Color
from Functions import Language, Storage, Wardrobe, Obstacles
from Functions import ChampionsPhotos
from Functions.ChampionsRoster import ROWS, PLAYERS, STAR_KEYS
from Functions.Language import tr
from Functions import Environment as e
from Functions import Ball
from Functions import Config as f
from Functions.PlayerArt import portrait, match_kit

PORTRAIT_SIZE = (320, 360)
# 头像素材的分辨率与场上球员的可见尺寸、碰撞半径分别控制。
MATCH_HEAD_SIZE = (76, 81)


def load_portrait(path):
    """旧素材和高分辨率照片统一以 320×360 载入，保留透明边和原始长宽比。"""
    from PIL import Image, ImageOps
    with Image.open(path) as source:
        image = source.convert("RGBA")
        if image.size != PORTRAIT_SIZE:
            image = ImageOps.pad(image, PORTRAIT_SIZE, method=Image.Resampling.LANCZOS)
        return pygame.image.frombytes(image.tobytes(), PORTRAIT_SIZE, "RGBA")


ROOT = Path("Resources/Character")
CUSTOM = ROOT / "Custom"
STATES = ("normal", "goal", "lose")
PREFIX = dict(ChenSixing="Yuan", TangMingchuan="Chuan", YuQirui="Rui",
              WangYuxiang="Xiangge", DaiWentao="David", CaoHaoyu="Haoyu",
              ZhuJunkai="Jinkai", WangZekai="Mukai", LiuHanyuan="Neigui",
              ZhaoMingrui="Mingrui", FuPengyu="Pengzi", LiuYiding="Ding",
              ZhongShuling="Suling", ZhangZhichao="Supia", ZhangXu="Xuge")


@dataclass(frozen=True)
class Character:
    key: str
    name: str
    nick: str
    col: tuple
    # 两组图片分别面向左右玩家，每组按正常、进球、丢球排列。
    sides: tuple
    zh_name: str = ""
    secondary: tuple = ()

    @property
    def display_name(self):
        return (self.zh_name or self.name) if Language.current == "zh" else self.name

    @property
    def colors(self):
        return self.col, self.secondary or self.col

    # 旧界面读取这几个属性时，都返回同一个共用简称。
    @property
    def display_nick(self):
        return self.nick

    score_code = zh_nick = display_nick

    def sprites(self, side):
        return [*self.sides[side - 1], self.col]


def identity(player, kit):
    """显示时借用球衣信息，不改变球员档案、头像、阵容或存档中的身份。"""
    if not f.shirt_names:
        return player
    primary, secondary = kit.colors
    return replace(player, name=kit.english_name, zh_name=kit.chinese_name,
                   nick=kit.nick, col=primary, secondary=secondary)


def _name(value, roster, language):
    label = tr("Chinese" if language == "zh" else "English")
    value = value.strip() if isinstance(value, str) else ""
    if not value or len(value) > 12 or not value.isprintable():
        raise ValueError(label + " · " + tr("{} must contain 1 to {} printable characters.", tr("Name"), 12))
    names = ((p.zh_name or p.name) if language == "zh" else p.name for p in roster)
    if any(other.casefold() == value.casefold() for other in names):
        raise ValueError(label + " · " + tr("{} is already in use. Choose another.", tr("Name")))
    return value


def valid_code(value):
    return isinstance(value, str) and 1 <= len(value) <= 3 and value.isascii() and value.isalnum()


def _fields(name, nick, color, roster, zh_name, *, loading=False):
    name = _name(name, roster, "en")
    zh_name = _name(zh_name, roster, "zh")
    nick = nick.strip() if isinstance(nick, str) else ""
    if not loading:
        if not valid_code(nick):
            raise ValueError(tr("Use 1–3 letters (A–Z) or digits (0–9) for the short name."))
        if any(p.nick == nick.upper() for p in roster):
            raise ValueError(tr("{} is already in use. Choose another.", tr("Short name")))
    if len(color) != 3 or not all(type(v) is int and 0 <= v <= 255 for v in color):
        raise ValueError(tr("Choose a valid color."))
    return dict(name=name, nick=nick.upper() if nick.isascii() else nick,
                zh_name=zh_name, col=tuple(color))


def _upgrade_codes(roster):
    """按固定加载顺序兼容旧简称，保留符合规则的简称和前导零。"""
    reserved = {p.nick for p in roster if valid_code(p.nick)}
    used = set()
    alternatives = ("".join(parts) for parts in product(ascii_uppercase, repeat=3))
    for i, player in enumerate(roster):
        code = player.nick
        if not valid_code(code) or code in used:
            chars = "".join(c.upper() for c in code+player.name if c.isascii() and c.isalnum())
            code = chars[:3] or "PLY"
            if code in reserved:
                code = next(c for c in alternatives if c not in reserved)
            roster[i] = replace(player, nick=code)
            reserved.add(code)
        used.add(code)
    return roster


def _with_changes(original, fields, changes):
    """只对新上传的状态生成镜像，其他状态保留原来左右两套图片。"""
    left, right = map(list, original.sides)
    for i, photo in changes.items():
        left[i] = photo
        right[i] = pygame.transform.flip(photo, True, False)
    return Character(original.key, sides=(tuple(left), tuple(right)), **fields)


def _read_profile(folder, roster, original=None):
    info = json.loads((folder / "profile.json").read_text("utf8"))
    # 旧资料优先沿用英文简称。旧中文简称符合规则时可用作后备。
    name = info["name"]
    nick = info.get("nick", "")
    if not valid_code(nick) and valid_code(info.get("zh_nick")):
        nick = info["zh_nick"]
    legacy_name = original.zh_name if original and name == original.name else name
    fields = _fields(name, nick, info["color"], roster, info.get("zh_name", legacy_name), loading=True)
    paths = [folder / f"{state}.png" for state in STATES]
    if original is not None:
        changes = {i: load_portrait(path) for i, path in enumerate(paths) if path.is_file()}
        return _with_changes(original, fields, changes)
    return custom_player(folder.name, fields, tuple(load_portrait(path) for path in paths))


def load_roster():
    roster, defaults = [], []
    lines = (ROOT / "Characterlist.txt").read_text("utf-8-sig").splitlines()
    for row in lines[1:]:
        if not row.strip():
            continue
        _, key, name, nick = row.split()
        sides = tuple(tuple(load_portrait(ROOT / key / f"{PREFIX[key]}{state}{i}.png")
                            for state in ("", "goal", "lose")) for i in (1, 2))
        alias = Language.ALIASES.get(name)
        player = Character(key, name, nick, getattr(Color, key), sides, alias or name)
        defaults.append(player)
        if (CUSTOM / "Deleted" / key).is_dir():
            continue
        folder = CUSTOM / key
        if (folder / "profile.json").is_file():
            try:
                player = _read_profile(folder, roster, player)
            except (OSError, ValueError, KeyError, TypeError, pygame.error) as error:
                print(f"使用原始球员资料 {key}  {error}")
        roster.append(player)
    for path in sorted(CUSTOM.glob("player-*/profile.json")):
        try:
            roster.append(_read_profile(path.parent, roster))
        except (OSError, ValueError, KeyError, TypeError, pygame.error) as error:
            print(f"跳过损坏的角色 {path.parent.name}  {error}")
    # 排序文件只决定个人名单。球星始终按关系表追加，不能覆盖原来的球员和简称。
    personal = Storage.ordered(_upgrade_codes(roster or defaults), CUSTOM)
    return _upgrade_codes(personal + _stars())


_STAR_KITS = {key: row[3] for key, row in zip(STAR_KEYS, PLAYERS)}
_MISSING_PALETTE = ((72, 162, 255), (255, 255, 255))


def _stars():
    kit_keys = {p[3] for p in PLAYERS}
    colors = {kit.key: kit.colors for kit in shirts if kit.key in kit_keys}
    players = []
    for index, key in enumerate(STAR_KEYS):
        en, nick, _, kit = PLAYERS[index]
        zh = ROWS[index][1].split('（')[0]
        primary, secondary = colors.get(kit, _MISSING_PALETTE)
        photos = list(ChampionsPhotos.sprites(index))
        for slot, state in enumerate(STATES):
            path = CUSTOM / key / (state+'.png')
            if path.is_file():
                try:
                    photos[slot] = load_portrait(path)
                except (OSError, ValueError, pygame.error):
                    pass
        fields = dict(name=en, nick=nick, col=primary, secondary=secondary, zh_name=zh)
        players.append(custom_player(key, fields, tuple(photos)))
    return players


def personal_players():
    """普通球员在总名单前部，球星和临时赛事候补不参与自定义球员排序。"""
    return [p for p in characterlist if not p.key.startswith(('star-', 'club-', 'reserve-'))]


def _change_personal(operation, *args):
    # Storage 只接收个人名单的副本，避免把固定球星顺序写入旧的 order.json。
    personal = personal_players()
    count = len(personal)
    left, right = operation(personal, CUSTOM, *args, min(p1num, count-1), min(p2num, count-1))
    characterlist[:count] = personal
    delta = len(personal)-count
    select_players(left if p1num < count else p1num+delta, right if p2num < count else p2num+delta)


def move_player(source, target):
    _change_personal(Storage.move, source, target)


def custom_player(key, fields, photos):
    if not isinstance(fields, dict):
        # 兼容旧版工具传入的 (name, nick, color)。
        name, nick, col = fields
        fields = _fields(name, nick, col, (), name)
    mirrored = tuple(pygame.transform.flip(pic, True, False) for pic in photos)
    return Character(key, sides=(photos, mirrored), **fields)


def _write_profile(player, changes):
    info = dict(name=player.name, nick=player.nick, zh_name=player.zh_name, color=player.col)
    images = {f"{STATES[i]}.png": photo for i, photo in changes.items()}
    Storage.write_profile(CUSTOM / player.key, info, images)


def _check_photos(photos):
    if len(photos) != 3 or any(pic is None or pic.get_size() != PORTRAIT_SIZE for pic in photos):
        raise ValueError(tr("Choose all three photos: normal, goal celebration and goal conceded."))


def _personal_fields(name, nick, color, zh_name, original=None):
    others = [p for p in personal_players() if p is not original]
    fields = _fields(name, nick, color, others, zh_name)
    if any(p.key in STAR_KEYS and p.nick == fields['nick'] for p in characterlist):
        raise ValueError(tr("{} is already in use. Choose another.", tr("Short name")))
    return fields


def add_player(name, nick, color, photos, *, zh_name=None):
    # 新建时允许只填一个全名，简称始终独立填写一次。
    if not zh_name or not zh_name.strip():
        zh_name = name
    elif not name.strip():
        name = zh_name
    fields = _personal_fields(name, nick, color, zh_name)
    _check_photos(photos)
    key = f"player-{time.time_ns()}-{uuid.uuid4().hex}"
    player = custom_player(key, fields, tuple(photos))
    _write_profile(player, dict(enumerate(photos)))
    index = len(personal_players())
    characterlist.insert(index, player)
    if max(p1num, p2num) >= index:
        select_players(p1num+(p1num >= index), p2num+(p2num >= index))
    return player


def update_player(original, name, nick, color, photos, *, zh_name=None):
    index = characterlist.index(original)
    _check_photos(photos)
    changes = {i: pic for i, pic in enumerate(photos) if pic is not original.sides[0][i]}
    if original.key in STAR_KEYS:
        # 球星允许替换三个场上状态，不改关系表的姓名、简称和俱乐部。
        if not changes:
            return original
        fields = dict(name=original.name, nick=original.nick, col=original.col,
                      secondary=original.secondary, zh_name=original.zh_name)
    else:
        if zh_name is None:
            if Language.current == "zh":
                zh_name, name = name, original.name
            else:
                zh_name = original.zh_name
        fields = _personal_fields(name, nick, color, zh_name, original)
    player = _with_changes(original, fields, changes)
    _write_profile(player, changes)
    characterlist[index] = player
    select_players(p1num, p2num)
    return player


def delete_player(player):
    if player.key in STAR_KEYS:
        raise ValueError('World Stars have permanent roster positions')
    if len(personal_players()) <= 1:
        raise ValueError(tr("Keep at least one player on the roster."))
    _change_personal(Storage.archive, player)


def refresh_identities():
    global p1, p2, p1list, p2list
    p1 = identity(characterlist[p1num], shirts[shirtnum1])
    p2 = identity(characterlist[p2num], shirts[shirtnum2])
    p1list, p2list = p1.sprites(1), p2.sprites(2)


def select_lineup(players, kits):
    global p1num, p2num, shirtnum1, shirtnum2, shirtimage1, shirtimage2
    p1num, p2num = players
    shirtnum1, shirtnum2 = kits
    shirtimage1, shirtimage2 = shirts[shirtnum1].image, shirts[shirtnum2].image
    refresh_identities()
    repic(1, 1)
    repic(2, 1)


def select_players(left, right):
    select_lineup((left, right), (shirtnum1, shirtnum2))


shirts = Wardrobe.load_outfits()
characterlist = load_roster()
# 使用角色标识保留默认阵容，允许用户改名、排序和删除。
def default_index(key, name, fallback):
    for index, player in enumerate(characterlist):
        if player.key == key:
            return index
    return next((i for i, p in enumerate(characterlist) if p.name.casefold() == name), fallback)


p1num = default_index("YuQirui", "baogu", 0)
p2num = default_index("ZhaoMingrui", "niupi", (p1num + 1) % len(characterlist))
shirtnum1 = next((i for i, shirt in enumerate(shirts) if shirt.key == "Brazil"), 0)
shirtnum2 = next((i for i, shirt in enumerate(shirts) if shirt.key == "PSG_White"), 0)
refresh_identities()

def _match_heads(sprites, scale):
    w, h = (n * scale for n in MATCH_HEAD_SIZE)
    size = max(1, round(w)), max(1, round(h))
    result = []
    for head in sprites[:3]:
        result.extend((portrait(head, size), w, h))
    return result


shirtscalex1 = 1.15
shirtscaley1 = 0.71
shirtscalex2 = 1.15
shirtscaley2 = 0.71
p1scaled = _match_heads(p1list, 1)
p2scaled = _match_heads(p2list, 1)


def select_shirts(left, right):
    select_lineup((p1num, p2num), (left, right))


def _set_star_colors(kit_key, palette):
    # 球衣顺序可变，按固定俱乐部标识同步颜色，保留用户已编辑的照片。
    for i, player in enumerate(characterlist):
        if _STAR_KITS.get(player.key) == kit_key:
            characterlist[i] = replace(player, col=palette[0], secondary=palette[1])


def save_outfit(original, name, image, *, zh_name=None, nick=None, colors=None):
    outfit = Wardrobe.save(shirts, original, name, image, zh_name=zh_name, nick=nick, colors=colors)
    _set_star_colors(outfit.key, outfit.colors)
    select_shirts(shirtnum1, shirtnum2)
    return outfit


def delete_outfit(outfit):
    if len(shirts) <= 1:
        raise ValueError(tr("Keep at least one outfit in the wardrobe."))
    indexes = Storage.archive(shirts, Wardrobe.CUSTOM, outfit, shirtnum1, shirtnum2)
    _set_star_colors(outfit.key, _MISSING_PALETTE)
    select_shirts(*indexes)


def alphabetize(wardrobe, subset=None):
    if wardrobe:
        select_shirts(*Storage.alphabetize(shirts, Wardrobe.CUSTOM, shirtnum1, shirtnum2, subset))
    else:
        _change_personal(Storage.alphabetize)


def move_outfit(source, target):
    select_shirts(*Storage.move(shirts, Wardrobe.CUSTOM, source, target, shirtnum1, shirtnum2))


shirtimage1, shirtimage2 = shirts[shirtnum1].image, shirts[shirtnum2].image

shirtrect1 = shirtimage1.get_rect()
shirtnew1 = match_kit(shirts[shirtnum1], shirtscalex1, shirtscaley1)
shirtnewrect1 = shirtnew1.get_rect()
shirtx1 = shirtnewrect1[2]
shirty1 = shirtnewrect1[3]

shirtrect2 = shirtimage2.get_rect()
shirtnew2 = match_kit(shirts[shirtnum2], shirtscalex2, shirtscaley2)
shirtnewrect2 = shirtnew2.get_rect()
shirtx2 = shirtnewrect2[2]
shirty2 = shirtnewrect2[3]


@lru_cache(maxsize=8)
def shoe_image(side, swapped, injured):
    """鞋色跟随玩家，鞋尖朝向随场上位置改变。"""
    player = 3-side if swapped else side
    image = pygame.image.load(f"./Resources/{'Disable' if injured else ''}foot{player}.png")
    return pygame.transform.flip(image, True, False) if swapped else image


def reset_shoes(swapped=False):
    global foot1image, foot1image0, foot2image, foot2image0
    foot1image = foot1image0 = shoe_image(1, swapped, False)
    foot2image = foot2image0 = shoe_image(2, swapped, False)


reset_shoes()

#玩家参数
pr1 = 36
mass1 = 100
acc1 = 0.45
jump1 = 125
vmax1 = 125
shoot1 = 0.022

pr2 = 36
mass2 = 100
acc2 = 0.45
jump2 = 125
vmax2 = 125
shoot2 = 0.022


class PlayerStats(NamedTuple):
    acc: float
    vmax: float
    shoot: float
    jump: float


def venue_factors(home_side, enabled):
    """返回场上左、右两侧的倍率。次回合玩家已换边，主场所在侧保持不变。"""
    if enabled and home_side in (1, 2):
        return (1.1, 0.9) if home_side == 1 else (0.9, 1.1)
    return 1.0, 1.0


def effective_stats(side, factor=1.0, penalty=False):
    """只在使用时叠加主客场倍率，保留道具和天气设定的基准值。"""
    if side == 1:
        acc, vmax, shoot, jump = acc1, vmax1, shoot1, jump1
    else:
        acc, vmax, shoot, jump = acc2, vmax2, shoot2, jump2
    z = f.pitch_zoom()
    return PlayerStats(acc * factor * z, vmax * factor * z, shoot * factor,
                       (jump if penalty else jump * factor) * z)


elas = 0.3
fric = 0.3

fr = 7
fm = 1
felas = 0.5
ffric = 0.1

setloc = 300
shootangle1 = 25
shootangle2 = 5
playercritic = 6000

prskr = 36
massskr = 5
elasskr = 2.4

def _start_x(side, order):
    if f.mode == "Penalty":
        return e.goalline1 + 200*order if side == 1 else e.goalline2 - 200*(1-order)
    return e.pitch_width/2 + (-setloc if side == 1 else setloc)


def player(space,i,ordernow):
    body = pymunk.Body(mass1 if i == 1 else mass2, 1e13*f.pitch_zoom()**2)
    shape = pymunk.Circle(body, (pr1 if i == 1 else pr2)*f.pitch_zoom())
    shape.elasticity, shape.friction = elas, fric
    body.position = _start_x(i,ordernow), e.ground-shape.radius
    space.add(body,shape)
    return shape


def foot(space,i,ordernow):
    zoom = f.pitch_zoom()
    body = pymunk.Body(fm, 1000*zoom**2)
    shape = pymunk.Circle(body, fr*zoom)
    shape.elasticity, shape.friction = felas, fric
    offset = ((pr1 if i == 1 else pr2) + (2 if f.mode == "Penalty" else -2))*zoom
    body.position = _start_x(i,ordernow) + (offset if i == 1 else -offset), e.ground-(fr+0.1)*zoom
    space.add(body,shape)
    return shape


def joint(body1,body2,space,i,ordernow):
    rejoint(body1,body2,body1.position,1,space,i)

def changeplayer(i,space,old,scale):
    repic(i,scale)
    oldpos = old.body.position
    radius = (pr1 if i == 1 else pr2)*scale*f.pitch_zoom()
    rest_y = e.ground_at(oldpos[0], radius)
    if oldpos[1] >= rest_y:
        oldpos = (oldpos[0],rest_y)
    oldvec = old.body.velocity
    # 体型变化和每轮换人都会重建关节，原关节与刚体同时退场。
    space.remove(*tuple(old.body.constraints), old, old.body)
    body = pymunk.Body((mass1 if i == 1 else mass2)*scale*scale,1e13*f.pitch_zoom()**2)
    body.center_of_gravity = (0,0)
    shape = pymunk.Circle(body,radius)
    shape.elasticity = elas
    shape.friction = fric
    body.position = oldpos
    body.velocity = oldvec
    space.add(body,shape)
    return (shape,oldpos)

def changefoot(i,space,old,oldpos,scale):
    if i == 1:
        p = -1
        pr = pr1
    elif i == 2:
        p = 1
        pr = pr2
    space.remove(old, old.body)
    body = pymunk.Body(fm*scale*scale,1000*f.pitch_zoom()**2)
    scale *= f.pitch_zoom()
    body.center_of_gravity = (0,0)
    shape = pymunk.Circle(body,fr*scale)
    shape.elasticity = felas
    shape.friction = fric
    body.position = (oldpos[0]-(pr+2)*p*scale,oldpos[1]+(pr-fr-0.1)*scale)
    body.velocity = 0,0
    space.add(body,shape)
    return shape

def rejoint(body1,body2,oldpos,scale,space,i):
    size = scale*f.pitch_zoom()
    pivot = oldpos[0] + (1 if i == 1 else -1)*shootangle1*size, oldpos[1] + shootangle2*size
    bodya = pymunk.constraints.PivotJoint(body1,body2,pivot)
    bodyb = pymunk.constraints.DampedRotarySpring(body1,body2,0,50000000*f.pitch_zoom()**2,0)
    bodyc = pymunk.RotaryLimitJoint(body1, body2, -0.001/scale, 0.001/scale)
    space.add(bodya)
    space.add(bodyb)
    space.add(bodyc)

def jumpcondition(i, ball, player1, player2, foot=None):
    # 使用实际碰撞体，兼容大球、大小球员与两侧不同大小的球门。
    player, other = (player1, player2) if i == 1 else (player2, player1)
    x, y = player.body.position
    r = player.radius
    if y >= e.ground_at(x,r) - 2:
        return True
    # 面向坡顶时，脚可能比身体更早着地。
    if e.slope and foot and foot.body.position.y >= e.ground_at(foot.body.position.x,foot.radius)-2:
        return True
    # 角色或脚要有朝上的支撑面才能再跳，侧擦和从下面顶到挡板不算落地。
    if f.obstacle_layout and player.space is not None:
        for part in (player, foot):
            if part is None:
                continue
            near = player.space.point_query(part.body.position, part.radius + 2, pymunk.ShapeFilter())
            if any(hit.shape.collision_type == Obstacles.BUMPER and hit.gradient.y < -.5 for hit in near):
                return True
    for support in (ball, other):
        sx, sy = support.body.position
        if (sy >= e.ground_at(sx,support.radius) - 2 and sy >= y + r
                and (sx-x)**2 + (sy-y)**2 <= (r + support.radius + 3)**2):
            return True
    for bar, top, radius, distance in ((e.bar1, e.gh1, e.barr1, x-10),
                                       (e.bar2, e.gh2, e.barr2, 1040-x)):
        # 球门上沿的斜面，以及凸出的圆形横梁。
        depth = e.bar1-10
        if 0 <= distance <= depth and y <= top and y+r >= top-10*f.pitch_zoom()*(1-distance/depth)-2:
            return True
        if y <= top+radius and (x-bar)**2 + (y-top-radius)**2 <= (r+radius+2)**2:
            return True
    return False

skrimg = portrait(load_portrait("./Resources/Character/Streaker/Aviero.png"), (80, 90))
skrsize = skrimg.get_rect()

def Streaker(space):
    from Functions import Obstacles
    body = pymunk.Body(massskr,10000000000000,body_type = pymunk.Body.DYNAMIC)
    body.center_of_gravity = (0,0)
    shape = pymunk.Circle(body,prskr*f.pitch_zoom())
    shape.elasticity = elasskr
    x = e.pitch_width/2-200+400*random.random()
    body.position = Obstacles.clear_spawn(space, x, e.ground_at(x)-300+200*random.random(), shape.radius)
    body.velocity = (-100+200*random.random())*f.pitch_zoom(),(-50+100*random.random())*f.pitch_zoom()
    space.add(body,shape)
    return shape

def repic(i,scale):
    scale *= f.pitch_zoom()
    if i == 1:
        p1scaled[:] = _match_heads(p1list, scale)
        global shirtnew1
        global shirtx1
        global shirty1
        shirtrect1 = shirtimage1.get_rect()
        shirtnew1 = match_kit(shirts[shirtnum1], shirtscalex1, shirtscaley1, scale)
        shirtnewrect1 = shirtnew1.get_rect()
        shirtx1 = shirtnewrect1[2]
        shirty1 = shirtnewrect1[3]
        global foot1image
        ftrect = foot1image0.get_rect()
        foot1image = pygame.transform.smoothscale(foot1image0,(ftrect[2]*scale,ftrect[3]*scale))
    
    elif i == 2:
        p2scaled[:] = _match_heads(p2list, scale)
        global shirtnew2
        global shirtx2
        global shirty2
        shirtrect2 = shirtimage2.get_rect()
        shirtnew2 = match_kit(shirts[shirtnum2], shirtscalex2, shirtscaley2, scale)
        shirtnewrect2 = shirtnew2.get_rect()
        shirtx2 = shirtnewrect2[2]
        shirty2 = shirtnewrect2[3]
        global foot2image
        ftrect = foot2image0.get_rect()
        foot2image = pygame.transform.smoothscale(foot2image0,(ftrect[2]*scale,ftrect[3]*scale)) 
      
    
