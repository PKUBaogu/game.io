# -*- coding: utf-8 -*-
"""
Created on Sat Apr  8 17:17:04 2023

@author: 86189
"""
import math
import random
import pygame
from Functions import Ball, Moonwalk, Slope, GroundIcons, Obstacles
from Functions import Environment as e
from Functions import Config as f
from Functions import Character as ch

def pic(i):
    if i in GroundIcons.TAGS:
        return GroundIcons.icon(i)
    if i == "Moonwalk":
        return Moonwalk.icon()
    if i in ("Slopepos","Slopeneg"):
        return Slope.icon(i.endswith("pos"))
    return pygame.image.load("./Resources/Items/{}.png".format(i))

itemcritic = 40
freq = 6.0  # 以原 1× 的两倍为新的基础频率，各档按显示倍率计算。
itemlife = 10
itemusage = 10


def spawn_threshold():
    # 先按全场频率判定是否生成，再在启用列表里等概率抽取。
    return max(0, 1 - freq * f.item_rate / f.fps)


def itemstrigger(threshold):
    if not _enabled or random.random() < threshold:
        return ""
    return random.randint(200,850), random.randint(_item_top(),550), random.choice(_enabled)


def _item_top():
    return max(200, Obstacles.ceiling_drop(f.obstacle_layout) + 62)


def _clear_of_boards(x, y, boards):
    # 取挡板中轴线段上最近的点，两端的圆角也需要留出道具半径。
    for x1, y1, x2, y2, radius in boards:
        dx, dy = x2-x1, y2-y1
        t = max(0, min(1, ((x-x1)*dx + (y-y1)*dy) / (dx*dx + dy*dy)))
        if (x-x1-t*dx)**2 + (y-y1-t*dy)**2 < (radius+52)**2:
            return False
    return True


