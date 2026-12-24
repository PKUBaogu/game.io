# -*- coding: utf-8 -*-
"""
Created on Sun Apr  2 23:24:28 2023

@author: YuQirui
"""
import math
from contextlib import contextmanager
import pygame
from Functions.Language import tr
import time
from Functions import Config as f
from Functions import FieldArt as art
from Functions import Environment as e
from Functions import Character as ch
from Functions import HomeBadge, Language
from Functions.TournamentUI import cup, stage as knockout_stage


def regoal1(pitch):
    pitch.blit(e.goal1front, e.goal_position(1,True,e.goal1front,e.bar1,e.gh1,e.goal1scale))
    pitch.blit(e.goal2front, e.goal_position(2,True,e.goal2front,e.bar2,e.gh2,e.goal2scale))
    
def regoal2(pitch):
    pitch.blit(e.goal1back, e.goal_position(1,False,e.goal1back,e.bar1,e.gh1,e.goal1scale))
    pitch.blit(e.goal2back, e.goal_position(2,False,e.goal2back,e.bar2,e.gh2,e.goal2scale))

Pause = False
tpass = []
ton = []
restart = False
Pauseanime = False
second_delay = 0
kick_hold = False


@contextmanager
def replay_break():
    """冻结比赛计时、加时与道具，不改变既有暂停及倒计时状态。"""
    global Pause
    paused = Pause
    Pause = True
    start = time.time()
    try:
        yield
    finally:
        elapsed = time.time() - start
        tpass[:] = [stamp + elapsed for stamp in tpass]
        Pause = paused


def hold_kick(frame_time=None):
    """场内点球准备期间停表，独立于玩家自己的暂停状态。"""
    global kick_hold
    resume()
    if frame_time is not None:
        # 按触发点球的那一帧停表，不能在计算碰撞时跨进半场或终场。
        ton[:] = [frame_time]
    kick_hold = True


def release_kick():
    global kick_hold
    kick_hold = False
    pausetime(0)


def _elapsed():
    return tpass[-1]-tpass[0] if tpass else 0


def kickoff_remaining():
    return max(0, second_delay-_elapsed())


def resume():
    """结算暂停前的比赛时间。倒计时中暂停时保留尚未等完的秒数。"""
    global Pause, restart, second_delay
    if tpass:
        ton.append(max(0, _elapsed()-second_delay))
        second_delay = kickoff_remaining()
        tpass.clear()
    Pause = restart = False


def start_second_half():
    """下半场开球等待不推进比赛时钟、道具或统计。"""
    global second_delay
    resume()
    second_delay = f.waittime
    now = time.time()
    tpass.extend((now,now))


def hold_at(elapsed):
    """在半场分界点停表，去掉进入休息画面这一帧多走的时间。"""
    global Pause, Pauseanime, restart, second_delay
    second_delay = 0
    ton[:] = [elapsed]
    tpass.clear()
    Pause = True
    Pauseanime = restart = False


def pausetime(n):
    # 仅需要本段开始和最后一次计时的时刻，不为等待或终场的每帧保留样本。
    if not Pause and not kick_hold:
        now = time.time()
        if not tpass:
            tpass.extend((now,now))
        else:
            tpass[-1] = now
    remaining = n-sum(ton)-max(0, _elapsed()-second_delay)
    if Pause and restart:
        resume()
    return remaining


def score_card(side, value, nick, color, elapsed=None, swapped=False, secondary=None):
    card = pygame.Surface((252,86), pygame.SRCALPHA)
    accent = art.accent(color)
    colors = color, secondary or color
    pulse = math.sin(math.pi*min(1,elapsed/0.62)) if elapsed is not None else 0
    art.panel(card,card.get_rect(),accent,16,art.mix(art.NAVY,color,0.16+0.14*pulse))
    player = 3-side if swapped else side
    home = 3-f.home_side if swapped and f.home_side else f.home_side
    if f.mode=="Golden":
        # 金球决胜不显示比分，仍保留人物编号与简称。
        for x in (16,228):
            art.color_bar(card, (x,19,8,48), colors)
        HomeBadge.identity(card,player,home,(126,20),accent,limit=185)
        art.label(card,nick,(126,54),40,art.WHITE,180)
        return card
    sign = 1 if side==1 else -1
    art.color_bar(card, (15 if side==1 else 229,17,8,52), colors)
    HomeBadge.identity(card,player,home,(126-50*sign,23),accent,limit=95)
    art.label(card,nick,(126-50*sign,55),34,limit=100)
    pygame.draw.line(card,accent,(126,16),(126,69),2)
    cx = 126+58*sign
    number_y, size = 42,61
    if elapsed is not None:
        # 在数字窗口内滚动旧、新比分，真实分数在进球判定时已更新。
        card.set_clip((cx-54,5,108,76))
        q = min(1,elapsed/0.36)
        shift = round(78*q*q*(3-2*q))
        if q<1:
            art.label(card,value-1,(cx,number_y-shift),size,art.WHITE,101)
        rise = math.sin(math.pi*min(1,max(0,(elapsed-0.22)/0.40)))
        art.label(card,value,(cx,number_y+78-shift),size+round(10*rise),art.mix(art.WHITE,accent,pulse),101)
        card.set_clip(None)
        pygame.draw.rect(card,art.mix(accent,art.WHITE,pulse),card.get_rect(),2+round(3*pulse),border_radius=16)
    else:
        art.label(card,value,(cx,number_y),size,art.WHITE,101)
    return card


