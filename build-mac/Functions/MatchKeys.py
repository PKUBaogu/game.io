"""两套键位共用一个输入快照。只在游戏窗口获焦并接受操作时读取按键。"""
import pygame as pg
from Functions import Config


# 键名、物理扫描码、Windows 虚拟键码。此处只读取双方正在使用的八个键。
_BINDINGS = (
    (pg.K_w, pg.KSCAN_W, 0x57), (pg.K_a, pg.KSCAN_A, 0x41),
    (pg.K_d, pg.KSCAN_D, 0x44), (pg.K_SPACE, pg.KSCAN_SPACE, 0x20),
    (pg.K_UP, pg.KSCAN_UP, 0x26), (pg.K_LEFT, pg.KSCAN_LEFT, 0x25),
    (pg.K_RIGHT, pg.KSCAN_RIGHT, 0x27), (pg.K_p, pg.KSCAN_P, 0x50),
)
_SCANS = {scan:key for key, scan, _ in _BINDINGS}
JUMPS = (pg.K_w, pg.K_UP)
JUMP_BUFFER_MS = 120


def solo_jump():
    return pg.K_w if Config.solo_wad else pg.K_UP


def pressed(native):
    if not pg.key.get_focused():
        return set()
    keys = pg.key.get_pressed()
    # 高位表示此刻仍按下；忽略低位，避免窗口切回后重放后台的按键。
    return {key for key, _, vk in _BINDINGS
            if keys[key] or (native is not None and native(vk) & 0x8000)}


def keydown(event):
    if event.type == pg.KEYDOWN and not getattr(event, "repeat", False):
        return _SCANS.get(getattr(event, "scancode", None), event.key)


class KeyTest:
    """仅在帮助页检查键盘报告。缺少两路信号的键只能在明确要按八键时判断。"""
    KEYS = frozenset(_SCANS.values())
    GRACE = 80

    def __init__(self):
        self.all_eight = False
        self.clear()

    def clear(self):
        self.held = set()
        self.flash = {}
        self.unstable = {}

    def event(self, event):
        if event.type == pg.WINDOWFOCUSLOST:
            self.clear()
        elif event.type in (pg.KEYUP, pg.KEYDOWN) and pg.key.get_focused():
            key = _SCANS.get(getattr(event,"scancode",None), event.key)
            if key == pg.K_KP_ENTER:
                key = pg.K_RETURN
            if key not in self.KEYS and key not in (pg.K_RETURN, pg.K_ESCAPE):
                return
            if event.type == pg.KEYUP:
                self.held.discard(key)
            elif not getattr(event,"repeat",False):
                self.held.add(key)
                self.flash[key] = pg.time.get_ticks()+100

    def lights(self, native):
        if not pg.key.get_focused():
            self.clear()
            return set(), set()
        now = pg.time.get_ticks()
        state = pg.key.get_pressed()
        sdl = {key for key in self.KEYS if state[key]}
        system = ({key for key, _, vk in _BINDINGS if native(vk) & 0x8000}
                  if native is not None else sdl)
        down = sdl | system
        # 事件、SDL 与 Windows 采样的时序可差一帧。短按只闪黄，持续不一致才标红。
        suspect = (sdl ^ system) | ((self.held & self.KEYS) - down)
        if self.all_eight and down:
            suspect |= self.KEYS - down
        self.unstable = {key:self.unstable.get(key,now) for key in suspect}
        bad = {key for key,since in self.unstable.items() if now-since>=self.GRACE}
        if state[pg.K_RETURN] or state[pg.K_KP_ENTER]:
            down.add(pg.K_RETURN)
        if state[pg.K_ESCAPE]:
            down.add(pg.K_ESCAPE)
        # 八键同按的计数只认当前帧，避免把连续短按误判为八键无冲。
        if not self.all_eight:
            down.update(key for key,until in self.flash.items() if now<until)
        return down - bad, bad


class Buttons:
    """移动和射门按物理步读取，短于一个物理步的按键也只生效一次。"""
    def __init__(self, solo_side=0):
        self.solo_side = solo_side
        self.clear()

    def clear(self):
        self.down = set()
        self.taps = set()
        self.jump_keys = (False, False)

    def event(self, event):
        if event.type == pg.WINDOWFOCUSLOST:
            self.clear()
            return
        key = keydown(event)
        if (key in (pg.K_a, pg.K_d, pg.K_LEFT, pg.K_RIGHT, pg.K_SPACE, pg.K_p)
                and key not in self.down and pg.key.get_focused()):
            self.taps.add(key)

    def sample(self, active, native):
        if not active or not pg.key.get_focused():
            self.clear()
            return
        current = pressed(native)
        self.jump_keys = tuple(key in current for key in JUMPS)
        current.difference_update(JUMPS)
        self.taps.update(current - self.down)
        self.down = current

    def movement(self, swapped, consume):
        keys = self.down
        if consume and self.taps:
            keys = keys | self.taps
            self.taps.clear()
        if self.solo_side:
            left, right = (pg.K_a, pg.K_d) if Config.solo_wad else (pg.K_LEFT, pg.K_RIGHT)
            shoot = pg.K_p if Config.solo_p else pg.K_SPACE
            solo = left in keys, right in keys, shoot in keys
            idle = False, False, False
            return (solo, idle) if self.solo_side == 1 else (idle, solo)
        left = pg.K_a in keys, pg.K_d in keys, pg.K_SPACE in keys
        right = pg.K_LEFT in keys, pg.K_RIGHT in keys, pg.K_p in keys
        return (right, left) if swapped else (left, right)
