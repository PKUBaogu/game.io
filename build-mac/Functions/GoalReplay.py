"""从最后一次有效触球前半秒录至整球过线后半秒。仅赛中自动回放使用半速。"""
from array import array
from bisect import bisect_left
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import sys
import math
from tempfile import TemporaryFile
from threading import Lock

import pygame
from PIL import Image

from Functions import Config, Display, Environment as e, FieldArt as art, GoalVideo
from Functions.Language import tr


_encoder = ThreadPoolExecutor(max_workers=1, thread_name_prefix="Frames")
_exports = ThreadPoolExecutor(max_workers=1, thread_name_prefix="Video")
SAMPLE_RATE = 50
LEAD = 0.5
FALLBACK = 1.0
AFTER = 0.5
POST_FRAMES = round(AFTER*SAMPLE_RATE)


def crossing(scene, burst, age):
    """整球过线的瞬间，从进球高度朝门线上下两端亮起。最后绘制足球以保持可见。"""
    if burst.side == 1:
        bar, x, top = e.bar2, e.bar2+e.barr2, e.gh2
    else:
        bar, x, top = e.bar1, e.bar1-e.barr1, e.gh1
    bottom = e.ground_at(bar)
    y = min(bottom,max(top,burst.origin[1]))
    layer = pygame.Surface((158,round(bottom-top)+76),pygame.SRCALPHA)
    grow = 1-(1-min(1,age/.22))**3
    upper = round(66+(y-top)*(1-grow))
    lower = round(66+y-top+(bottom-y)*grow)
    for width, color, alpha in ((16,art.MINT,52),(8,art.MINT,135),(3,art.WHITE,255)):
        pygame.draw.line(layer,(*color,alpha),(79,upper),(79,lower),width)
    pygame.draw.circle(layer,art.MINT,(79,round(66+y-top)),6)
    pygame.draw.circle(layer,art.WHITE,(79,round(66+y-top)),3)
    if age>.035:
        cy = round(32 + 13*(1-min(1,age/.22))**2)
        art.panel(layer,(23,cy-19,112,38),art.MINT,10)
        art.label(layer,"GOAL",(79,cy),round(26+4*math.sin(grow*math.pi)),art.GOLD,94)
    layer.set_alpha(round(255*min(1,max(0,(1-age)/.21))))
    scene.blit(layer,(round(x)-79,round(top)-66))
    burst.draw(scene,age)


def _jpeg(size, pixels):
    # Pygame 只在主线程操作。工作线程收到的是独立的字节快照。
    buf = BytesIO()
    Image.frombytes("RGB",size,pixels).save(buf, "JPEG", quality=84)
    return buf.getvalue()


class _Tape:
    """同一局共用一份临时文件。末尾未成球的片段可回收，已进球部分只读。"""
    def __init__(self, file):
        self.file = file
        self.lock = Lock()
        self.saved = 0

    def append(self, jpeg):
        with self.lock:
            start = self.file.tell()
            self.file.write(jpeg)
            return start

    def commit(self):
        with self.lock:
            self.file.flush()
            self.saved = self.file.tell()

    def discard(self):
        with self.lock:
            if self.file.tell() > self.saved:
                self.file.seek(self.saved)
                self.file.truncate()

    def read(self, offset, length):
        # 导出可与下一球的录制并行，读取后还原末尾写指针。
        with self.lock:
            end = self.file.tell()
            try:
                self.file.seek(offset)
                return self.file.read(length)
            finally:
                self.file.seek(end)