def score(x, y, p1, p2, pitch, swapped=False):
    pitch.blit(score_card(1,x,p1,ch.p1.col,swapped=swapped,secondary=ch.p1.secondary),(115,24))
    pitch.blit(score_card(2,y,p2,ch.p2.col,swapped=swapped,secondary=ch.p2.secondary),(683,24))
    return x,y


def aggregate_panel(pitch, left, right):
    """按场上左右顺序显示累计比分，与本回合的滚动数字分开。"""
    art.panel(pitch,(425,116,200,40),art.GOLD,14)
    art.label(pitch,tr("Agg"),(525,135),24,art.GOLD,60)
    art.label(pitch,left,(464,136),29,art.accent(ch.p1.col),60)
    art.label(pitch,right,(586,136),29,art.accent(ch.p2.col),60)


def clock_panel(pitch, half=None):
    remaining = pausetime(f.waittime)
    stage = getattr(f.fixture, "stage", "")
    final = getattr(f.fixture, "is_final", False)
    if final and not stage:
        stage = knockout_stage(1)
    art.panel(pitch, (384,24,282,86), art.GOLD if final else art.MINT)
    countdown = max(remaining, kickoff_remaining())
    if countdown > 0:
        title, value = tr("Kickoff"), math.ceil(countdown)
    elif f.mode in ("Time","HomeAway"):
        if half == "break":
            title = tr("Half Time")
        elif stage and f.et and half in ("first","second") and Language.current=="en":
            title = "ET 1st half" if half=="first" else "ET 2nd half"
        elif half == "first":
            title = tr("Extra time · 1st half" if f.et else "First half")
        elif half == "second":
            title = tr("Extra time · 2nd half" if f.et else "Second half")
        else:
            title = tr("Extra Time" if f.et else "Time left")
        seconds = f.extra_duration() if f.et else f.gamespan
        value = max(0, math.ceil(seconds+remaining))
    else:
        title = (tr("Penalties") if f.mode=="Penalty" else
                 "Free Game" if f.mode=="Free" else
                 tr("Golden Ball") if f.mode=="Golden" else tr("First to {}", f.aimscore))
        value = None
    if stage:
        # 同一个计时框容纳轮次、半场和时间，下方留给总比分及点球提示。
        if final:
            art.stamp(pitch, cup(64), 413, 67)
        x = 435 if final else 394
        right = 656 if value is None else 554
        center = (x+right)//2
        art.label(pitch, stage, (center,49), 22, art.GOLD if final else art.MINT, right-x)
        art.label(pitch, title, (center,83), 29 if value is None else 21,
                  art.YELLOW if value is None else art.WHITE, right-x)
        if value is not None:
            pygame.draw.line(pitch, art.RIM, (561,41), (561,93), 2)
            art.label(pitch, value, (613,67), 53, art.YELLOW, 87)
    elif value is None:
        art.label(pitch, title, (525,67), 37, art.YELLOW, 252)
    else:
        art.label(pitch, title, (525,42), 24, art.MINT, 252)
        art.label(pitch, value, (525,80), 53, art.YELLOW, 242)


def dim_field(pitch, elapsed, final=False, remaining=None):
    # 先压暗场地，再画比分和足球，确保得分动画始终清晰。
    strength = min(1, 0.35+elapsed*3)
    if remaining is not None:
        strength *= min(1, remaining/0.14)
    dark = 255-round((101 if final else 48)*strength)
    pitch.fill((dark,dark,dark),special_flags=pygame.BLEND_RGB_MULT)


