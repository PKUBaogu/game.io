# -*- coding: utf-8 -*-
"""
Created on Wed Mar 29 20:20:47 2023

@author: YuQirui
"""
import sys
import json
from dataclasses import dataclass
from Functions.GamePaths import SETTINGS


@dataclass(frozen=True)
class SettingsDefaults:
    waittime: int = 3
    gamespan: int = 60
    halftime: bool = False
    practice_reset: bool = False
    single_player_keys: bool = True
    solo_wad: bool = False
    solo_p: bool = False
    shirt_names: bool = False
    swap_keys: bool = True
    swap_ends: bool = True
    away_goals: bool = False
    away_goals_extra: bool = False
    music_enabled: bool = True
    sfx_enabled: bool = True
    dt: float = 0.022
    item_rate: float = 1.0
    item_limit: int = 5
    keep_items_after_goal: bool = False
    fps: int = 3000
    fullscreen: bool = sys.platform != "darwin"
    resizable: bool = True
    stoppage: bool = True
    mpause: bool = True
    all_caps: bool = False
    stoptime: float = 1.0
    goal_popup: bool = True
    end_popup: bool = True
    goal_replay: bool = False
    font_name: str = "Maple Mono NF CN"


DEFAULTS = SettingsDefaults()
test = False
stoppage = DEFAULTS.stoppage
mpause = DEFAULTS.mpause

#游戏模式
mode0 = 'Time'
mode = mode0
# 按主菜单 P1、P2 的顺序保存。0 使用键盘，1–5 是本次运行选定的电脑策略。
controllers = [0, 0]
fixture = None  # 仅在赛事的一场对阵（含两回合、加时和点球）期间有效


def side_label(player):
    # 统计以开赛时的左右顺序记录，赛事中的玩家编号独立于抽签站位。
    if fixture:
        player = fixture.humans[player-1]
        if not player:
            return "CPU"
    return f"P{player}"


goal_sizes = (0.8, 1.0, 1.25)
goal_scales = [1.0, 1.0]  # 左、右球门基础倍率，道具只改变场上临时倍率
# 与球门大小一样，这些选项在本次运行中保留。0 表示中立或无障碍。
home_side = 0  # 1 左侧主场，2 右侧主场。次回合主客身份与换边、换键分别处理。
home_advantage = False
stadium_lights = True  # 满座球场专用，同一对阵的换边、加时和点球沿用开关。
obstacle_layout = 0
pitch_sizes = (0.8, 1.0, 1.25)
pitch_scale = 1.0
# 每位主队的背景和障碍独立保存。未选过时沿用普通比赛的选择。
home_backgrounds = [None, None]
home_layouts = [None, None]


def first_host():
    # 客场进球需要明确的主客身份。中立设置下默认由 P1 先主场。
    return home_side or int(away_goals or away_goals_extra)


def home_field(player, background):
    """按原始玩家编号选择主场，次回合换边不改变归属。"""
    i = player - 1
    layout = home_layouts[i]
    return home_backgrounds[i] or background, obstacle_layout if layout is None else layout


def pitch_zoom():
    """场地实际长宽为 1050s × 650s，碰撞与绘图均使用全场归一到 1050 × 650 的坐标。

    障碍随场地缩放。球门、球员和球的长度以及运动物体的线速度、加速度乘此系数，
    转动惯量乘系数平方，计时和角速度不变。
    """
    return 1.0 / pitch_scale


def pitch_goals():
    """球门设置按相对球员的倍率保存，和人共用全场视角。"""
    return tuple(scale * pitch_zoom() for scale in goal_scales)

#游戏基础部分
fps = DEFAULTS.fps
exact = 20
waittime = DEFAULTS.waittime
dt = DEFAULTS.dt

MATCH_LENGTHS = (3, 6, 15, 30, 60, 90, 120, 180, 300, 600)
SCORE_TARGETS = (2, 3, 5, 7, 9, 11, 15, 21, 25, 30, 40, 50, 99)
gamespan = DEFAULTS.gamespan
aimscore = 5

#显示设定
trajtime = 300 #显示轨迹长度