class Recorder:
    def __init__(self):
        self.samples = deque()
        self.tape = None
        self.clear()

    def clear(self):
        self.samples.clear()
        self.due = self.last = None
        self.now = 0.0
        self.pre = self.clip = None
        self.touch(None)

    def tick(self, stamp):
        # 使用实际可操作时间。暂停不占片长，场内点球停表时仍能拍到助跑和起脚。
        if stamp is not None and self.last is not None:
            self.now += max(0,stamp-self.last)
        self.last = stamp

    def touch(self, when):
        """只在新的有效触球时重置锚点。碰墙、碰障碍和反弹都延续原片段。"""
        if self.tape is not None:
            try:
                self.tape.discard()
            except OSError:
                self.tape = None
        self.anchor = when
        self.flight = None

    def _take(self, pitch, now, force=False):
        if not force and self.due is not None and now+1e-7 < self.due:
            return
        # 只允许两帧原始画面排队。触球、过线和末帧一定保留。
        if len(self.samples)>=2 and not self.samples[-2][1].done():
            if not force:
                return
            self.samples[-2][1].result()
        self.due = now+1/SAMPLE_RATE if force or self.due is None else max(now,self.due+1/SAMPLE_RATE)
        frame = _encoder.submit(_jpeg,pitch.get_size(),pygame.image.tobytes(pitch,"RGB"))
        self.samples.append((now,frame))

    def _new_clip(self, size):
        if self.tape is None:
            self.tape = _Tape(TemporaryFile())
        return Clip(size,self.tape)

    def sample(self, pitch, now):
        # 内存中只需保留最近一秒。飞行再长也能从触球前半秒开始，旧 JPEG 逐帧转入临时文件。
        if self.samples and now==self.samples[-1][0]:
            return
        while self.samples and self.samples[0][0] < now-FALLBACK:
            when, frame = self.samples.popleft()
            if self.anchor is not None and when+1e-7>=self.anchor-LEAD:
                try:
                    if self.flight is None:
                        self.flight = self._new_clip(pitch.get_size())
                    self.flight.append(when,frame)
                except OSError:
                    # 临时盘不可写时仍提供最近一秒，不用内存缓存无限长的飞行。
                    self.touch(None)
        self._take(pitch,now,force=self.anchor==now)

    def goal(self, pitch, now):
        # 无人触球直接进门时沿用过线前一秒。前一球的录像不会进入这一球。
        start = self.anchor-LEAD if self.anchor is not None else now-FALLBACK
        self.pre = [(when,frame) for when,frame in self.samples if start-1e-7<=when<now]
        self.samples.clear()
        self.due = None
        try:
            self.clip = self.flight or self._new_clip(pitch.get_size())
        except OSError:
            self.clip = Clip(pitch.get_size(),_Tape(BytesIO()))
        self.clip.start = start
        self.clip.goal = now
        self._take(pitch,0,force=True)
        return self.clip

    def after(self, pitch, elapsed, *, catch_up=False):
        # 过线后用进球动画的相对时间，比赛停表也能正常录像。
        self._take(pitch,min(elapsed,AFTER),force=catch_up or elapsed>=AFTER)
        if elapsed>=AFTER:
            tail = [(self.clip.goal+age,frame) for age,frame in self.samples]
            self.clip.finish(self.pre,tail)
            self.clear()


class Clip:
    # 导出始终使用采样帧率，赛中观看的速度不影响保存文件。
    fps = SAMPLE_RATE

    def __init__(self, size, tape):
        self.size = size
        self.job = None
        self.tape = tape
        self.offsets = array("Q")
        self.times = array("d")

    def append(self, when, frame):
        self.offsets.append(self.tape.append(frame.result()))
        self.times.append(when)

    def finish(self, pre, tail):
        try:
            self._store(pre,tail)
        except OSError:
            self.tape = _Tape(BytesIO())
            self.offsets = array("Q")
            self.times = array("d")
            self.start = max(self.start,self.goal-FALLBACK)
            self._store(pre,tail)

    def _store(self, pre, tail):
        for when,frame in pre:
            self.append(when,frame)
        crossing = len(self.times)
        for when,frame in tail:
            self.append(when,frame)
        self.tape.commit()
        self.offsets.append(self.tape.saved)
        # 按实际时间戳重采样，越线前后分开，避免低帧率时提前出现 GOAL。
        self.goal_frame = round((self.goal-self.start)*SAMPLE_RATE)
        self.sequence = array("I")
        for i in range(self.goal_frame+POST_FRAMES):
            if i<self.goal_frame:
                at = self.start + i/SAMPLE_RATE
                lo,hi = 0,max(1,crossing)
            else:
                at = self.goal + (i-self.goal_frame)/SAMPLE_RATE
                lo,hi = crossing,len(self.times)
            j = min(hi-1,bisect_left(self.times,at,lo,hi))
            if j>lo and at-self.times[j-1]<self.times[j]-at:
                j -= 1
            self.sequence.append(j)
        self.sequence[-1] = len(self.times)-1
        del self.times

    def read(self, index):
        start = self.offsets[index]
        return self.tape.read(start, self.offsets[index+1]-start)

    def frames(self):
        for index in self.sequence:
            yield self.read(index)

    def export(self):
        if not self.job or self.job.done():
            self.job = _exports.submit(GoalVideo.export, self)

    def status(self):
        if not self.job:
            return None
        if not self.job.done():
            return tr("Exporting…")
        return tr("Export failed") if self.job.exception() else tr("Saved to Replays").replace("Replays", GoalVideo.REPLAY_FOLDER)


