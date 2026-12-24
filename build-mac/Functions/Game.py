# -*- coding: utf-8 -*-
"""
Created on Sun Mar 19 00:11:12 2023
"""

import sys
import pygame
from Functions import Language
from Functions.Language import tr
from Functions import Display as display, MatchKeys, Tactics
from pygame.locals import *
import pymunk
import pymunk.pygame_util
import time
import math
import importlib
import random
from functools import lru_cache
from types import SimpleNamespace
from Functions import Color
from Functions import Config as f
from Functions import Button as u
from Functions import Environment as e
from Functions import Timing as t
from Functions import Ball, Moonwalk, GroundRules, Obstacles, GoalSound, MatchAudio
from Functions import Character as ch
from Functions import Statistics, MatchData, LegStats, GoalReplay
from Functions import Items as it
from Functions import FieldArt as art, ModeOptions


# 在 SDL 状态缺失时，八个比赛键都可以用 Windows 的当前按住状态补全。
if sys.platform == "win32":
    import ctypes
    _key_down = ctypes.windll.user32.GetAsyncKeyState
    _key_down.argtypes = [ctypes.c_int]
    _key_down.restype = ctypes.c_short
else:
    _key_down = None


class JumpInput:
    """同时接收短按事件与按住状态。每人单独等待落地，起跳后消费该次请求。"""
    def __init__(self, swapped=False, solo_side=0):
        self.swapped = swapped
        self.solo_side = solo_side
        self.until = [-1, -1]
        self.locked = [False, False]
        self.previous = (False, False)
        self.bot_counts = [0, 0]

    def event(self, event):
        if event.type == pygame.WINDOWFOCUSLOST:
            self.until = [-1, -1]
            self.previous = (False, False)
            return
        key = MatchKeys.keydown(event)
        if key in MatchKeys.JUMPS and pygame.key.get_focused():
            if self.solo_side:
                if key != MatchKeys.solo_jump():
                    return
                side = self.solo_side-1
            else:
                side = MatchKeys.JUMPS.index(key)
                if self.swapped:
                    side = 1-side
            self.until[side] = pygame.time.get_ticks() + MatchKeys.JUMP_BUFFER_MS

    def attempt(self, side, requested, ball, player1, player2, foot, factor, penalty):
        """键盘和电脑共用落地判定、连跳锁和实际起跳速度。side 从 1 开始。"""
        i = side - 1
        body = (player1 if side == 1 else player2).body
        if body.velocity.y >= 0:
            self.locked[i] = False
        if self.locked[i] or not requested or not ch.jumpcondition(side, ball, player1, player2, foot):
            return 0
        body.velocity = body.velocity.x, -ch.effective_stats(side, factor, penalty).jump
        self.until[i] = -1
        self.locked[i] = True
        return 1

    def update(self, running, ball, player1, player2, feet=(None,None), blocked=(),
               factors=(1.0, 1.0), penalty=False, held=None, bots=()):
        if not running or not pygame.key.get_focused():
            self.until = [-1, -1]
            self.previous = (False, False)
            return 0, 0
        if held is None:
            down = MatchKeys.pressed(_key_down)
            held = tuple(key in down for key in MatchKeys.JUMPS)
        if self.solo_side:
            requested = held[MatchKeys.JUMPS.index(MatchKeys.solo_jump())]
            held = (requested, False) if self.solo_side == 1 else (False, requested)
        elif self.swapped:
            held = held[::-1]
        now = pygame.time.get_ticks()
        jumped = [0, 0]
        for side in (0, 1):
            if side+1 in blocked:
                self.until[side] = -1
                self.locked[side] = False
                continue
            if side+1 in bots:
                self.until[side] = -1
                continue
            # 即使 SDL 丢了 KEYDOWN，系统采到的短按也能在落地时生效。
            if held[side] and not self.previous[side]:
                self.until[side] = now + MatchKeys.JUMP_BUFFER_MS
            requested = held[side] or now <= self.until[side]
            jumped[side] = self.attempt(side+1, requested, ball, player1, player2, feet[side],
                                        factors[side], penalty)
        self.previous = held
        return jumped


class HoldInput(MatchKeys.Buttons):
    """用真实经过时间安排固定物理步，避免高帧率放大摩擦或按键重复。"""
    hz = 120

    def __init__(self, swapped=False, solo_side=0):
        super().__init__(solo_side)
        self.swapped = swapped
        self.shot_keys = (False, False)
        self.last = time.perf_counter()
        self.pending = 0.0

    def ticks(self, running):
        now = time.perf_counter()
        elapsed = min(0.1, max(0.0, now - self.last))
        self.last = now
        if not running:
            self.pending = 0.0
            self.clear()
            return 0
        self.pending += elapsed * self.hz
        count = int(self.pending + 1e-9)
        self.pending -= count
        return count


def _penalty_role(penalty, side):
    if penalty is None:
        return 0
    role = 1 if penalty.left == (side == 1) else 2
    return role + (2 if penalty.started else 0)


def _advance(controls, space, dt, state, player1, player2, foot1, foot2, visuals,
             can_move1=True, can_move2=True, can_shoot1=True, can_shoot2=True, weather=1,
             penalty=None, ground_check=None, trace=None, pitch_now=None, factors=(1.0, 1.0),
             possession=None, bots=None, ball=None, jumps=None, blocked=()):
    pygame.event.pump()
    active = state == 2 and pygame.key.get_focused()
    controls.sample(active, _key_down)
    ticks = controls.ticks(state >= 1)
    amount = f.input_rate / controls.hz
    kick = min(amount, f.max_kick_step)
    first = ch.effective_stats(1, factors[0], bool(penalty))
    second = ch.effective_stats(2, factors[1], bool(penalty))
    if bots:
        jumps.bot_counts = [0, 0]
        players, feet, stats = (player1, player2), (foot1, foot2), (first, second)
    for tick in range(max(1, ticks)):
        # 空帧更新显示状态，但把快速点按留给下一个实际物理步。
        keys = controls.movement(controls.swapped, ticks > 0)
        if bots:
            # 先映射真人键位，再覆盖电脑所在的一侧。双方观察同一个物理步开始时的场面。
            keys = list(keys)
            requests = {}
            for side, bot in bots.items():
                i = side-1
                if state != 2 or side in blocked:
                    keys[i] = (False, False, False)
                elif not ticks:
                    keys[i] = (False, False, controls.shot_keys[i])
                else:
                    command = bot.decide(side, ball, players[i], players[1-i], feet[i],
                                         stats[i], space.gravity.y, _penalty_role(penalty, side))
                    keys[i], requests[side] = command[:3], command[3]
        (left_a, right_d, key1), (left2, right2, key2) = keys
        controls.shot_keys = (key1, key2)
        shoot1, shoot2 = key1 and can_shoot1, key2 and can_shoot2
        if not ticks:
            break
        if can_move1 and (active or (bots and 1 in bots and state == 2)):
            _move(player1, foot1, left_a, right_d, first.acc * weather, first.vmax, amount)
        if can_move2 and (active or (bots and 2 in bots and state == 2)):
            _move(player2, foot2, left2, right2, second.acc * weather, second.vmax, amount)
        if shoot1:
            foot1.body.angle += first.shoot * kick
        if shoot2:
            foot2.body.angle -= second.shoot * kick
        for _ in range(f.exact):
            visuals.release_contacts()
            space.step(dt / f.exact)
            if possession is not None:
                possession()
            if penalty is not None and state == 2:
                penalty.step()
                if penalty.flight is not None:
                    penalty.flight.follow(penalty.ball.body.position, pitch_now)
                if penalty.result:
                    # 在进球或犯规的子步立即结算，避免高速球同帧出网。
                    return shoot1, shoot2
            elif trace is not None:
                trace(shoot1, shoot2)
            if ground_check is not None and ground_check():
                return shoot1, shoot2
        if bots:
            for side, requested in requests.items():
                i = side-1
                jumps.bot_counts[i] += jumps.attempt(side, requested, ball, player1, player2,
                                                      feet[i], factors[i], bool(penalty))
    return shoot1, shoot2


def _move(player, foot, left, right, acceleration, limit, amount):
    direction = int(bool(right)) - int(bool(left))
    if direction and amount:
        body = player.body
        vx, vy = body.velocity
        next_vx = max(-limit, min(limit, vx + direction * acceleration * amount))
        if e.slope and direction == e.slope.direction:
            # 上坡时沿接触面发力，避免水平输入把球员压在坡面上。
            for part in (player,foot):
                x,y = part.body.position
                if y >= e.ground_at(x,part.radius)-1:
                    vy += e.ground_at(x+next_vx-vx,part.radius)-e.ground_at(x,part.radius)
                    break
        body.velocity = next_vx, vy


_icons = dict(zip(it.itemlist, it.itempic))
_small_icons = {name: pygame.transform.smoothscale(img, (36, 36)) for name, img in _icons.items()}
_practice_icons = {name: pygame.transform.smoothscale(img, (48, 48)) for name, img in _icons.items()}


def _draw_effects(pitch, active, training=False):
    # 图标跟随拾取人。正负效果保留各自原图，最多每行八个。
    for owner, center in ((1, 198 if training else 241), (2, 852 if training else 809)):
        icons = [_small_icons[name] for player, name in active.values() if player == owner]
        for row in range(0, len(icons), 8):
            line = icons[row:row+8]
            x = center - (len(line)-1)*21
            y = (405 if training and f.obstacle_layout else 332 if training else 141) + row//8*42
            for icon in line:
                pygame.draw.circle(pitch, (11, 30, 54), (x, y), 20)
                pitch.blit(icon, (x-18, y-18))
                x += 42


@lru_cache(maxsize=16)
def _image(path):
    return pygame.image.load(path)


@lru_cache(maxsize=256)
def _dot(radius, alpha, size):
    image = pygame.Surface((2*radius, 2*radius), pygame.SRCALPHA)
    pygame.draw.circle(image, Color.LightGrey(alpha), (radius, radius), size)
    return image


@lru_cache(maxsize=2)
def _trail_images(radius, count):
    # 只缓存当前长度和前一个长度。拖尾满长后整组复用。
    return tuple(_dot(radius, int(i/count*60), int(radius*(i/count)/1.5))
                 for i in range(count))


def _draw_trail(pitch, points):
    radius = round(Ball.radius())
    images = _trail_images(radius, len(points))
    if points:
        pitch.blits([(img, (x-radius, y-radius))
                     for img, (x, y) in zip(images, points)], doreturn=False)


class _Penalty:
    """每个物理子步检查主罚人和门将的身体、脚部，一轮只结算一次。"""
    shootout = True
    training = False

    def __init__(self, ordernow, ball, left_parts, right_parts):
        self.left = bool(ordernow)
        self.ball = ball
        self.kicker, self.keeper = (left_parts, right_parts) if self.left else (right_parts, left_parts)
        self.started = self.released = False
        self.clear_steps = 0
        self.keeper_touched = self.returned = False
        self.flight = None
        self.previous_x = ball.body.position.x
        self.start_time = None
        self.result = None

    def _touching(self, x, y, parts, margin=0):
        return any(_distance_sq(x, y, part.body.position) <=
                   (self.ball.radius + part.radius + margin*f.pitch_zoom())**2 for part in parts)

    def step(self):
        if self.result:
            return
        x, y = self.ball.body.position
        # 点球大战一旦球心反向越过中线就结束本轮。池塘点球仍可继续争抢。
        if self.shootout and self.started:
            mid = e.pitch_width/2
            if (x < mid <= self.previous_x if self.left else self.previous_x <= mid < x):
                self.returned = True
                self.result = "SAVED"
                return
        self.previous_x = x
        # 同一脚的轻微离球不算二次触球。已分离以后仍须发生真实接触才判犯规。
        margin = 6 if self.started and not self.released else 0
        touching = self._touching(x, y, self.kicker, margin)
        # 门将碰球后仍可能反弹入网。只有主罚人再次触球时才据此判为扑救。
        if self.started and not self.keeper_touched:
            self.keeper_touched = self._touching(x, y, self.keeper)
        if touching:
            if self.released:
                self.result = "SAVED" if self.keeper_touched else "Double touch"
                return
            if not self.started:
                self.origin = (x,y)
                self.flight = MatchData.Flight(self.origin)
            self.started = True
            self.clear_steps = 0
        elif self.started and not self.released:
            # 短暂擦离需保持一个物理帧（1/120 秒），已经飞远的球立即判为离脚。
            self.clear_steps += 1
            self.released = self.clear_steps >= f.exact or not self._touching(x, y, self.kicker, 12)

        if self.training:
            return
        net = e.net_at(x, y, self.ball.radius)
        if net:
            self.crossing = (x,y)
            target = 2 if self.left else 1
            self.result = "GOAL" if self.started and net == target else "SAVED"

    def check_timeout(self):
        if self.started and not self.result:
            now = t.pausetime(0)
            if self.start_time is None:
                self.start_time = now
            elif self.start_time - now >= 1.5:
                self.result = "SAVED"