font = "./Resources/ALGER.TTF"

# 旧版每次重复事件的速度增量，换算为每秒的输入量。
input_rate = 1000.0
max_kick_step = 10.0

#设置加时点球参数
et = False
draw = False
tiescore = 0


def extra_duration():
    """加时赛取单场时长的三分之一，最短一秒。"""
    return max(1, gamespan // 3)


# 进球展示与开场倒计时、比赛计时相互独立。
ANIMATION_FILE = SETTINGS / "animation.json"
MAX_GOAL_WAIT = 30
_PREFERENCES = ("goal_popup", "end_popup", "halftime", "swap_keys", "practice_reset",
                "goal_replay", "swap_ends", "music_enabled", "sfx_enabled",
                "away_goals", "away_goals_extra", "single_player_keys",
                "solo_wad", "solo_p", "shirt_names")


def _saved_preferences():
    try:
        data = json.loads(ANIMATION_FILE.read_text("utf8"))
    except (ValueError, OSError):
        return {}
    return data if isinstance(data, dict) else {}


def load_animation():
    data = _saved_preferences()
    wait = data.get("goal_wait")
    if type(wait) not in (int, float) or not 0 <= wait <= MAX_GOAL_WAIT:
        wait = DEFAULTS.stoptime

    def flag(name):
        # 旧版将默认开启的回放一同写入存档。升级时默认关闭，应用后尊重用户的选择。
        if name=="goal_replay" and "swap_ends" not in data:
            return DEFAULTS.goal_replay
        value = data.get(name)
        return value if isinstance(value, bool) else getattr(DEFAULTS, name)

    return (round(wait, 2), *(flag(name) for name in _PREFERENCES))


def save_animation():
    data = _saved_preferences()
    updated = dict(data, goal_wait=stoptime, **{name:globals()[name] for name in _PREFERENCES})
    if data == updated and all(type(data.get(name)) is bool for name in _PREFERENCES):
        return True
    try:
        ANIMATION_FILE.parent.mkdir(exist_ok=True)
        pending = ANIMATION_FILE.with_suffix(".json.tmp")
        pending.write_text(json.dumps(updated), "utf8")
        pending.replace(ANIMATION_FILE)
        return True
    except OSError:
        return False


(stoptime, goal_popup, end_popup, halftime, swap_keys, practice_reset, goal_replay,
 swap_ends, music_enabled, sfx_enabled, away_goals, away_goals_extra, single_player_keys,
 solo_wad, solo_p, shirt_names) = load_animation()

# 道具开关、频率和数量共用旧存档。每次只更新正在编辑的选项。
ITEM_RATES = (0.5, 0.75, 1.0, 1.5, 2.0, 2.5)
ITEM_FILE = SETTINGS / "items.json"


def read_items(path):
    try:
        data = json.loads(path.read_text("utf-8-sig"))
    except (ValueError, OSError):
        return {}
    return data if isinstance(data, dict) else {}


def update_items(path, **values):
    data = read_items(path)
    data.update(values)
    try:
        path.parent.mkdir(exist_ok=True)
        pending = path.with_suffix(".json.tmp")
        pending.write_text(json.dumps(data), "utf8")
        pending.replace(path)
        return True
    except OSError:
        return False


def _item_preferences():
    data = read_items(ITEM_FILE)
    rate, limit = data.get("rate"), data.get("limit")
    keep = data.get("keep_items_after_goal")
    if type(rate) not in (int, float) or rate not in ITEM_RATES:
        rate = DEFAULTS.item_rate
    if type(limit) is not int or not 1 <= limit <= 10:
        limit = DEFAULTS.item_limit
    if type(keep) is not bool:
        keep = DEFAULTS.keep_items_after_goal
    return float(rate), limit, keep


def load_items_config():
    return _item_preferences()[:2]


def save_items_config():
    if _item_preferences() == (item_rate, item_limit, keep_items_after_goal):
        return True
    return update_items(ITEM_FILE, rate=item_rate, limit=item_limit,
                        keep_items_after_goal=keep_items_after_goal)


item_rate, item_limit, keep_items_after_goal = _item_preferences()