class Player:
    def __init__(self, clip, *, slow=False):
        self.clip = clip
        self.fps = clip.fps//2 if slow else clip.fps
        self.count = len(clip.sequence)
        self.duration = self.count*1000//self.fps
        self.speed = "0.5×" if slow else "1×"
        self.last = self.image = None

    def draw(self, pitch, rect, elapsed, small=False):
        index = min(self.count-1,elapsed*self.fps//1000)
        number = self.clip.sequence[index]
        # 将操作栏留在画面外，避免挡住球员、球门或比分。预览只替换上方的小记分牌。
        frame = rect if small else self.clip_rect(rect)
        if number != self.last or self.image.get_size() != frame.size:
            image = pygame.image.load(BytesIO(self.clip.read(number)), "goal.jpg")
            if image.get_size() != frame.size:
                image = pygame.transform.smoothscale(image,frame.size)
            self.image, self.last = image, number
        pitch.fill(art.NAVY, rect)
        pitch.blit(self.image,frame)
        progress = round(frame.width*(index+1)/self.count)
        pygame.draw.rect(pitch,art.MINT,(frame.x,frame.bottom-4,progress,4))
        note = self.clip.status()
        title = tr("Goal replay")+"  "+self.speed
        if small:
            pitch.fill(art.NAVY,(rect.x,rect.y,rect.w,34))
            art.label(pitch,note or title,(rect.x+87,rect.y+16),16,art.GOLD,163)
            self.button = art.button(pitch,(rect.right-59,rect.y+16),(108,27),
                                     tr("Export video"),16,Display.mouse_pos(),art.MINT)
        else:
            art.label(pitch,title,(171,28),25,art.GOLD,246)
            self.button = art.button(pitch,(frame.right-79,28),(158,40),
                                     tr("Export video"),22,Display.mouse_pos(),art.MINT)
            if note:
                if self.clip.job.done() and not self.clip.job.exception():
                    note = GoalVideo.REPLAY_FOLDER + " / " + self.clip.job.result().name
                art.label(pitch,note,(504,28),18,art.WHITE,393)

    def clip_rect(self, rect):
        return pygame.Rect((0,0),self.clip.size).fit((rect.x,rect.y+56,rect.width,rect.height-56))


def show(pitch, clip, repeat=False):
    """赛中播一次，统计页放大后循环。只绘制录像，不推进物理或游戏事件。"""
    clock = pygame.time.Clock()
    player = Player(clip, slow=not repeat)
    elapsed = 0
    while True:
        player.draw(pitch,pitch.get_rect(),elapsed)
        finished = elapsed >= player.duration
        close = None
        if repeat:
            close = art.button(pitch,(778,28),(118,40),tr("Close"),22,Display.mouse_pos(),art.YELLOW)
        elif finished:
            # 末帧一直保留。确认按钮和导出按钮各自独立，避免一次点击同时结束并导出。
            art.button(pitch,(776,28),(126,40),tr("Continue"),21,Display.mouse_pos(),art.YELLOW)
            if not clip.status():
                art.label(pitch,tr("Click or press Enter to continue"),(502,28),20,art.WHITE,383)
        else:
            art.label(pitch,f'{elapsed/1000:.1f} / {player.duration/1000:.1f}"',(777,28),17,art.ICE,122)
        for event in Display.events():
            if event.type == pygame.QUIT:
                if Config.fixture:
                    pygame.event.post(event)
                    return
                pygame.quit()
                sys.exit()
            if event.type == pygame.KEYDOWN and not getattr(event,"repeat",False):
                if (repeat or finished) and event.key in (pygame.K_RETURN,pygame.K_KP_ENTER):
                    return
                if repeat and event.key == pygame.K_ESCAPE:
                    return
            if event.type == pygame.MOUSEBUTTONDOWN and event.button==1:
                pos = Display.canvas_pos(event.pos)
                if player.button.collidepoint(pos):
                    clip.export()
                elif (finished and pitch.get_rect().collidepoint(pos)) or (close and close.collidepoint(pos)):
                    return
        Display.present()
        elapsed += clock.tick(60)
        elapsed = elapsed % player.duration if repeat else min(elapsed,player.duration)


class Preview:
    """悬停后留出移向预览窗口的时间，点击画面可放大。"""
    rect = pygame.Rect(378, 4, 294, 210)

    def __init__(self):
        self.player = None
        self.last_hover = 0

    def draw(self, pitch, goal, mouse, *, over_shot=False):
        now = pygame.time.get_ticks()
        clip = getattr(goal,"clip",None)
        if clip is not None:
            if self.player is None or self.player.clip is not clip:
                self.player = Player(clip)
                self.start = now
            self.last_hover = now
        elif over_shot:
            self.player = None
        if not self.player:
            return
        if self.rect.collidepoint(mouse):
            self.last_hover = now
        elif now - self.last_hover > 1400:
            self.player = None
            return
        art.panel(pitch,self.rect.inflate(6,6),art.MINT,4)
        self.player.draw(pitch,self.rect,(now-self.start)%self.player.duration,small=True)

    def click(self, pitch, pos):
        if not self.player or not self.rect.collidepoint(pos):
            return False
        if self.player.button.collidepoint(pos):
            self.player.clip.export()
        else:
            show(pitch,self.player.clip,repeat=True)
        return True