class _PondKick(_Penalty):
    """场内点球共用点球大战的接触判定，扑出后把球交还正常比赛。"""
    shootout = False

    def __init__(self, side, ball, groups, training=False):
        super().__init__(side == 1, ball, groups[1], groups[2])
        self.side = side
        self.training = training
        self.recorded = False
        self.spot = ball.body.position
        self.line = self.keeper[0].body.position.x

    def bind(self, ball, groups):
        # 体型和足球道具可能在开球之后重建碰撞体。
        self.ball = ball
        self.kicker, self.keeper = groups[self.side], groups[3-self.side]

    def step(self):
        if self.keeper_touched or self.result or (self.training and self.started):
            return
        super().step()
        if not self.started:
            # 风、斜坡等效果不能提前移动罚球。门将保留竖直方向的运动。
            GroundRules.reset_body(self.ball.body, self.spot)
            shift = self.line-self.keeper[0].body.position.x
            for part in self.keeper:
                body = part.body
                body.position += (shift, 0)
                body.velocity = (0, body.velocity.y)


class _Scoreboard:
    """在比分或外观变化时重建左右两块记分牌。"""
    def __init__(self, swapped=False):
        self.swapped = swapped
        self.key = None
        self.layers = []

    def blit(self, image, position):
        # Timing.score 通过此方法缓存排版好的卡片。
        self.layers.append((image, position))

    def draw(self, pitch, left, right, scoring=0, elapsed=0):
        nick1, nick2 = ch.p1.nick, ch.p2.nick
        key = (left, right, nick1, nick2, f.mode, f.font, f.home_side,
               e.bgnum, e.pitch_width, ch.p1.colors, ch.p2.colors)
        if key != self.key:
            self.layers.clear()
            self.result = t.score(left, right, nick1, nick2, self, self.swapped)
            self.key = key
        pitch.blits(self.layers, doreturn=False)
        if scoring and elapsed < 0.62:
            player = ch.p1 if scoring==1 else ch.p2
            card = t.score_card(scoring, left if scoring==1 else right, player.nick,
                                player.col, elapsed, self.swapped, player.secondary)
            pitch.blit(card, self.layers[scoring-1][1])
        return self.result


def _distance_sq(x, y, point):
    return (x-point[0])**2 + (y-point[1])**2


_PRACTICE_BALL = (357, 406)


def Help():
    # 练习与比赛共用所有道具效果。单独重置计时和临时状态，离开时恢复所选模式。
    original = f.mode, f.et, f.waittime
    f.mode, f.et, f.waittime = "Score", False, 0
    importlib.reload(t)
    try:
        return Game(training=True)
    finally:
        f.mode, f.et, f.waittime = original
        it.resetball()
        it.resetphysics()
        importlib.reload(t)


_KEY_WARNING = (255,89,104)