def spaced_item(candidate, on_pitch, obstacles=(), boards=()):
    """道具较密时重选重叠的位置，保留触发次数和道具种类。"""
    if not on_pitch and not obstacles and not boards:
        return candidate
    x,y,name = candidate
    best, clearance = None, -1
    for _ in range(12):
        if (_clear_of_boards(x, y, boards)
                and all((x-ox)**2+(y-oy)**2 >= (radius+52)**2 for ox,oy,radius in obstacles)):
            nearest = min(((x-ix)**2+(y-iy)**2 for ix,iy,_ in on_pitch), default=102**2)
            if nearest > clearance:
                best, clearance = (x,y,name), nearest
            if clearance >= 102**2:
                break
        x,y = random.randint(200,850), random.randint(_item_top(),550)
    # 高密度布局下连续抽中障碍时退至中线开球通道。
    return best or (e.pitch_width//2, 510, name)


# 每一项分别指定计时器、提示文字、正面道具是否作用于对手。
PLAYER_EFFECTS = {
    "Biggoal": ("Biggoal", "Big Goal", True),
    "Jump": ("Jumpaug", "High Jump", False),
    "Speed": ("Speedaug", "Speed Up", False),
    "Bigplayer": ("Big", "Big Player", False),
    "Smallplayer": ("Small", "Small Player", True),
    "Powershoot": ("Power", "Power Shot", False),
    "Freeze": ("Freeze", "Freeze", True),
    "Disable": ("Disable", "Injury", True),
    "Wind": ("Wind", "Wind", False),
    "Slope": ("Slope", "Slope", False),
}
SHARED_EFFECTS = {
    "Bouncyball": ("Bouncyball", "Bouncy Ball"),
    "Dullball": ("Dullball", "Dull Ball"),
    "Bigball": ("Bigball", "Big Ball"),
    "Sandstorm": ("Sand", "Sandstorm"),
    "Slippery": ("Slippery", "Slippery"),
    "Rain": ("Rain", "Rain"),
    "Moonwalk": ("Moonwalk", "Moonwalk"),
    "Pit": ("Pit", "Deep Pit"),
    "Mud": ("Mud", "Bad Ground"),
    "Pond": ("Pond", "Pond"),
    "Streaker": ("Streaker", "Streaker"),
}

# 练习场与说明页共用顺序。成对道具在练习场可分别选中红、绿图标。
ITEM_GROUPS = ("Biggoal", "Jump", "Speed", "Powershoot", "Bigplayer", "Smallplayer",
               "Freeze", "Disable", "Wind", "Slope", "Bigball", "Bouncyball", "Dullball",
               "Rain", "Slippery", "Sandstorm", "Moonwalk", *GroundIcons.TAGS, "Streaker")
itemlist = tuple(group+suffix for group in ITEM_GROUPS
                 for suffix in (("pos","neg") if group in PLAYER_EFFECTS else ("",)))
itempic = [pic(name) for name in itemlist]
ITEM_FILE = f.ITEM_FILE


def _load_enabled():
    """旧版名单保持原样，未列入禁用名单的道具默认启用。"""
    disabled = f.read_items(ITEM_FILE).get("disabled")
    if not isinstance(disabled,list):
        return itemlist
    return tuple(name for name in itemlist if name not in disabled)


_enabled = _load_enabled()


def enabled_items():
    """按图鉴顺序供比赛和练习使用，允许全部禁用。"""
    return _enabled


def _set_disabled(disabled):
    global _enabled
    _enabled = tuple(name for name in itemlist if name not in disabled)
    return f.update_items(ITEM_FILE, disabled=sorted(disabled))


def set_all_items(enabled):
    """一次写入两页的全部开关，保留道具频率和数量上限。"""
    return _set_disabled(() if enabled else itemlist)


def toggle_items(names):
    """成组点击时，只要还有一色启用就关闭整组；再次点击启用整组。"""
    disabled = set(itemlist).difference(_enabled)
    if disabled.issuperset(names):
        disabled.difference_update(names)
    else:
        disabled.update(names)
    return _set_disabled(disabled)


def shot_multiplier(name):
    """红绿只改变受益方，比赛与图鉴演示共用同一倍率。"""
    return 2.5


def effect(name, owner):
    if name in SHARED_EFFECTS:
        tag, label = SHARED_EFFECTS[name]
        return tag, label, 0
    tag, label, opponent = PLAYER_EFFECTS[name[:-3]]
    if name.endswith("neg"):
        opponent = not opponent
    return tag, label, 3-owner if opponent else owner


def _ball_size(scale):
    Ball.ballscale = scale
    Ball.ballcritic = 4000 * (scale*f.pitch_zoom())**2
    e.goalline1 = e.bar1 - Ball.radius()
    e.goalline2 = e.bar2 + Ball.radius()

def Bigger():
    _ball_size(1.5)

def Normal():
    _ball_size(1)
    
def ChangetoBigger(space,ball):
    Bigger()
    shape = Ball.recreate(space,ball)
    return shape

def ChangetoNormal(space,ball):
    Normal()
    shape = Ball.recreate(space,ball)
    return shape
        
def resetball():
    Normal()
    Ball.ballm = 1
    Ball.ballelas = 1.5
    Ball.ballfric = 0.1
    return Ball.sprite(Ball.bimg)


def change_goal(side, scale, space, old):
    for shape in old:
        space.remove(shape, shape.body)
    e.set_goal(side, scale)
    if side == 1:
        bar, height, radius, roof = e.bar1, e.barheight1, e.barr1, e.environgoal1
    else:
        bar, height, radius, roof = e.bar2, e.barheight2, e.barr2, e.environgoal2
    back = e.triangle(e.environtri2[side-1], e.gel, e.efr, space)
    post = e.circ(bar, height, radius, e.bel, e.bfr, space)
    top = e.triangle(roof, e.gel, e.efr, space)
    back.collision_type = e.SURFACE
    # 圆柱代表门顶三角形伸向场内的尖端。三角形的平面按普通障碍处理。
    post.collision_type = e.GOAL_FRAME
    top.collision_type = e.SURFACE
    top.goal_tip = roof[-1]
    return back, post, top


def lift_clear(space, group):
    """斜坡生成或体型改变时，将身体和脚一起移出地面，保持关节不变。"""
    if e.slope:
        dy = min(e.ground_at(part.body.position.x,part.radius)-part.body.position.y
                 for part in group)
        if dy < 0:
            for part in group:
                part.body.position += (0,dy)
                space.reindex_shapes_for_body(part.body)


def change_slope(side, space, floor, old, goals, groups):
    """平地碰撞体常驻，斜坡是叠在其上的凸多边形。方向切换时仅保留最后一个。"""
    previous = e.slope
    if side == (previous.side if previous else 0):
        return old
    if old is not None:
        space.remove(old, old.body)
    e.slope = Slope.Ramp(side, e.pitch_width, e.ground, 300) if side else None
    shape = None
    if e.slope:
        shape = e.triangle(e.slope.points, floor.elasticity, floor.friction, space)
        shape.collision_type = e.SURFACE
    old_tops = (e.gh1, e.gh2)
    # 保留模式设置和球门升高道具已经叠加的倍率。
    for i, scale in enumerate((e.goal1scale, e.goal2scale), 1):
        goals[i] = change_goal(i,scale,space,goals[i])
    for group in groups:
        if not group:
            continue
        # 球门内的物体随球门一起升降，门顶上的物体只在横梁升起时被托起。
        # 场内的空中物体则保持原轨迹，防止移动球门凭空产生进球。
        lead = group[0]
        x, y = lead.body.position
        i = 0 if x < e.pitch_width/2 else 1
        top = (e.gh1,e.gh2)[i]
        dy = top - old_tops[i]
        if dy and min(x,e.pitch_width-x) <= e.bar1+lead.radius+14:
            dx = 0
            if y < old_tops[i]:
                dy = min(0, top-10*f.pitch_zoom()-max(p.body.position.y+p.radius for p in group))
                if dy < 0 and not Obstacles.is_open(f.obstacle_layout):
                    # 最大门框升起时，门顶物体需同时让开球场上角的 45° 斜边。
                    corner = e.environtri1[i][1]
                    edge = min(corner[0],e.pitch_width-corner[0])+corner[1]
                    clearance = max(edge+math.sqrt(2)*p.radius-p.body.position.y-dy
                                    -min(p.body.position.x,e.pitch_width-p.body.position.x)
                                    for p in group)
                    dx = max(0,clearance)*(1 if i == 0 else -1)
            if dy:
                for part in group:
                    part.body.position += (dx,dy)
                    space.reindex_shapes_for_body(part.body)
        lift_clear(space,group)
        Obstacles.clear_ceiling(space,group,Obstacles.ceiling_drop(f.obstacle_layout))
    return shape


def resetphysics(swapped=False):
    e.slope = None
    for side, scale in enumerate(f.pitch_goals(), 1):
        e.set_goal(side, scale)
    Normal()

    ch.jump1 = 125
    ch.jump2 = 125
    ch.vmax1 = 125
    ch.vmax2 = 125
    ch.acc1 = 0.45
    ch.acc2 = 0.45
    ch.shoot1 = 0.022
    ch.shoot2 = 0.022
    # 受伤会替换脚部原图。先恢复原图，再按正常体型重建头像、球衣及脚部贴图。
    ch.reset_shoes(swapped)
    ch.repic(1, 1)
    ch.repic(2, 1)