def announcement(pitch, title, detail="", winner=0, final=False, elapsed=0,
                 popup=False, remaining=None, score=None, duration=None, swapped=False):
    """弹窗只改变画面，不阻塞物理更新、按键或终场按钮。"""
    goal = remaining is not None
    duration = max(0.001, f.stoptime if duration is None else duration)
    show_score = final and score is not None and (popup or f.mode=="HomeAway")
    color = (ch.p1 if winner==1 else ch.p2).col if winner else art.MINT
    accent = art.accent(color)
    center_y = 270 if goal or final else 340
    width, height = (636, 212) if popup else (764 if goal else 886, 191)
    card = pygame.Surface((width,height), pygame.SRCALPHA)
    cx, cy = width//2, height//2
    art.panel(card,card.get_rect(),accent,24,art.mix(art.NAVY,color,0.16 if winner else 0))

    expressions = art.expressions(winner)
    for side, x, faces in ((1,94,ch.p1list),(2,width-94,ch.p2list)):
        expression = expressions[side-1]
        tint = art.accent(faces[3])
        pygame.draw.circle(card, art.mix(art.NAVY,tint,0.25), (x,cy), 70)
        pygame.draw.circle(card, tint, (x,cy), 70,5 if side==winner else 2)
        art.stamp(card,ch.portrait(faces[expression], (114,128)),x,cy-2)
        if final:
            who = f.side_label(3-side if swapped else side)
            if who != "CPU":
                art.player_tag(card, who, (x,cy+69), 29, ink=tint)

    if goal:
        pop = math.sin(math.pi*min(1,elapsed/0.38))
        for sign in (-1,1):
            for i in range(2 if popup else 3):
                x = cx+sign*((111 if popup else 152)+19*i+round(pop*8))
                pygame.draw.line(card,accent,(x-6,cy-13),(x+6,cy-43),6)
        art.label(card,title,(cx,cy-28),89+round(pop*16),accent,200 if popup else 303)
        if popup:
            pygame.draw.rect(card,art.RIM,(cx-122,height-22,244,5),border_radius=3)
            length = round(244*min(1,remaining/duration))
            pygame.draw.rect(card,accent,(cx-122,height-22,length,5),border_radius=3)
    elif show_score:
        art.label(card,title,(cx,cy-61),34,art.GOLD,288 if popup else 490)
        art.label(card,score,(cx,cy-5),68,accent,285)
    else:
        art.label(card,title,(cx,cy-30 if detail else cy),62 if detail else 84,art.YELLOW,288 if popup else 503)
    if detail:
        y = cy+(56 if show_score else 42)
        art.label(card,detail,(cx,y),35,art.WHITE,286 if popup else 402 if goal else 506)

    if popup:
        # 短暂回弹后停稳，GOAL 在重新开球前收起。
        enter = min(1,elapsed/0.24)
        leave = min(1,remaining/min(0.14,duration*0.18)) if goal else 1
        scale = (1+0.23*(enter-1)**2*(3*enter-1))*(1-0.10*(1-leave)**2)
        if scale != 1:
            card = pygame.transform.smoothscale_by(card,scale)
        card.set_alpha(round(255*leave))
        center_y += round(22*(1-enter)**2)
        if leave > 0.7:
            shadow = card.get_rect(center=(525,center_y+7))
            pygame.draw.rect(pitch,(6,18,33),shadow,border_radius=24)
    art.stamp(pitch,card,525,center_y)


def penaltydraw(pitch, side, marks, penround):
    count = 5 if penround<=5 else 6
    cx = 241 if side==1 else 809
    art.panel(pitch, (cx-112,116,224,40), None, 13)
    for i in range(count):
        center = (int(cx+(i-(count-1)/2)*34),136)
        mark = marks[i+1]
        if mark:
            pygame.draw.circle(pitch, art.MINT if mark==1 else (255,95,90), center,10)
        else:
            pygame.draw.circle(pitch, art.RIM, center,10,2)


def gamein(condition1,condition2):
    if condition1:
        gamein = 1
    elif condition2:
        gamein = 2
    else:
        gamein = 0
    return gamein

def penaltywin(order,penround,score1,score2,pen1dic,pen2dic):
    if penround<=5:
        s = 1
    else:
        s = 0
    if score1-score2 > list(pen2dic.values()).count(0)-s:
        win = 1
    elif score2-score1 > list(pen1dic.values()).count(0)-s:
        win = 2
    else:
        win = 0
    return win


        
        