def _practice_keycap(surface,x,y,width,text,fill):
    art.panel(surface,(x-width//2,y-16,width,32),None,7,fill)
    if text in ("left","right","up"):
        dx,dy = {"left":(-1,0),"right":(1,0),"up":(0,-1)}[text]
        pygame.draw.line(surface,art.NAVY,(x-dx*8,y-dy*8),(x+dx*8,y+dy*8),3)
        pygame.draw.lines(surface,art.NAVY,False,[(x+dy*6,y-dx*6),(x+dx*8,y+dy*8),
                                                   (x-dy*6,y+dx*6)],3)
    else:
        art.label(surface,text,(x,y),20,art.NAVY,width-8)


def _practice_keys(pitch, mouse, keycaps, test):
    good,bad = test.lights(_key_down)
    for key in good | bad:
        if key in keycaps:
            _practice_keycap(pitch,*keycaps[key],_KEY_WARNING if key in bad else art.YELLOW)
    button = art.button(pitch,(379,30),(143,36),tr("End test" if test.all_eight else "8-key test"),
                        19,mouse,art.MINT if test.all_eight else art.ICE)
    if bad:
        art.panel(pitch,(600,12,144,36),_KEY_WARNING,12)
        art.label(pitch,f"{tr('Check')}  {len(bad)}",(672,30),18,_KEY_WARNING,130)
    return button


def _practice_board(compact=False, keycaps=None):
    surface = pygame.Surface((1050, 750 if compact else 310), pygame.SRCALPHA)
    art.label(surface, tr("HELP"), (525,31), 48, art.YELLOW,137)

    def keycap(x,y,width,text):
        _practice_keycap(surface,x,y,width,text,(226,238,249))
        if keycaps is not None:
            key = {"Esc":K_ESCAPE,"Enter":K_RETURN,"A":K_a,"D":K_d,"W":K_w,"Space":K_SPACE,
                   "up":K_UP,"left":K_LEFT,"right":K_RIGHT,"P":K_p}[text]
            keycaps[key] = (x,y,width,text)

    if compact:
        # 将操作说明收在障碍上方，练习时不会撞到看不见的挡板。
        for side, cx in ((1,188),(2,862)):
            art.panel(surface, (cx-162,98,324,64), radius=12)
            art.label(surface, f"P{side}", (cx-134,130), 22, art.MINT)
            for x,action in ((cx-59,"Move"), (cx+29,"Jump"), (cx+112,"Shoot")):
                art.label(surface,tr(action),(x,112),18,limit=75)
            keycap(cx-81,141,38,"A" if side==1 else "left")
            keycap(cx-37,141,38,"D" if side==1 else "right")
            keycap(cx+29,141,69,"W" if side==1 else "up")
            keycap(cx+112,141,78,"Space" if side==1 else "P")
        art.panel(surface,(28,710,994,38),None,10)
        art.label(surface, "Esc  "+tr("Menu"), (144,728), 20, art.ICE, 204)
        art.label(surface, tr("In a match"), (899,720), 16, art.MINT, 211)
        art.label(surface, f"Esc {tr('Pause')}  Enter {tr('Resume')}", (899,738), 17, art.ICE, 220)
        return surface

    for side, cx in ((1,198),(2,852)):
        art.panel(surface,(cx-149,105,298,194))
        art.label(surface,tr("Player 1" if side==1 else "Player 2"),(cx,132),27,art.MINT)
        for y,action in ((177,"Move"),(220,"Jump"),(263,"Shoot")):
            art.label(surface,tr(action),(cx-78,y),22,limit=108)
        keycap(cx+36,177,49,"A" if side==1 else "left")
        keycap(cx+94,177,49,"D" if side==1 else "right")
        keycap(cx+65,220,108,"W" if side==1 else "up")
        keycap(cx+65,263,108,"Space" if side==1 else "P")

    art.panel(surface,(375,105,300,116))
    art.label(surface,tr("In a match"),(525,124),19,art.MINT,244)
    for y,key,action in ((155,"Esc","Pause"),(195,"Enter","Resume")):
        keycap(458,y,99,key)
        art.label(surface,tr(action),(590,y),22,limit=118)
    return surface


def _practice_reset_switch(pitch, mouse):
    rect = pygame.Rect(375, 60, 300, 37)
    state = f.practice_reset
    color = art.MINT if state else art.RIM
    art.panel(pitch, rect, art.YELLOW if rect.collidepoint(mouse) else color, 12)
    art.label(pitch, tr("Reset after goal?"), (485,78), 21, art.WHITE, 195)
    art.panel(pitch, (591,66,75,25), None, 12, color)
    pygame.draw.circle(pitch, art.NAVY, (653 if state else 604,78), 8)
    art.label(pitch, tr("YES" if state else "NO"), (618 if state else 639,78), 18, art.NAVY, 41)
    return rect


def _practice_picker(pitch, mouse, index, names=None, compact=False):
    names = it.enabled_items() if names is None else names
    y = 132 if compact else 279
    if not names:
        _message(pitch, tr("All items off"), y, art.WHITE)
        return []
    name = names[index]
    _, title, _ = it.effect(name, 1)
    if compact:
        art.panel(pitch,(368,104,314,56), art.RIM, 12)
        art.stamp(pitch, _small_icons[name], 443, y)
        art.label(pitch, tr(title), (545,y), 22, art.WHITE, 157)
    else:
        art.panel(pitch,(375,232,300,94), art.RIM)
        art.stamp(pitch, _practice_icons[name], 525,260)
        art.label(pitch, tr(title), (525,304), 23, art.WHITE, 172)
    arrows = []
    for step in (-1,1):
        x = 525+step*(128 if compact else 118)
        rect = pygame.Rect(x-21,y-21,42,42) if compact else pygame.Rect(x-24,y-34,48,68)
        art.panel(pitch,rect,None,12,art.YELLOW if rect.collidepoint(mouse) else art.MINT)
        pygame.draw.lines(pitch,art.NAVY,False,[(x-step*6,y-12),(x+step*6,y),(x-step*6,y+12)],5)
        arrows.append((rect,step))
    return arrows


def _match_controls(pitch, mouse, back, pause):
    for rect in (back,pause):
        if rect is None:
            continue
        hover = rect.collidepoint(mouse)
        art.panel(pitch,rect,art.MINT if hover else art.RIM,14)
        x,y = rect.center
        ink = art.YELLOW if hover else art.WHITE
        if rect == back:
            pygame.draw.line(pitch,ink,(x-12,y),(x+13,y),4)
            pygame.draw.lines(pitch,ink,False,[(x-1,y-11),(x-13,y),(x-1,y+11)],4)
        else:
            for dx in (-7,7):
                pygame.draw.rect(pitch,ink,(x+dx-3,y-12,7,25),border_radius=3)


def _message(pitch, text, y, color=art.YELLOW):
    w = min(475, u.GameFont(f.font,27).size(text)[0]+44)
    art.panel(pitch,(525-w//2,y-22,w,44),None,13)
    art.label(pitch,text,(525,y),27,color,w-22)


def Mode():
    pygame.init()
    pygame.display.set_caption(Language.caption(tr("Single game")))
    pitch = display.open_page((e.pitch_width, e.pitch_height))
    pygame.key.stop_text_input()
    modes = ["Time", "HomeAway", "Score", "Penalty", "Golden", "Free"]
    modenum = modes.index(f.mode0)
    titles = {"Penalty":tr("Penalties"), "HomeAway":tr("Home & Away"), "Golden":tr("Golden Ball"),
              "Free":tr("Free Game")}
    # 两个滑条都按档位等距排列，切换模式时各自保留所选值。
    options = {"Time":f.MATCH_LENGTHS, "Score":f.SCORE_TARGETS}
    selected = {"Time":f.gamespan, "Score":f.aimscore}
    for mode, choices in options.items():
        selected[mode] = min(choices, key=lambda value: abs(value-selected[mode]))
    field = ModeOptions.PitchOptions()
    slider = pygame.Rect(394,265,262,36)
    adjust = [(-1,pygame.Rect(307,263,40,40)),(1,pygame.Rect(703,263,40,40))]
    drag = False
    held = repeat_at = 0

    def leave(destination):
        """保存本次模式、时长和场地，开赛与返回主菜单使用同一套选择。"""
        f.gamespan, f.aimscore = selected["Time"], selected["Score"]
        f.mode = f.mode0 = modes[modenum]
        if f.mode == "HomeAway" and f.first_host():
            # 主场跟随球员，不随主菜单的背景选择改变。
            for i in range(2):
                f.home_backgrounds[i], f.home_layouts[i] = f.home_field(i+1, e.bgnum)
        if destination == "Game":
            f.et = f.draw = False
            f.tiescore = 0
        return destination

    def choose(index):
        mode = modes[modenum]
        choices = options[mode]
        selected[mode] = choices[min(len(choices)-1, max(0, index))]

    def move(delta):
        mode = modes[modenum]
        choose(options[mode].index(selected[mode])+delta)

    def slide(x):
        count = len(options[modes[modenum]])
        choose(round((x-slider.left)*(count-1)/slider.width))

    def draw_slider(mode, mouse):
        choices = options[mode]
        index = choices.index(selected[mode])
        art.panel(pitch,(300,260,450,46),None,12)
        y = slider.centery
        for delta,rect in adjust:
            edge = choices[0] if delta<0 else choices[-1]
            ink = art.RIM if selected[mode]==edge else art.YELLOW if rect.collidepoint(mouse) else mint
            x = rect.centerx
            pygame.draw.lines(pitch,ink,False,[(x-4*delta,y-9),(x+5*delta,y),(x-4*delta,y+9)],4)
            label = f'{edge}"' if mode=="Time" else str(edge)
            art.label(pitch,label,(x-36*delta,y),19,art.WHITE,32)
        ticks = [slider.left+round(i*slider.width/(len(choices)-1)) for i in range(len(choices))]
        handle = ticks[index]
        pygame.draw.line(pitch,art.RIM,(slider.left,y),(slider.right,y),4)
        pygame.draw.line(pitch,mint,(slider.left,y),(handle,y),4)
        for i,x in enumerate(ticks):
            pygame.draw.circle(pitch,mint if i<index else art.RIM,(x,y),4)
        pygame.draw.circle(pitch,art.YELLOW if drag or slider.collidepoint(mouse) else mint,(handle,y),9)
        pygame.draw.circle(pitch,art.NAVY,(handle,y),4)

    labels = [tr("Small"), tr("Standard"), tr("Large")]
    clock = pygame.time.Clock()
    mint = art.MINT
    # 使用比赛开球时的站位、贴图和名牌，不启动比赛物理或角色输入。
    zoom = None
    names = (art.nameplate(ch.p1, 1), art.nameplate(ch.p2, 2))
    while True:
        mode = modes[modenum]
        bg,layout = field.view(mode)
        pitch.blit(art.stadium(bg, open_ceiling=Obstacles.is_open(layout),
                               colors=art.home_colors(field.editor or f.home_side)), (0,0))
        if zoom != f.pitch_zoom():
            zoom = f.pitch_zoom()
            for side, scale in enumerate(f.pitch_goals(), 1):
                e.set_goal(side, scale)
            ch.repic(1,1)
            ch.repic(2,1)
            lineup = ((ch.p1, ch.p1scaled[0], ch.shirtnew1, ch.foot1image, ch.pr1),
                      (ch.p2, ch.p2scaled[0], ch.shirtnew2, ch.foot2image, ch.pr2))
        t.regoal1(pitch)
        t.regoal2(pitch)
        layer = pygame.Surface((1050, 750), pygame.SRCALPHA)
        mouse = display.mouse_pos()
        u.context(f.font, 62, tr("Single game"), art.YELLOW, True, 0, 13, pitch, outline=True)
        field.draw(pitch, mouse, mode, selected["Time"])
        if mode in options:
            now = pygame.time.get_ticks()
            if held and now>=repeat_at:
                move(held)
                repeat_at = now+110
            draw_slider(mode, mouse)
            title = f'{tr("Time")} {selected[mode]}"' if mode=="Time" else tr("First to {}",selected[mode])
        else:
            title = titles[mode]
        u.context(f.font, 42, title, art.WHITE, True, 0, 194, pitch, outline=True, max_width=330)
        if mode not in options and not (mode=="HomeAway" and f.first_host()):
            if mode=="HomeAway":
                tip = tr('Two legs of {}" each. Switch ends for the second leg.' if f.swap_ends else
                         'Two legs of {}" each. Keep the same ends.', selected["Time"])
            elif mode=="Free":
                tip = tr("No time or goal limit. Pause to end the match.")
            else:
                tip = tr("The first goal wins the match." if mode=="Golden" else
                         "Best of five kicks, then sudden death.")
            art.panel(pitch, (204,263,642,40), None, 12)
            art.label(pitch, tip, (525,283), 21, mint, 616)
        left = u.rectbutton(layer,57,40,-200,218,u.leftlightimg,u.leftimg,pitch)
        right = u.rectbutton(layer,57,40,200,218,u.rightlightimg,u.rightimg,pitch)

        # 两侧真实球门就是预览。固定到比赛门线，方便对比横梁高度。
        arrows = []
        for i, cx in enumerate((393, 657)):
            player, head, shirt, shoe, radius = lineup[i]
            facing = 1 if i == 0 else -1
            x = e.pitch_width/2 - facing*ch.setloc
            foot_pos = x + facing*(radius-2)*zoom, e.ground-(ch.fr+0.1)*zoom
            art.shadow(pitch, x, 40*zoom, e.ground)
            art.player_art(pitch, head, shirt, shoe, x, e.ground, zoom, facing, foot_pos)
            art.badge(pitch, names[i], x, e.ground+40, color=player.col, secondary=player.secondary)
            panel = pygame.Rect(cx-122, 477, 244, 104)
            theme = art.accent(player.col)
            art.panel(pitch, panel, theme, 16, art.mix(art.NAVY,player.col,0.13))
            scale = f.goal_scales[i]
            label = labels[f.goal_sizes.index(scale)]
            art.label(pitch, tr("P1 goal" if i == 0 else "P2 goal"), (cx,504), 25, theme, 204)
            art.label(pitch, f"{label} {scale:.0%}", (cx,548), 25, art.WHITE, 151)
            for rect, direction in ModeOptions.arrows(pitch, mouse, cx-97, cx+97, 548):
                arrows.append((rect, i, direction))
        menu = art.button(pitch,(431,670),(170,56),tr("Menu"),33,mouse,art.MINT)
        start = art.button(pitch,(619,670),(170,56),tr("START"),33,mouse)
        for event in display.events():
            if event.type == QUIT:
                pygame.quit()
                sys.exit()
            if event.type == KEYDOWN and not getattr(event, "repeat", False):
                if event.key == K_ESCAPE:
                    return leave("Menu")
                if event.key in (K_RETURN, K_KP_ENTER):
                    return leave("Game")
            if event.type==pygame.WINDOWFOCUSLOST or (event.type==MOUSEBUTTONUP and event.button==1):
                drag, field.drag, held = False, None, 0
            elif event.type==MOUSEMOTION and field.drag:
                field.select_venue(display.canvas_pos(event.pos)[0])
            elif event.type==MOUSEWHEEL and field.step(mouse, event.y):
                continue
            elif event.type==KEYDOWN and event.key in (K_LEFT,K_RIGHT) and field.step(mouse, 1 if event.key==K_RIGHT else -1):
                continue
            elif modes[modenum] in options:
                if event.type==MOUSEMOTION and drag:
                    slide(display.canvas_pos(event.pos)[0])
                elif event.type==KEYDOWN:
                    move({K_LEFT:-1,K_RIGHT:1,K_PAGEUP:10,K_PAGEDOWN:-10}.get(event.key,0))
                elif event.type==MOUSEWHEEL:
                    move(event.y)
            if event.type != MOUSEBUTTONDOWN or event.button != 1:
                continue
            point = display.canvas_pos(event.pos)
            if menu.collidepoint(point):
                return leave("Menu")
            if start.collidepoint(point):
                return leave("Game")
            field.click(point)
            if left.collidepoint(point) or right.collidepoint(point):
                drag, held = False, 0
                modenum = (modenum + (1 if right.collidepoint(point) else -1)) % len(modes)
            elif modes[modenum] in options:
                drag = slider.inflate(18,0).collidepoint(point)
                if drag:
                    slide(point[0])
                for delta,rect in adjust:
                    if rect.collidepoint(point):
                        move(delta)
                        held, repeat_at = delta, pygame.time.get_ticks()+350
            for rect, i, direction in arrows:
                if rect.collidepoint(point):
                    index = f.goal_sizes.index(f.goal_scales[i])
                    f.goal_scales[i] = f.goal_sizes[(index + direction) % len(f.goal_sizes)]
                    e.set_goal(i+1, f.pitch_goals()[i])
        display.present()
        clock.tick(60)


def _second_half_kickoff(space, ball, player1, player2, foot1, foot2):
    """确认进入下半场时才将双方和球归位，保留道具改变过的体型、关节和球体。"""
    for direction, player, foot in ((-1,player1,foot1),(1,player2,foot2)):
        GroundRules.place(space, (player, foot), e.pitch_width/2 + direction*ch.setloc)
    Ball.kickoff(ball.body)
    space.reindex_shapes_for_body(ball.body)


def Game(training=False):
    ch.refresh_identities()
    if training or f.mode0 != "HomeAway":
        return _play(training)

    # 在交换左右站位之前按原始玩家编号取主场，退出比赛时恢复普通场地。
    original = f.home_side, e.bgnum, f.obstacle_layout
    home = f.first_host()
    if home:
        first_field = f.home_field(home, e.bgnum)
        second_field = f.home_field(3-home, e.bgnum)
    else:
        first_field = second_field = (e.bgnum, f.obstacle_layout)
    try:
        f.home_side = home
        return _two_legs(first_field, second_field)
    finally:
        f.home_side, e.bgnum, f.obstacle_layout = original


def _two_legs(first_field, second_field):
    # 加时和点球由终场或统计页进入，沿用次回合的球员位置和键位。
    first = None
    if f.mode == "Penalty":
        phase = 0
    elif f.et:
        phase = 3
    else:
        e.bgnum, f.obstacle_layout = first_field
        first = _play(False, leg=1)
        if isinstance(first, str):
            return first
        phase = 2
    e.bgnum, f.obstacle_layout = second_field
    players = ch.p1num, ch.p2num
    shirts = ch.shirtnum1, ch.shirtnum2
    home = f.home_side
    try:
        if f.swap_ends:
            f.goal_scales.reverse()
            ch.select_lineup(players[::-1], shirts[::-1])
        elif home:
            # 不换边时队员保留左右位置，主场身份仍须交给对手。
            f.home_side = 3-home
        return _play(False, leg=phase, first_leg=first)
    finally:
        f.home_side = home
        if f.swap_ends:
            f.goal_scales.reverse()
            ch.select_lineup(players, shirts)
        it.resetphysics()


def _forfeiting_player(pitch, swapped):
    """双人共用一个返回键，明确退出方。按钮顺序跟随当前场上站位。"""
    ids = f.fixture.humans[::-1] if swapped else f.fixture.humans
    if not all(ids):
        return max(ids)
    shade = pitch.copy()
    veil = pygame.Surface(shade.get_size(), pygame.SRCALPHA)
    veil.fill((6, 18, 33, 190))
    shade.blit(veil, (0, 0))
    zh = Language.current == 'zh'
    art.panel(shade, (147,221,756,296), art.GOLD, 24)
    art.label(shade, "哪位玩家弃赛？" if zh else "Who is forfeiting?", (525,270), 36, art.GOLD, 665)
    art.label(shade, "弃赛方本轮按 0 - 3 负" if zh else "The player who leaves loses this fixture 0 - 3.",
              (525,321), 23, art.WHITE, 650)
    clock = pygame.time.Clock()
    with t.replay_break():
        while True:
            pitch.blit(shade, (0,0))
            mouse = display.mouse_pos()
            choices = [(art.button(pitch,(357+336*i,391),(304,55),f"P{human}  {p.display_name}",
                                   26,mouse,art.MINT if human==1 else (255,155,166)), human)
                       for i,(human,p) in enumerate(zip(ids, (ch.p1,ch.p2)))]
            choices.append((art.button(pitch,(525,466),(244,45),"取消" if zh else "Cancel",
                                       23,mouse,art.ICE), 0))
            display.present()
            for event in display.events():
                if event.type == QUIT or (event.type == KEYDOWN and event.key == K_ESCAPE):
                    return 0
                if event.type == MOUSEBUTTONDOWN and event.button == 1:
                    pos = display.canvas_pos(event.pos)
                    for rect, human in choices:
                        if rect.collidepoint(pos):
                            return human
            clock.tick(60)


def _input_layout(training, second_leg, swapped):
    if training:
        return False, 0
    if f.fixture:
        return f.fixture.inputs(swapped)
    if f.single_player_keys and f.controllers.count(0) == 1:
        side = f.controllers.index(0) + 1
        return False, 3-side if swapped else side
    return second_leg and (f.swap_keys != swapped), 0


def _play(training, leg=0, first_leg=None):
    # 本函数中 1、2 始终代表左、右。只有输入、名牌和统计需要映射回 P1、P2。
    away_penalties = f.mode == "Penalty" and f.mode0 == "HomeAway"
    second_leg = leg in (2,3) or away_penalties
    swapped = second_leg and f.swap_ends
    # 加时和点球沿用次回合的主客身份、站位与键位。
    factors = ch.venue_factors(f.home_side, f.home_advantage and not training)
    if f.fixture and not training:
        factors = f.fixture.factors(factors, swapped)
    crowd = MatchAudio.Crowd(f.home_side if f.home_advantage and not training else 0)
    # 赛事关闭主场优势时，点球、扑救和终场也与普通进球一样使用中立欢呼。
    cheer_home = crowd.home if f.fixture else f.home_side
    it.resetphysics(swapped)
    reverse_input, solo_side = _input_layout(training, second_leg, swapped)
    # 电脑跟随玩家身份换边，练习场仍用于双人试键。
    lineup = (0, 0) if training else f.controllers
    bots = {}
    for player, index in enumerate(lineup, 1):
        if index:
            side = 3-player if swapped else player
            bots[side] = (Tactics.TournamentBot(index, f.fixture.levels[player-1])
                          if f.fixture else Tactics.Bot(index))

    def reset_bots():
        for bot in bots.values():
            bot.reset()

    if leg == 2:
        prior = (first_leg.score2, first_leg.score1) if swapped else (first_leg.score1, first_leg.score2)
    elif leg == 3:
        prior = f.tiescore, f.tiescore
    else:
        prior = (0,0)
    timed = f.mode in ("Time", "HomeAway")
    free = not training and f.mode == "Free"
    free_end = None
    target_score = 1 if f.mode == "Golden" else f.aimscore
    # 主客场各回合独立计时，汇总时合并事件轴。普通计时赛的加时直接延续正赛。
    offset = f.gamespan if f.mode == "Time" and f.et else 0
    goal1 = False
    goal2 = False
    scorechange = True
    result_started = end_started = None
    jumps = JumpInput(reverse_input, solo_side)
    shoot1 = False
    shoot2 = False
    trail=[]
    weather=1
    draw = False
    away_winner = 0  # 终场由客场进球决定的胜方，使用原始 P1/P2 编号。
    if f.mode == 'Time' and f.et:
        score1 = score2 = f.tiescore
    else:
        score1 = score2 = 0
    #初始化游戏框架与空间
    pygame.init()
    pygame.font.init()
    pygame.key.set_repeat()
    space = pymunk.Space()
    zoom = f.pitch_zoom()
    space.gravity = 0, e.gravity*zoom
    space.collision_slop *= zoom
    dt = f.dt * 1.5 if training else f.dt
    #初始化界面
    pitch = display.open_page((e.pitch_width, e.pitch_height))
    pygame.key.stop_text_input()
    pymunk.pygame_util.DrawOptions(pitch)
    #添加背景
    e.slope = ramp_shape = None
    floor = e.rect(e.floor[0],e.floor[1],e.floor[2],e.floor[3],e.fel,e.ffr,space)
    floor.collision_type = e.SURFACE
    layout = f.obstacle_layout
    open_ceiling = Obstacles.is_open(layout)
    drop = Obstacles.ceiling_drop(layout)
    for loc in Obstacles.walls(drop, open_ceiling):
        wall = e.rect(*loc,e.eel,e.efr,space)
        if loc[0] == e.pitch_width:
            wall.collision_type = e.SURFACE
    for pos in Obstacles.upper_corners(drop, open_ceiling):
        e.triangle(pos,e.eel,e.efr,space).collision_type = e.SURFACE
    goals = {side: it.change_goal(side, scale, space, ())
             for side, scale in enumerate(f.pitch_goals(), 1)}
    obstacles = Obstacles.install(space, layout)
    boards = Obstacles.boards(layout)
    impacts = MatchAudio.Impacts(space)
    item_audio = MatchAudio.ItemAudio()
    visuals = art.MatchArt(space, swapped)
    backbutton = pygame.Rect(22, 32, 62, 58)
    pausebutton = pygame.Rect(966, 32, 62, 58)
    replaybutton = statsbutton = penbutton = etbutton = pygame.Rect(0,0,0,0)
    if training:
        key_test = MatchKeys.KeyTest()
        keycaps = {}
        practice_board = _practice_board(compact=bool(layout),keycaps=keycaps)
        practice_hint = 727 if layout else 357
        practice_names = it.enabled_items()
        practice_index = 0
        practice_next = 0
        practice_notice = 0

    ordernow = 0
    win = 0
    if f.mode == "Penalty":
        pen1dic = {1:0,2:0,3:0,4:0,5:0,6:0}
        pen1=[]
        pen2dic = {1:0,2:0,3:0,4:0,5:0,6:0}
        pen2=[]
        penround = 1
        order = random.randint(0,1)
        ordernow = order #1,0
        save1 = False
        save2 = False

    def place_players(kicker=0):
        """点球时主罚人向前站，其余重开球时双方回到各自的开场位置。"""
        for side, parts in groups().items():
            if kicker:
                step = 200 if side == kicker else 0
                x = e.goalline1 + step if side == 1 else e.goalline2 - step
            else:
                x = e.pitch_width/2 + (-ch.setloc if side == 1 else ch.setloc)
            GroundRules.place(space, parts, x)

    #添加球与人
    ball = Ball.newball(space)
    if training:
        GroundRules.reset_body(ball.body, _PRACTICE_BALL)
        space.reindex_shapes_for_body(ball.body)
    player1 = ch.player(space,1,ordernow)
    player2 = ch.player(space,2,ordernow)
    foot1 = ch.foot(space,1,ordernow)
    foot2 = ch.foot(space,2,ordernow)
    ch.joint(player1.body,foot1.body,space,1,ordernow)
    ch.joint(player2.body,foot2.body,space,2,ordernow)

    def new_penalty():
        return _Penalty(ordernow, ball, (player1, foot1), (player2, foot2))

    penalty = new_penalty() if f.mode == "Penalty" else None
    # 开球的初速度可能向上。倒计时结束后，球第一次转为下落才吹哨。
    awaiting_drop = not training and not penalty
    terrain = GroundRules.Terrain()
    pond = notice = None

    def groups():
        return {1:(player1,foot1), 2:(player2,foot2)}

    ballimage = Ball.sprite(Ball.bimg)
    p1scale = 1
    p2scale = 1

    def reload():
        recorder.clear()
        item_audio.stop()
        crowd.close()
        importlib.reload(t)
        it.resetball()
        it.resetphysics()


    #道具部分
    items = True
    if items:
        itemson = []
        itemslife = []
        # 同一个作用对象的同一种效果只保留最后一次拾取记录。
        active = {}
        itemsball = {"Bouncyball":0,"Dullball":0,"Bigball":0}
        itemsgoal = {"Biggoal1":0,"Biggoal2":0,"Slope1":0,"Slope2":0}
        itemsenv = {"Streaker":0,"Sand":0,"Slippery":0,"Rain":0,"Moonwalk":0}
        itemsenv.update(dict.fromkeys(GroundRules.WIDTHS, 0))
        itemsp1 = {"Jumpaug":0,"Speedaug":0,"Freeze":0,"Disable":0,"Big":0,"Small":0,"Power":0,"Wind":0}
        itemsp2 = {"Jumpaug":0,"Speedaug":0,"Freeze":0,"Disable":0,"Big":0,"Small":0,"Power":0,"Wind":0}

        if training:
            lasttouch = 0
        elif f.mode != 'Penalty':
            if ball.body.velocity[0] >=0:
                lasttouch = 2
            else:
                lasttouch = 1
        else:
            if ordernow == 1:
                lasttouch = 2
            else:
                lasttouch = 1
        slogan = ""
        slogantime = 0

        def itemcollect(side, name):
            when = offset - t.pausetime(f.waittime)
            (ic1 if side == 1 else ic2).append(_icons[name])
            (ict1 if side == 1 else ict2).append(when)

    stats = True
    # 点球保留此前的统计，常规计时赛加时沿用原累计值。
    # 主客场各回合独立采样，写回统计模块前先保留此前各回合的快照。
    previous = Statistics if not leg and f.mode0 != "Penalty" and (f.et or penalty) else None
    earlier = ()
    if leg == 2:
        earlier = first_leg.periods
    elif leg == 3 or away_penalties:
        earlier = Statistics.periods

    def pitch_now():
        return MatchData.PitchState.current(swapped, terrain.patches, skr, obstacles, boards, drop, open_ceiling)

    def ball_out():
        # 按当前球半径判断整球越过画面上沿。大球和小球都能擦边飞回场内。
        return ball.body.position.y <= -ball.radius

    log = MatchData.MatchLog(leg, previous, swapped_penalties=away_penalties, pitch_now=pitch_now,
                             swap_ends=f.swap_ends)

    def carried(key, default=0):
        # 进入加时或点球时按玩家身份读取已有统计。
        return tuple(getattr(previous, key+str(i), default) for i in log.order)

    scorelist1, scorelist2 = map(list, carried("scorelist", ()))
    ic1, ic2 = map(list, carried("ic", ()))
    ict1, ict2 = map(list, carried("ict", ()))
    dist1, dist2 = carried("dist")
    jump1, jump2 = carried("jump")
    touch1, touch2 = carried("touch")
    att1, att2 = carried("att")
    hitbar1, hitbar2 = carried("hitbar")
    dist1b, dist2b = player1.body.position.x, player2.body.position.x
    touchstate1 = touchstate2 = False
    barstate1 = barstate2 = False

    scoreboard = _Scoreboard(swapped)
    burst = None
    skr = None

    def trace_ball(shoot1, shoot2):
        # 一个显示帧可能包含多次触球。物理子步内先处理触球，再记录球心位置，
        # 这样只保留最后一次射门或头球以后的真实轨迹。
        nonlocal processed, att1, att2
        while processed < len(visuals.impacts):
            side, point = visuals.impacts[processed]
            processed += 1
            stamp = offset - t.pausetime(f.waittime)
            if not controls.shot_keys[side-1]:
                log.header(side, point, stamp)
            elif (shoot1, shoot2)[side-1]:
                log.shoot(side, point, stamp)
                if side == 1:
                    att1 += 1
                else:
                    att2 += 1
            else:
                log.deflect(side, point)
            # 与射门图同一次触球绑定。球心过线后门内补碰仍保留原来射门的起脚动作。
            if log.before_line is None:
                recorder.touch(recorder.now)
        log.follow(ball.body.position)

    def record_play(x, y):
        nonlocal touchstate1, touchstate2, touch1, touch2, lasttouch
        nonlocal dist1, dist2, dist1b, dist2b
        nonlocal barstate1, barstate2, hitbar1, hitbar2, att1, att2
        p1x, p1y = player1.body.position
        p2x, p2y = player2.body.position
        body_d1 = (x-p1x)**2 + (y-p1y)**2
        body_d2 = (x-p2x)**2 + (y-p2y)**2
        foot_d1 = _distance_sq(x, y, foot1.body.position)
        foot_d2 = _distance_sq(x, y, foot2.body.position)
        near1 = 1 not in terrain.falls and (1 in visuals.contacts or 3 in visuals.contacts or body_d1 <= 4000*zoom**2 or foot_d1 <= 750*zoom**2)
        near2 = 2 not in terrain.falls and (2 in visuals.contacts or 4 in visuals.contacts or body_d2 <= 4000*zoom**2 or foot_d2 <= 750*zoom**2)
        if not touchstate1 and near1:
            lasttouch = 1
            touch1 += 1
            touchstate1 = True
        if not touchstate2 and near2:
            lasttouch = 2
            touch2 += 1
            touchstate2 = True
        if not near1 and body_d1 >= ch.playercritic:
            touchstate1 = False
        if not near2 and body_d2 >= ch.playercritic:
            touchstate2 = False

        if training:
            return

        if 1 not in terrain.falls:
            dist1 += abs(p1x - dist1b)*f.pitch_scale
        if 2 not in terrain.falls:
            dist2 += abs(p2x - dist2b)*f.pitch_scale
        dist1b, dist2b = p1x, p2x
        played = -t.pausetime(f.waittime)
        log.sample(played, x, None if 1 in terrain.falls else MatchData.center_x(player1,foot1),
                   None if 2 in terrain.falls else MatchData.center_x(player2,foot2))
        bar_d1 = (x-e.bar1)**2 + (y-e.barheight1)**2
        bar_d2 = (x-e.bar2)**2 + (y-e.barheight2)**2
        vx = ball.body.velocity[0]
        if barstate1 == False and vx<0 and bar_d1 <= (ball.radius + e.barr1 +2)**2:
            hitbar2 += 1
            barstate1 = True
        if barstate2 == False and vx>0 and bar_d2 <= (ball.radius + e.barr2 +2)**2:
            hitbar1 += 1
            barstate2 = True
        if bar_d1 >= (ball.radius + e.barr1 + 5)**2:
            barstate1 = False
        if bar_d2 >= (ball.radius + e.barr2 + 5)**2:
            barstate2 = False
        if pond is not None and not pond.recorded:
            # 扑出后若没有新的触球，继续在同一条点球轨迹上记录反弹。
            log.shoot(pond.side, pond.origin, played + offset, penalty=True, flight=pond.flight)
            pond.recorded = True
            if pond.side == 1:
                att1 += 1
            else:
                att2 += 1

    def update_player(side):
        nonlocal player1, player2, foot1, foot2, p1scale, p2scale
        timers = itemsp1 if side == 1 else itemsp2
        scale = 1.5 if timers["Big"] else 0.75 if timers["Small"] else 1
        disabled = timers["Disable"]
        jump = 75 if disabled else 175 if timers["Jumpaug"] else 100 if itemsenv["Rain"] else 125
        speed = 75 if disabled else 200 if timers["Speedaug"] else 125
        acc = 0.75 if timers["Speedaug"] else 0.45
        power = 1
        if timers["Power"]:
            power = it.shot_multiplier(active[side, "Power"][1])
        shot = {1: 0.022, 1.5: 0.033, 0.75: 0.016}[scale] * power
        foot_image = ch.shoe_image(side, swapped, bool(disabled))
        if side == 1:
            ch.jump1, ch.vmax1, ch.acc1, ch.shoot1 = jump, speed, acc, shot
            ch.foot1image0 = foot_image
            if scale != p1scale:
                p1scale = scale
                player1, pos = ch.changeplayer(1, space, player1, scale)
                foot1 = ch.changefoot(1, space, foot1, pos, scale)
                ch.rejoint(player1.body, foot1.body, pos, scale, space, 1)
                it.lift_clear(space,(player1,foot1))
        else:
            ch.jump2, ch.vmax2, ch.acc2, ch.shoot2 = jump, speed, acc, shot
            ch.foot2image0 = foot_image
            if scale != p2scale:
                p2scale = scale
                player2, pos = ch.changeplayer(2, space, player2, scale)
                foot2 = ch.changefoot(2, space, foot2, pos, scale)
                ch.rejoint(player2.body, foot2.body, pos, scale, space, 2)
                it.lift_clear(space,(player2,foot2))
        ch.repic(side, scale)
        if side in terrain.falls:
            terrain.park(space, side, groups()[side])

    def timers_for(side, tag):
        if tag in ("Biggoal","Slope"):
            return itemsgoal, f"{tag}{side}"
        if side:
            return (itemsp1 if side == 1 else itemsp2), tag
        return (itemsball if tag in itemsball else itemsenv), tag

    def update_effect(side, tag):
        nonlocal ball, ballimage, skr, weather, ramp_shape
        if tag in GroundRules.WIDTHS:
            if itemsenv[tag]:
                terrain.spawn(tag, (player1.body.position.x, player2.body.position.x, ball.body.position.x))
            else:
                terrain.remove(tag)
        elif tag == "Biggoal":
            scale = f.pitch_goals()[side-1] * (1.25 if (side, tag) in active else 1)
            goals[side] = it.change_goal(side, scale, space, goals[side])
        elif tag == "Slope":
            raised = side if (side,tag) in active else 0
            bodies = tuple(parts for i, parts in groups().items() if i not in terrain.falls)
            bodies += ((ball,), (skr,) if skr is not None else ())
            ramp_shape = it.change_slope(raised,space,floor,ramp_shape,goals,bodies)
            trail.clear()
            visuals.trail.clear()
        elif tag in ("Wind", "Moonwalk"):
            # 刷新任一效果时都从基准值重算，风力和月球重力可以独立到期。
            wind = 40 if itemsp1["Wind"] else -40 if itemsp2["Wind"] else 0
            gravity = e.gravity * Moonwalk.GRAVITY_SCALE if itemsenv["Moonwalk"] else e.gravity
            space.gravity = wind*zoom, gravity*zoom
        elif side:
            update_player(side)
        elif tag in itemsball:
            if itemsball["Bigball"] and Ball.ballscale == 1:
                ball = it.ChangetoBigger(space, ball)
                it.lift_clear(space,(ball,))
            elif not itemsball["Bigball"] and Ball.ballscale != 1:
                ball = it.ChangetoNormal(space, ball)
            if itemsball["Bouncyball"]:
                ball.body.mass, ball.elasticity, ball.friction = 0.5, 2.4, 0.05
                image = _image("./Resources/bouncyball.png")
            elif itemsball["Dullball"]:
                ball.body.mass, ball.elasticity, ball.friction = 2, 0.6, 0.2
                image = _image("./Resources/dullball.png")
            else:
                Ball.ballphysics(ball)
                image = Ball.bimg
            ballimage = Ball.sprite(image)
        elif tag == "Streaker":
            if not itemsenv["Streaker"]:
                space.remove(skr, skr.body)
                skr = None
            elif skr is None:
                skr = ch.Streaker(space)
        elif tag in ("Rain", "Slippery"):
            weather = 0.8 if itemsenv["Slippery"] else 1
            floor.elasticity = e.fel * (0.6 if itemsenv["Rain"] else 1)
            floor.friction = e.ffr * (0.1 if itemsenv["Slippery"] else 1.2 if itemsenv["Rain"] else 1)
            if ramp_shape is not None:
                ramp_shape.elasticity = floor.elasticity
                ramp_shape.friction = floor.friction
            if tag == "Rain":
                update_player(1)
                update_player(2)

    def clear_effect(side, tag):
        timers, key = timers_for(side, tag)
        timers[key] = 0
        active.pop((side, tag), None)

    def clear_slope():
        if e.slope:
            side = e.slope.side
            clear_effect(side, "Slope")
            update_effect(side, "Slope")

    def apply_item(item):
        nonlocal slogan, slogantime
        name = item[2]
        tag, slogan, side = it.effect(name, lasttouch)
        if not training:
            itemcollect(lasttouch, name)
        slogantime = t.pausetime(f.waittime + f.gamespan)
        opposite = {"Big": "Small", "Small": "Big",
                    "Bouncyball": "Dullball", "Dullball": "Bouncyball"}
        if tag in opposite:
            clear_effect(side, opposite[tag])
        if tag in ("Wind","Slope"):
            clear_effect(3-side, tag)
        timers, key = timers_for(side, tag)
        # 统一使用暂停时冻结的比赛时间，避免抢分赛经过 60 秒时计时器变为零。
        timers[key] = it.itemusage - t.pausetime(0)
        active[side, tag] = lasttouch, name
        update_effect(side, tag)
        if tag != "Streaker":  # 闯入者由下方的场内时钟首次及每隔三秒发声。
            GoalSound.item(tag)
        del itemslife[itemson.index(item)]
        itemson.remove(item)

    def expire_items():
        if not active:
            return
        now = -t.pausetime(0)
        for side, tag in tuple(active):
            timers, key = timers_for(side, tag)
            if now >= timers[key]:
                clear_effect(side, tag)
                update_effect(side, tag)

    def return_player(side):
        nonlocal dist1b, dist2b
        terrain.restore(space, side, groups(), ball)
        if side in bots:
            bots[side].reset()
        if side == 1:
            dist1b = player1.body.position.x
        else:
            dist2b = player2.body.position.x

    def clear_ground():
        nonlocal pond
        pond = None
        for tag in GroundRules.WIDTHS:
            clear_effect(0, tag)
            terrain.remove(tag)
        for side in tuple(terrain.falls):
            return_player(side)
        for side in (1,2):
            if (side,"Disable") in active:
                clear_effect(side, "Disable")
                update_player(side)

    def reset_items(*, pickups_frozen_at=None):
        """进球后重新开球、池塘点球及犯规后复位共用同一套物理和外观重置。"""
        nonlocal ball, ballimage, skr, weather, slogan
        nonlocal player1, player2, foot1, foot2, p1scale, p2scale
        clear_slope()
        clear_ground()
        if pickups_frozen_at is None:
            itemson.clear()
            itemslife.clear()
        else:
            # 出生时间用倒计时记账。即使进球不停表，也不扣除庆祝和回放的时长。
            shift = t.pausetime(0) - pickups_frozen_at
            itemslife[:] = [stamp + shift for stamp in itemslife]
        active.clear()
        item_audio.stop()
        terrain.contacts.clear()
        slogan = ""
        if skr is not None:
            space.remove(skr, skr.body)
            skr = None
        for timers in (itemsball, itemsgoal, itemsp1, itemsp2, itemsenv):
            timers.update(dict.fromkeys(timers, 0))
        weather = 1
        floor.friction, floor.elasticity = e.ffr, e.fel
        space.gravity = 0, e.gravity*zoom
        ballimage = it.resetball()
        if ball.radius != Ball.radius():
            ball = Ball.recreate(space, ball)
        Ball.ballphysics(ball)
        it.resetphysics(swapped)
        for side, scale in enumerate(f.pitch_goals(), 1):
            goals[side] = it.change_goal(side, scale, space, goals[side])
        # 进球跨过半场时不打断惯性。其他情况下重建关节，清除旧体型和踢球的残余冲量。
        if half != "break" or p1scale != 1:
            p1scale = 1
            player1, pos = ch.changeplayer(1, space, player1, 1)
            foot1 = ch.changefoot(1, space, foot1, pos, 1)
            ch.rejoint(player1.body, foot1.body, pos, 1, space, 1)
        if half != "break" or p2scale != 1:
            p2scale = 1
            player2, pos = ch.changeplayer(2, space, player2, 1)
            foot2 = ch.changefoot(2, space, foot2, pos, 1)
            ch.rejoint(player2.body, foot2.body, pos, 1, space, 2)

    def reset_ball(position=None):
        nonlocal lasttouch, touchstate1, touchstate2, barstate1, barstate2, awaiting_drop
        reset_bots()
        awaiting_drop = position is None and not training
        recorder.clear()
        crowd.stop()
        barstate1 = barstate2 = False
        if position is None:
            Ball.kickoff(ball.body)
        else:
            GroundRules.reset_body(ball.body, position)
        space.reindex_shapes_for_body(ball.body)
        trail.clear()
        visuals.trail.clear()
        visuals.kick = visuals.touch = None
        visuals.roll = 0.0
        visuals.reset_contacts()
        touchstate1 = touchstate2 = False
        lasttouch = 0
        log.clear_touch()

    def announce_kick(side, foul=False):
        nonlocal notice, pond, slogan
        pond = None
        log.clear_touch()
        slogan = ""
        title = "Double touch" if foul else "Penalty!"
        delay = 1.0 if foul else f.stoptime
        if not foul:
            # 公告期间保留水面，便于显示前扑动作。摆球时再统一撤下场地效果。
            clear_effect(0, "Pond")
        t.hold_kick(f.waittime+duration-time_left if timed and not training else None)
        if training:
            # 练习场直接摆球。出脚后恢复自由练习，既不结算也不重新发球。
            begin_kick(side)
        else:
            notice = (side, title, time.perf_counter(), delay)

    def begin_kick(side, *, out=False):
        """side 为主罚人，0 表示犯规、练习进球或出界后重开。"""
        nonlocal dist1b, dist2b, pond, jumps
        reset_items()
        place_players(side)
        dist1b, dist2b = player1.body.position.x, player2.body.position.x
        if side:
            reset_ball((e.pitch_width/2, e.ground-ball.radius))
        else:
            reset_ball(_PRACTICE_BALL if training and not out else None)
        jumps = JumpInput(reverse_input, solo_side)
        controls.ticks(False)
        if side:
            pond = _PondKick(side, ball, groups(), training)
        elif not training:
            log.restart(-t.pausetime(f.waittime))
            t.release_kick()

    def ground_contacts():
        nonlocal pond, slogan, slogantime
        now = -t.pausetime(0)
        terrain.observe(ball, groups())
        pit = terrain.contacts.get("Pit", ())
        if 0 in pit:
            GoalSound.ground("drop")
            reset_ball()
            pond = None
        for side, parts in groups().items():
            if side in terrain.falls:
                continue
            if side in pit:
                GoalSound.ground("fall")
                terrain.fall(space, side, parts, now)
                continue
            if side in terrain.contacts.get("Mud", ()):
                GoalSound.ground("squelch")
                terrain.injured.add(side)
                timers = itemsp1 if side == 1 else itemsp2
                timers["Disable"] = now + it.itemusage
                active[side, "Disable"] = side, "Disableneg"
                update_player(side)
                slogan = "Injury"
                slogantime = t.pausetime(f.waittime + f.gamespan)
        if "Pond" in terrain.contacts:
            GoalSound.ground("splash")
            announce_kick(terrain.contacts["Pond"])

    def draw_field(now, celebrating=False, at_break=False, ended=False, result=0):
        visuals.pitch(pitch, active, training)
        visible_time = -t.pausetime(0)
        if notice:
            visible_time += time.perf_counter()-notice[2]
        visuals.ground_effects(pitch, terrain.patches, terrain.falls, visible_time)
        Obstacles.draw(pitch, obstacles, boards, drop=drop, open_ceiling=open_ceiling)
        rolling = art.rolling_ball(ballimage, visuals.roll)
        if f.test:
            space.debug_draw(pymunk.pygame_util.DrawOptions(pitch))
        t.regoal1(pitch)
        for ix,iy,name in itemson:
            art.stamp(pitch, _icons[name], ix,min(iy,e.ground_at(ix,50)))
        if celebrating or at_break or ended:
            art.shadow(pitch, ball.body.position.x, ball.radius, moon=visuals.moon)
        else:
            if visuals.kick:
                trail.clear()
            else:
                if gamein == 2:
                    Ball.trajectory(ball,trail)
                _draw_trail(pitch,trail)
            visuals.ball(pitch,ball,rolling)
        visuals.show_result = ended or not scorechange
        visuals.pond_side = notice[0] if notice and notice[1]=="Penalty!" else 0
        visuals.pond_fall = ((notice[0], terrain.patches["Pond"], now-notice[2], notice[3])
                             if visuals.pond_side else None)
        visuals.players(pitch,(player1,player2),(foot1,foot2),active,result)
        t.regoal2(pitch)
        visuals.finish(pitch,(player1,player2),active,skr)
        return rolling

    def replay_frame(effect, age, left, right, rolling=None):
        # 从正式球场取帧，避开遮挡画面的进球弹窗、返回和暂停按钮。
        if rolling is None:
            rolling = draw_field(time.perf_counter(), celebrating=True, result=effect.side)
        frame = pitch.copy()
        scoreboard.draw(frame, left, right, effect.side, age)
        t.clock_panel(frame, half)
        if leg:
            t.aggregate_panel(frame, prior[0]+left, prior[1]+right)
        elif away_penalties:
            t.aggregate_panel(frame, f.tiescore, f.tiescore)
        if penalty:
            t.penaltydraw(frame,1,pen1dic,penround)
            t.penaltydraw(frame,2,pen2dic,penround)
        GoalReplay.crossing(frame, effect, age)
        art.stamp(frame,rolling,*ball.body.position)
        return frame

    def start_clip(side):
        # 进球记录立即引用此片段，录完后同一对象可在所有统计页重看。
        nonlocal pending_replay, burst
        burst = art.GoalBurst(side, penalty.crossing if penalty else ball.body.position)
        frame = replay_frame(burst, 0, score1 + int(side == 1), score2 + int(side == 2))
        clip = recorder.goal(frame, recorder.now)
        if f.goal_replay:
            pending_replay = clip
        return clip

    def complete_clip(age):
        # 通常直接取进球后半秒的实时场景。金球或短等待会提前重开，
        # 用同一场地、球体和碰撞规则走完余下的物理步，不再读取按键或结算事件。
        if age>=GoalReplay.AFTER:
            recorder.after(replay_frame(burst,GoalReplay.AFTER,score1,score2),GoalReplay.AFTER)
            return
        rate = controls.hz*f.exact
        step = round(age*rate)
        for i in range(int(age*GoalReplay.SAMPLE_RATE)+1, GoalReplay.POST_FRAMES+1):
            elapsed = i/GoalReplay.SAMPLE_RATE
            end = round(elapsed*rate)
            visuals.prepare(ball,player1,player2,foot1,foot2)
            for _ in range(end-step):
                space.step(dt/f.exact)
            step = end
            visuals.roll += (ball.body.position.x-visuals.start_x)/ball.radius
            visuals.time += elapsed-age
            age = elapsed
            frame = replay_frame(burst,elapsed,score1,score2)
            recorder.after(frame,elapsed,catch_up=True)
        # 补录时的门框、触球等碰撞不带到下一球。
        impacts.flush(time.perf_counter(),False)

    def capture_stats(target, halftime=False):
        def by_player(a, b):
            return (b,a) if swapped else (a,b)

        # 局内计数按左右。图表坐标已由 MatchLog 对齐，门高也按 P1、P2 保存。
        data = SimpleNamespace() if leg else target
        log.capture(data)
        data.players = by_player(ch.p1, ch.p2)
        target.bgnum = data.bgnum = e.bgnum
        target.crowd_colors = data.crowd_colors = art.home_colors(f.home_side)
        target.stadium_lights = data.stadium_lights = f.stadium_lights
        # 统计按原始 P1/P2 排列，标记本回合实际主队。
        data.home_player = by_player(1,2)[f.home_side-1] if f.home_side else 0
        if free:
            data.free_seconds = free_end
        data.goal_scales = by_player(*f.pitch_goals())
        target.pitch_zoom = data.pitch_zoom = zoom
        field = pitch_now()
        data.obstacles, data.boards = field.obstacles, field.boards
        data.ceiling_drop = field.ceiling_drop
        data.open_ceiling = field.open_ceiling
        data.col1, data.col2 = (player.col for player in data.players)
        data.score1, data.score2 = by_player(score1,score2)
        data.scorelist1, data.scorelist2 = by_player(scorelist1.copy(), scorelist2.copy())
        data.dist1, data.dist2 = by_player(dist1, dist2)
        data.jump1, data.jump2 = by_player(jump1, jump2)
        data.touch1, data.touch2 = by_player(touch1, touch2)
        data.att1, data.att2 = by_player(att1, att2)
        data.hitbar1, data.hitbar2 = by_player(hitbar1, hitbar2)
        data.ic1, data.ic2 = by_player(ic1.copy(), ic2.copy())
        data.ict1, data.ict2 = by_player(ict1.copy(), ict2.copy())
        if penalty:
            target.pen1, target.pen2 = by_player(pen1.copy(), pen2.copy())
        else:
            target.pen1, target.pen2 = [], []

        if leg:
            data.halftime = halftime
            data.duration = duration
            target.periods = (*earlier, data)
            LegStats.combine(target)
        else:
            target.periods = earlier
        target.leg_break = leg == 1 and not halftime
        target.legs = [(p.score1,p.score2) for p in target.periods[:2]]
        if len(target.legs)==1:
            target.legs.append(None)
        target.extra_score = None
        if len(target.periods)==3:
            extra = target.periods[2]
            target.extra_score = extra.score1, extra.score2
        a, b = target.players
        target.away_winner = away_winner
        winner = (0 if halftime or target.leg_break else
                  1 if target.score1>target.score2 else 2 if target.score2>target.score1 else away_winner)
        target.img1 = a.sides[0][winner]
        target.img2 = b.sides[1][3-winner if winner else 0]

    caption = Language.caption(tr("HELP") if training else tr("{} vs {}", ch.p1.nick, ch.p2.nick))
    pygame.display.set_caption(caption)
    controls = HoldInput(reverse_input, solo_side)
    recorder = GoalReplay.Recorder()
    pending_replay = None
    if not training:
        crowd.start()

    def possession():
        crowd.sample(ball, player1, player2)

    duration = f.extra_duration() if f.et else f.gamespan
    half = "first" if f.halftime and not training and timed and duration>0 else None
    break_started = None
    while True:
        if training:
            practice_time = -t.pausetime(0)
            gamein = 0 if t.Pause else 2
        elif timed:
            time_left = t.pausetime(f.waittime + duration)
            if half == "first" and time_left <= duration/2:
                half = "break"
                t.hold_at(f.waittime + duration/2)
                time_left = duration/2
            gamein = t.gamein(time_left <= 0 or goal1 or goal2,
                              time_left < duration and not t.Pause and not t.kickoff_remaining())
        elif free:
            gamein = t.gamein(free_end is not None or goal1 or goal2,
                              t.pausetime(f.waittime)<0 and not t.Pause)
        elif f.mode in ("Score","Golden"):
            gamein = t.gamein(target_score in (score1,score2) or goal1 or goal2,
                              t.pausetime(f.waittime)<0 and not t.Pause)
        elif f.mode == 'Penalty':
            gamein = t.gamein(win or (goal1 or goal2) or (f.mode =='Penalty' and (save1 or save2)), t.pausetime(f.waittime)<0 and t.Pause == False and goal1 == False and goal2 == False)
        if notice:
            side, title, started, delay = notice
            if time.perf_counter()-started >= delay:
                notice = None
                if title == "Double touch":
                    begin_kick(0)
                    gamein = 0
                else:
                    begin_kick(side)
            else:
                gamein = 0
        if terrain.falls:
            for side, (_, started) in tuple(terrain.falls.items()):
                if gamein == 2 and -t.pausetime(0)-started >= GroundRules.ABSENCE:
                    return_player(side)
                else:
                    terrain.park(space, side, groups()[side])
        # 中场继续模拟球员、脚和球的惯性及碰撞。只有比赛进行时才接受操作和记录数据。
        physics_state = 1 if half == "break" else gamein
        visuals.prepare(ball,player1,player2,foot1,foot2)
        if pond:
            pond.bind(ball, groups())
        kick = penalty or pond
        preparing = bool(pond and not pond.started)
        keeper = (2 if kick.left else 1) if kick and not kick.started else 0
        ground_check = ball_out if open_ceiling and physics_state == 2 else None
        terrain.contacts.clear()
        if physics_state==2 and terrain.patches and not preparing:
            current = groups()
            ground_check = lambda: (open_ceiling and ball_out()) or terrain.observe(ball, current)
        recorder.tick(time.perf_counter() if physics_state==2 and scorechange and not training else None)
        processed = 0
        shoot1, shoot2 = _advance(
            controls, space, dt, physics_state, player1, player2, foot1, foot2, visuals,
            bots=bots, ball=ball, jumps=jumps, blocked=terrain.falls,
            can_move1=1 not in terrain.falls and keeper!=1 and (preparing or not itemsp1["Freeze"]),
            can_move2=2 not in terrain.falls and keeper!=2 and (preparing or not itemsp2["Freeze"]),
            can_shoot1=1 not in terrain.falls and not itemsp1["Disable"] and not (preparing and keeper==1),
            can_shoot2=2 not in terrain.falls and not itemsp2["Disable"] and not (preparing and keeper==2),
            weather=weather, penalty=kick, ground_check=ground_check, pitch_now=pitch_now, factors=factors,
            possession=possession if physics_state==2 and not training and not preparing and not penalty else None,
            trace=trace_ball if stats and physics_state == 2 and not training and not kick else None)
        if physics_state == 2:
            if awaiting_drop and ball.body.velocity.y >= 0:
                GoalSound.kickoff()
                awaiting_drop = False
            # impacts 已合并同一球员的脚和身体，持续贴球或空挥均不会反复发声。
            if any((shoot1, shoot2)[side-1] for side, _ in visuals.impacts):
                GoalSound.kick(GoalSound.material(active))
            elif visuals.impacts and impacts.body >= 6:
                GoalSound.body(impacts.body)
        # 点球大战和场内点球都以主罚人的第一次实际触球为准，扑救后反弹入网仍能看到起脚。
        if keeper and kick.started and not training:
            recorder.touch(recorder.now)
        if preparing and pond.started:
            t.release_kick()
            if training:
                pond = None
            dist1b, dist2b = player1.body.position.x, player2.body.position.x
        waiting = bool(pond and not pond.started)
        if bots and not penalty and not waiting:
            jump1 += jumps.bot_counts[0]
            jump2 += jumps.bot_counts[1]
        visuals.advance(physics_state != 0, (shoot1,shoot2), active)
        x, y = ball.body.position

        if training and f.practice_reset and gamein == 2 and not waiting and e.net_at(x,y,ball.radius):
            # 练习开启进球重置时，归位前只播放一次音效，不记分。
            GoalSound.play()
            begin_kick(0)
            practice_next = practice_time
            x,y = ball.body.position
            gamein = 0

        if stats and gamein == 2 and not penalty and not waiting:
            record_play(x, y)
            if pond:
                if pond.result == "Double touch":
                    announce_kick(pond.side, foul=True)
                    gamein = 0
                elif pond.keeper_touched:
                    # 门将触球即恢复自由争抢。若同一脚反弹入网，仍为点球得分。
                    pond = None

        if open_ceiling and gamein == 2 and scorechange and not waiting and ball_out():
            if penalty:
                # 由点球大战统一登记本次罚失、播放庆祝并切换主罚方。
                penalty.result = penalty.result or "Ball out"
            else:
                begin_kick(0, out=True)
                gamein = 0
                x,y = ball.body.position
                slogan = "Ball out · Kickoff"
                slogantime = t.pausetime(f.waittime + f.gamespan)
                if training:
                    practice_next = practice_time

        if items and gamein == 2 and not penalty and not waiting:
            if training:
                if practice_names and not itemson and practice_time >= practice_next:
                    itemson.append((525,510 if layout == Obstacles.CENTER_CIRCLE else 436,practice_names[practice_index]))
                    itemslife.append(t.pausetime(f.waittime+f.gamespan))
            else:
                trigger = it.itemstrigger(it.spawn_threshold()) if len(itemson) < f.item_limit else None
                if trigger:
                    itemson.append(it.spaced_item(trigger, itemson, obstacles, boards))
                    itemslife.append(t.pausetime(f.waittime+f.gamespan))
                if itemslife and itemslife[0]-t.pausetime(f.waittime+f.gamespan) > it.itemlife:
                    del itemslife[0]
                    del itemson[0]
            for item in tuple(itemson):
                ix, iy, name = item
                iy = min(iy,e.ground_at(ix,50))
                reach = it.itemcritic + ball.radius
                if lasttouch and ix - reach < x < ix + reach and iy - reach < y < iy + reach:
                    apply_item(item)
                    x,y = ball.body.position
                    if training:
                        practice_index = (practice_index+1)%len(practice_names)
                        practice_next = practice_time+2
            expire_items()
            if terrain.patches and (training or not e.net_at(*ball.body.position, ball.radius)):
                ground_contacts()
                waiting = bool(pond and not pond.started)
                if notice:
                    gamein = 0
            x,y = ball.body.position

        # 点球按主罚人记账，普通比赛才按球门方向分别加分。
        if not training and gamein == 2 and scorechange and not waiting:
            if penalty:
                penalty.check_timeout()
                if penalty.result:
                    scored = penalty.result == "GOAL"
                    history, marks = (pen1, pen1dic) if penalty.left else (pen2, pen2dic)
                    history.append(scored)
                    marks[min(6, penround)] = 1 if scored else -1
                    if penalty.started:
                        side = 1 if penalty.left else 2
                        log.record_kick(side, penalty.origin, len(history), scored, penalty.flight,
                                        clip=start_clip(side) if scored else None)
                    goal1, goal2 = scored and penalty.left, scored and not penalty.left
                    save1, save2 = not scored and penalty.left, not scored and not penalty.left
                    if not scored:
                        # 罚失、扑救或二次触球均对防守方有利。
                        GoalSound.play(2 if penalty.left else 1, cheer_home)
                    scorechange = False
            else:
                net = e.net_at(x, y, ball.radius)
                goal1, goal2 = net == 2, net == 1
                if goal1 or goal2:
                    elapsed = -t.pausetime(f.waittime)
                    stamp = elapsed if free else max(1, math.ceil(elapsed))
                    if timed:
                        stamp = min(stamp, duration/2 if half=="first" else duration)
                    side = 1 if goal1 else 2
                    when = offset + stamp
                    scored = log.goal(side, elapsed + offset, clip=start_clip(side))
                    if scored and scored.penalty:
                        when = MatchData.PenaltyTime(when)
                    elif scored and scored.header:
                        when = MatchData.HeaderTime(when)
                    elif scored:
                        when = MatchData.ShotTime(when)
                    (scorelist1 if goal1 else scorelist2).append(when)
                    scorechange = False
            score1 += int(goal1)
            score2 += int(goal2)
            if goal1 or goal2:
                # 与记分同一帧触发，独立于弹窗开关、等待时间和金球终场。
                GoalSound.play(1 if goal1 else 2, cheer_home if penalty else crowd.home)

        # 进球/罚失只结算一次。等待由实时时钟驱动，计时暂停不影响足球的物理步进。
        now = time.perf_counter()
        impacts.flush(now, physics_state == 2, GoalSound.material(active))
        if not scorechange and result_started is None:
            crowd.stop()
            if not burst:
                recorder.clear()
            result_started = now
            gamein = 1
            if penalty:
                win = t.penaltywin(order,penround,score1,score2,pen1dic,pen2dic)
                if penalty.result == "Double touch":
                    # 决胜一罚不会进入下一轮，也要让球和两人归位。
                    place_players(1 if penalty.left else 2)
                    reset_ball((e.pitch_width/2, e.ground-ball.radius))
            if f.stoppage:
                t.Pause = True
            if items:
                pickups_frozen_at = None
                if f.keep_items_after_goal and not penalty and (goal1 or goal2) and itemson:
                    pickups_frozen_at = t.pausetime(0)
                    # 斜坡消失前，固定住未拾取道具在场上的显示位置。
                    itemson[:] = [(ix,min(iy,e.ground_at(ix,50)),name) for ix,iy,name in itemson]
                else:
                    itemson.clear()
                    itemslife.clear()
                clear_slope()
                clear_ground()
                slogan = ""

        ended = not training and (
            (timed and time_left <= 0)
            or free_end is not None
            or (f.mode in ("Score","Golden") and target_score in (score1, score2))
            or (f.mode == "Penalty" and win))
        age = now-result_started if result_started is not None else 0
        if ended or not scorechange:
            item_audio.stop()
        elif active or item_audio.moon or item_audio.next_siu is not None:
            item_audio.update(active, -t.pausetime(0), paused=gamein!=2 or waiting)
        celebrating = f.mode != "Golden" and burst is not None and age < f.stoptime
        if recorder.clip is not None and (age>=GoalReplay.AFTER or not celebrating):
            with t.replay_break():
                complete_clip(age)
            controls.ticks(False)
            visuals.last = pygame.time.get_ticks()
            now = time.perf_counter()
        if pending_replay is not None and not celebrating:
            # 播放以及停在末帧待确认的时间都不计入比赛，球场环境声继续。
            with t.replay_break():
                GoalReplay.show(pitch,pending_replay)
            pending_replay = None
            controls.ticks(False)
            jumps = JumpInput(reverse_input, solo_side)
            visuals.last = pygame.time.get_ticks()
            now = time.perf_counter()
        between_legs = ended and leg == 1 and not celebrating
        total1, total2 = prior[0]+score1, prior[1]+score2
        if ended and stats and ((leg == 2 and f.away_goals) or (leg == 3 and f.away_goals_extra)):
            scores = (score2,score1) if swapped else (score1,score2)
            home = log.order[f.home_side-1] if f.home_side else 0
            away_winner = LegStats.away_winner(earlier, home, *scores)
        # 球员表情、横幅和音效按场上左右，统计按玩家编号。
        decider = 3-away_winner if swapped and away_winner else away_winner
        winner_side = 1 if total1>total2 else 2 if total2>total1 else decider
        # 罚失提示保持一秒，不受进球动画设置影响。
        showing_miss = not scorechange and burst is None and age < 1
        if not scorechange and not ended and not celebrating and not showing_miss:
            if f.stoppage and half != "break":
                t.resume()
            if items:
                reset_items(pickups_frozen_at=pickups_frozen_at)
            if f.mode == "Penalty":
                ordernow = (ordernow+1)%2
                if ordernow == order:
                    penround +=1
                    if win == 0:
                        pen1dic[6] = pen2dic[6] =0
                save1 = False
                save2 = False
                for part in (player1, player2, foot1, foot2):
                    part.body.velocity = (0, 0)
                    part.body.angular_velocity = 0
                touchstate1 = touchstate2 = False
                if ordernow == 1:
                    lasttouch = 2
                else:
                    lasttouch = 1
            jumps = JumpInput(reverse_input, solo_side)
            if half != "break":
                place_players(2-ordernow if penalty else 0)
                dist1b, dist2b = player1.body.position.x, player2.body.position.x
                space.remove(ball, ball.body)
                ball = Ball.newball(space)
                reset_bots()
                awaiting_drop = not penalty
                visuals.reset_contacts()
                visuals.roll = 0.0
            trail.clear()
            result_started = None
            goal1 = False
            goal2 = False
            burst = None
            scorechange = True
            log.restart(-t.pausetime(f.waittime))
            if penalty:
                penalty = new_penalty()

        # 进球动画可能跨过半场。先完成这次结算，休息时再由玩家继续。
        at_break = half == "break" and scorechange
        if at_break:
            gamein = 0
            if break_started is None:
                recorder.clear()
                crowd.stop()
                break_started = now
                GoalSound.halftime()
                # 只在哨响时结算一次，休息期间的运动不计入统计。
                log.finish_period(duration/2)
                break_data = SimpleNamespace()
                capture_stats(break_data, halftime=True)
        # 短等待也能完整翻转比分。较长等待只延长提示停留时间。
        animation_age = age/min(1, f.stoptime) if celebrating else 0
        if ended and not celebrating and end_started is None:
            # 终场不再需要未进球的最后一次飞行，统计页仍引用已完成的片段。
            recorder.clear()
            end_started = now
            GoalSound.fulltime()
            if leg != 1:
                GoalSound.finish(winner_side, cheer_home)
        if not training:
            crowd.pause(t.Pause and scorechange and not at_break and not ended)
            if gamein == 2 and not waiting:
                crowd.update(controls.hz*f.exact)
        result = 0
        # 进球庆祝可能跨过终场哨。庆祝时看本次进球，整场结算时才看总比分。
        if celebrating:
            result = burst.side
        elif ended and not between_legs:
            result = winner_side
        elif penalty and (save1 or save2):
            result = 1 if save2 else 2
        if physics_state and itemsenv["Streaker"] and (skr.body.position.x >= e.pitch_width-150 or skr.body.position.x <= 150):
            skr.body.velocity = (-skr.body.velocity.x,skr.body.velocity.y)
        rolling = draw_field(now, celebrating, at_break, ended, result)
        light_button = None

        if celebrating:
            if recorder.clip is not None and age >= recorder.due:
                recorder.after(replay_frame(burst,age,score1,score2,rolling),age)
            if f.goal_popup:
                t.dim_field(pitch, animation_age, remaining=f.stoptime-age)
            burst.draw(pitch, animation_age)
        elif at_break:
            t.dim_field(pitch, now-break_started, final=True)
        elif ended and f.end_popup:
            t.dim_field(pitch, now-end_started, final=True)

        # 哨响后仍在场地上显示滚动的球。计时框、弹窗和按钮保持在上层。
        if at_break or (ended and not celebrating):
            art.stamp(pitch,rolling,*ball.body.position)
        mouse = display.mouse_pos()
        if training:
            pitch.blit(practice_board,(0,0))
            test_button = _practice_keys(pitch,mouse,keycaps,key_test)
            reset_switch = _practice_reset_switch(pitch, mouse)
            menu = art.button(pitch,(172,58),(245,56),tr("Menu"),30,mouse)
            about = art.button(pitch,(878,58),(245,56),tr("About Items"),29,mouse,art.MINT)
            arrows = _practice_picker(pitch, mouse, practice_index, practice_names, bool(layout)) if not notice else []
            if pygame.time.get_ticks() < practice_notice and not slogan and not pond:
                _message(pitch,tr("Settings not saved"),practice_hint,art.GOLD)
            elif key_test.all_eight and not slogan and not notice and not pond:
                _message(pitch,tr("Hold all 8 keys. Red = missing or inconsistent."),practice_hint,art.YELLOW)
            elif not slogan and practice_names and not notice and not pond:
                _message(pitch,tr("Kick the ball into the item to try it."),practice_hint,art.WHITE)
        else:
            scoreboard.draw(pitch,score1,score2,burst.side if celebrating else 0,animation_age)
            t.clock_panel(pitch, half)
            if leg:
                t.aggregate_panel(pitch,total1,total2)
            elif away_penalties:
                t.aggregate_panel(pitch,f.tiescore,f.tiescore)
            if penalty:
                t.penaltydraw(pitch,1,pen1dic,penround)
                t.penaltydraw(pitch,2,pen2dic,penround)
                if gamein==2 and scorechange:
                    kicker = ch.p1 if penalty.left else ch.p2
                    _message(pitch,tr("{}'s Turn",kicker.display_name),185 if away_penalties else 141)
            if gamein==0 and not t.Pause and (t.pausetime(f.waittime)>0 or t.kickoff_remaining()):
                _message(pitch,tr("Get ready!"),365)
        if active and not ended and scorechange:
            _draw_effects(pitch, active, training)
        if slogan and not ended and not at_break:
            title = "Moonwalk  |  1/3 gravity" if slogan=="Moonwalk" else slogan
            _message(pitch,tr(title),practice_hint if training else 185 if leg else 141)
            if slogantime - t.pausetime(f.waittime + f.gamespan)>1:
                slogan = ""
        # 足球飞过记分牌或练习说明时仍能看见它的位置。
        bx,by = ball.body.position
        if not ended and not at_break and not burst and by < (380 if training else 205):
            art.stamp(pitch,rolling,bx,by)
        if not training and gamein == 2 and scorechange and not ended and not notice:
            recorder.sample(pitch,recorder.now)
        if not training:
            # 回放与导出只保留场景及记分牌，不录入比赛中的返回、暂停按钮。
            _match_controls(pitch,mouse,backbutton,None if ended or at_break or notice or not scorechange else pausebutton)
        end_match_button = None
        if notice:
            side, title, started, delay = notice
            age = now-started
            awarded = title == "Penalty!"
            detail = tr("{}'s Turn",(ch.p1 if side==1 else ch.p2).display_name) if awarded else ""
            t.announcement(pitch,tr(title),detail,side if awarded else 3-side,
                           elapsed=age, popup=True, remaining=max(0,delay-age), duration=delay)
        elif waiting and not t.Pause and not ended:
            kicker = ch.p1 if pond.left else ch.p2
            _message(pitch,tr("{}'s Turn",kicker.display_name),practice_hint if training else 185 if leg else 141)
        elif celebrating:
            scorer = ch.p1 if burst.side == 1 else ch.p2
            t.announcement(pitch,"GOAL",tr("{} scores!",scorer.display_name),burst.side,
                           elapsed=animation_age, popup=f.goal_popup, remaining=f.stoptime-age)
            art.stamp(pitch,rolling,bx,by)
        elif between_legs:
            if f.swap_ends:
                hint = "Switch ends · swap keys" if f.swap_keys and not solo_side else "Switch ends · same keys"
            else:
                hint = "Same ends · swap keys" if f.swap_keys and not solo_side else "Same ends · same keys"
            t.announcement(pitch,tr("First leg complete"),tr(hint),result,
                           final=True,elapsed=now-end_started,popup=f.end_popup,score=f"{score1} - {score2}")
            statsbutton = art.button(pitch,(354,423),(318,58),tr("Statistics"),28,mouse,art.ICE)
            continue_button = art.button(pitch,(696,423),(318,58),tr("Start second leg"),29,mouse,art.MINT)
        elif ended:
            label = {"Time":"FULL TIME","Free":"FULL TIME","Score":"FULL MATCH","Penalty":"Penalties",
                     "HomeAway":"Aggregate after extra time" if f.et else "Aggregate",
                     "Golden":"Golden Ball"}[f.mode]
            winner = ch.p1 if result==1 else ch.p2
            message = "{} wins" if f.mode=="Golden" else "{} Wins"
            if away_winner:
                message = "{} wins on away goals"
            elif f.mode == "Penalty":
                message = "{} wins on penalties"
            elif f.et:
                message = "{} wins after extra time"
            if result and (f.mode == "Penalty" or f.et):
                cx = 299 if result == 1 else 751
                mark = "PEN" if f.mode == "Penalty" else "AET"
                if Language.current == 'zh':
                    mark = "点球胜" if f.mode == "Penalty" else "加时胜"
                art.panel(pitch, (cx-42, 8, 84, 26), None, 9, art.GOLD)
                art.label(pitch, mark, (cx, 21), 19, art.NAVY, 74)
            detail = tr(message,winner.display_name) if result else tr("It's a Draw")
            t.announcement(pitch,tr(label),detail,result,final=True,swapped=swapped,
                           elapsed=now-end_started,popup=f.end_popup,
                           score=None if f.mode=="Golden" else f"{total1} - {total2}")
            # 决胜一罚直接显示终场面板，仍需区分门将扑救和主罚人二次触球犯规。
            show_reason = penalty and (penalty.result in ("Double touch", "Ball out") or
                                       (penalty.result == "SAVED" and (penalty.keeper_touched or penalty.returned)))
            if show_reason:
                _message(pitch,tr(penalty.result),403)
            draw = timed and not winner_side
            left, right = 377, 673
            y = 462 if show_reason else 414
            primary = f.fixture.action(draw) if f.fixture else "Replay"
            replaybutton = art.button(pitch,(left,y),(268,54),tr(primary),32,mouse)
            statsbutton = art.button(pitch,(right,y),(268,54),tr("Statistics"),29,mouse,art.MINT)
            if draw and not f.fixture:
                require_extra = leg == 2 and f.away_goals and f.home_side
                penbutton = None
                if not f.et:
                    etbutton = art.button(pitch,(525 if require_extra else left,y+65),(268,54),tr("Extra Time"),29,mouse)
                if not require_extra:
                    penbutton = art.button(pitch,(525 if f.et else right,y+65),(268,54),
                                           tr("Penalty"),29,mouse,art.MINT)
        elif at_break:
            title = tr("Extra time break" if f.et else "Half-time break")
            t.announcement(pitch,title,tr("Press ENTER to Resume"),final=True,swapped=swapped,
                           elapsed=now-break_started,popup=True,score=f"{total1} - {total2}")
            break_stats_button = art.button(pitch,(354,423),(318,58),tr("View half-time stats"),28,mouse,art.ICE)
            continue_button = art.button(pitch,(696,423),(318,58),tr("Start second half"),29,mouse,art.MINT)
        elif showing_miss:
            t.announcement(pitch,tr(penalty.result),winner=result)
        elif t.Pause and t.Pauseanime:
            t.announcement(pitch,tr("PAUSED"),tr("Press ENTER to Resume"))
            if e.bgnum in e.FINAL_BACKGROUNDS:
                if Language.current == 'zh':
                    prompt = 'L  关闭球场灯光' if f.stadium_lights else 'L  打开球场灯光'
                else:
                    prompt = 'L  Turn lights off' if f.stadium_lights else 'L  Turn lights on'
                light_button = art.button(pitch,(525,482),(284,46),prompt,24,mouse,art.MINT)
            if free:
                end_match_button = art.button(pitch,(525,486),(290,56),tr("End match"),28,mouse,art.MINT)

        if ended and stats:
            if timed:
                log.finish_period(duration)
            elif free:
                log.finish_period(free_end)
            if leg == 1:
                break_data = SimpleNamespace()
                capture_stats(break_data)
            else:
                capture_stats(Statistics)
            stats = False

        settled = ended and leg != 1 and (not f.fixture or not f.fixture.knockout or winner_side)
        if f.fixture and not settled and backbutton.collidepoint(mouse):
            warning = "退出本轮按 0 - 3 负" if Language.current == 'zh' else "Forfeit this fixture  0 - 3"
            y = 181 if penalty else 137
            art.panel(pitch, (21,y-20,315,40), art.GOLD, 10)
            art.label(pitch, warning, (178,y), 21, art.GOLD, 295)
        show_break_stats = False
        for event in display.events():
            if e.bgnum in e.FINAL_BACKGROUNDS and not ended:
                shortcut = event.type == KEYDOWN and event.key == pygame.K_l and not getattr(event,'repeat',False)
                clicked = (light_button and event.type == MOUSEBUTTONDOWN and event.button == 1
                           and light_button.collidepoint(display.canvas_pos(event.pos)))
                if shortcut or clicked:
                    f.stadium_lights = not f.stadium_lights
                    continue
            if training:
                key_test.event(event)
            if gamein == 2:
                jumps.event(event)
                controls.event(event)
            pressed_keys = pygame.key.get_pressed()
            leave = event.type == QUIT or (event.type == MOUSEBUTTONDOWN and event.button == 1
                                           and backbutton.collidepoint(display.canvas_pos(event.pos)))
            if f.fixture and leave and not settled:
                player = _forfeiting_player(pitch, swapped)
                if not player:
                    controls.ticks(False)
                    continue
                if event.type == QUIT:
                    # 先交回赛事中心保存判负，再由赛事中心或颁奖页退出。
                    pygame.event.post(event)
                reload()
                return f"Forfeit{player}"
            if event.type == QUIT:
                if f.fixture:
                    pygame.event.post(event)
                    reload()
                    return "Tournament"
                pygame.quit()
                sys.exit()
            if f.fixture and ended and leg != 1:
                # 哨响后保留终场结果，返回键不能覆盖已完成的比赛。
                if not celebrating:
                    if event.type == KEYDOWN and event.key in (K_RETURN, K_KP_ENTER):
                        reload()
                        return "Tournament"
                    if event.type == MOUSEBUTTONDOWN and event.button == 1:
                        point = display.canvas_pos(event.pos)
                        if statsbutton.collidepoint(point):
                            reload()
                            return "Statistics"
                        if replaybutton.collidepoint(point) or backbutton.collidepoint(point):
                            reload()
                            return "Tournament"
                continue
            if training and event.type == KEYDOWN and event.key==K_ESCAPE:
                item_audio.stop()
                return "Menu"
            if between_legs:
                clicked = event.type == MOUSEBUTTONDOWN and event.button == 1
                point = display.canvas_pos(event.pos) if clicked else None
                if clicked and statsbutton.collidepoint(point):
                    show_break_stats = True
                    break
                if ((event.type == KEYDOWN and event.key in (K_RETURN, K_KP_ENTER))
                        or (clicked and continue_button.collidepoint(point))):
                    reload()
                    return break_data
                if not clicked or not backbutton.collidepoint(point):
                    continue
            if at_break:
                clicked = event.type == MOUSEBUTTONDOWN and event.button == 1
                point = display.canvas_pos(event.pos) if clicked else None
                enter = event.type == KEYDOWN and event.key in (K_RETURN, K_KP_ENTER)
                if half == "break" and clicked and break_stats_button.collidepoint(point):
                    show_break_stats = True
                    break
                if half == "break" and (enter or (clicked and continue_button.collidepoint(point))):
                    pond = None
                    _second_half_kickoff(space, ball, player1, player2, foot1, foot2)
                    reset_bots()
                    recorder.clear()
                    awaiting_drop = True
                    visuals.reset_contacts()
                    for side in terrain.falls:
                        terrain.park(space, side, groups()[side])
                    dist1b, dist2b = player1.body.position.x, player2.body.position.x
                    jumps = JumpInput(reverse_input, solo_side)
                    controls.ticks(False)
                    trail.clear()
                    visuals.trail.clear()
                    visuals.kick = visuals.touch = None
                    visuals.roll = 0.0
                    touchstate1 = touchstate2 = barstate1 = barstate2 = False
                    lasttouch = 2 if ball.body.velocity.x >= 0 else 1
                    slogan = ""
                    half = "second"
                    t.start_second_half()
                if not clicked or not backbutton.collidepoint(point):
                    continue
            if not notice and t.Pause == False and gamein !=1 and not training and (pressed_keys[K_ESCAPE] or (f.mpause and (display.mouse_pos()[0]<=0 or display.mouse_pos()[0]>=e.pitch_width-1 or display.mouse_pos()[1]<=0 or display.mouse_pos()[1]>=e.pitch_height-1))):
                gamein = 0
                t.Pauseanime = True
                t.Pause = True

            if (end_match_button and event.type==MOUSEBUTTONDOWN and event.button==1
                    and end_match_button.collidepoint(display.canvas_pos(event.pos))):
                free_end = max(0, -t.pausetime(f.waittime))
                t.hold_at(f.waittime + free_end)
                crowd.stop()
                break
            if t.Pause and gamein != 1 and (pressed_keys[K_RETURN] or pressed_keys[K_KP_ENTER]):
                # 下一帧按剩余倒计时决定是否可以操作，避免提前启用射门或风力。
                t.Pauseanime = False
                t.restart = True

            if event.type != MOUSEBUTTONDOWN or event.button != 1:
                continue
            point = display.canvas_pos(event.pos)
            if training:
                if test_button.collidepoint(point):
                    key_test.all_eight = not key_test.all_eight
                    key_test.unstable.clear()
                    continue
                if menu.collidepoint(point):
                    item_audio.stop()
                    return "Menu"
                if about.collidepoint(point):
                    item_audio.stop()
                    return "Aboutitems"
                if reset_switch.collidepoint(point):
                    f.practice_reset = not f.practice_reset
                    practice_notice = 0 if f.save_animation() else pygame.time.get_ticks()+2500
                    continue
                # 使用屏幕按钮切换，键盘方向键仍然控制二号玩家。
                for rect, step in arrows:
                    if rect.collidepoint(point):
                        practice_index = (practice_index+step)%len(practice_names)
                        practice_next = practice_time
                        itemson.clear()
                        itemslife.clear()
                        break
                continue
            if not notice and gamein != 1 and pausebutton.collidepoint(point):
                gamein = 0
                t.Pauseanime = True
                t.Pause = True
            if backbutton.collidepoint(point):
                reload()
                f.et = f.draw = False
                f.mode = f.mode0
                return "Menu"
            if ended and not celebrating:
                if replaybutton.collidepoint(point):
                    reload()
                    f.et = f.draw = False
                    f.mode = f.mode0
                    return "Game"
                if statsbutton.collidepoint(point):
                    reload()
                    f.draw = draw
                    if draw:
                        f.tiescore = total1
                    return "Statistics"
                if draw and penbutton and penbutton.collidepoint(point):
                    reload()
                    f.mode = 'Penalty'
                    f.tiescore = total1
                    return "Game"
                if draw and not f.et and etbutton.collidepoint(point):
                    reload()
                    f.et = True
                    f.tiescore = total1
                    return "Game"

        if show_break_stats:
            Statistics.Statistics(halftime=break_data)
            controls.ticks(False)
            pygame.display.set_caption(caption)
            continue

        just1, just2 = jumps.update(gamein == 2 and not t.Pause and scorechange,
                                    ball, player1, player2, (foot1,foot2), terrain.falls,
                                    factors=factors, penalty=bool(penalty or pond), held=controls.jump_keys,
                                    bots=bots)
        if not penalty and not waiting:
            jump1 += just1
            jump2 += just2

        if f.mode == 'Penalty':
            if ordernow == 1 and player1.body.position[0]>e.pitch_width/2:
                player1.body.position = (e.pitch_width/2,player1.body.position[1])
            if ordernow == 0 and player2.body.position[0]<e.pitch_width/2:
                player2.body.position = (e.pitch_width/2,player2.body.position[1])
        # 碰撞和道具到期也可能使速度超限，此处和按键加速使用相同的上限。
        for player, limit in ((player1, ch.vmax1*factors[0]), (player2, ch.vmax2*factors[1])):
            limit *= zoom
            vx, vy = player.body.velocity
            if abs(vx) > limit:
                player.body.velocity = math.copysign(limit, vx), vy

        if gamein == 2 and items:
            if itemsp1["Wind"] !=0:
                if ball.body.position[0]>=e.pitch_width-ball.radius-15 and ball.body.position[1]>=e.gh2-ball.radius-15:
                    ball.body.velocity +=(-200*zoom,0)
            elif itemsp2["Wind"] !=0:
                if ball.body.position[0]<=ball.radius+15 and ball.body.position[1]>=e.gh1-ball.radius-15:
                    ball.body.velocity +=(200*zoom,0)

        display.present()
        FPS = pygame.time.Clock()
        FPS.tick(f.fps)
