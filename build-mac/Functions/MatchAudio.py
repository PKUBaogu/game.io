"""按物理碰撞与实际控球队员驱动比赛音效。"""
import random
import pygame

from Functions import Config, Environment as e, GoalSound, Obstacles, MenuAudio


class Impacts:
    """记录一次画面更新中的首次碰撞，合并同一交界处的多个物理接触点。"""
    def __init__(self, space):
        self.ground = self.metal = self.body = 0
        self.next_bounce = self.next_post = 0
        for target in (e.SURFACE, Obstacles.BUMPER, e.GOAL_FRAME):
            space.add_collision_handler(10, target).post_solve = self._impact
        # 只测首次撞击的接近速度，触球与离球判定仍由 MatchArt 的 post_solve 负责。
        for part in (11,12,13,14):
            space.add_collision_handler(10, part).begin = self._body_contact

    def _body_contact(self, arbiter, space, data):
        ball, part = arbiter.shapes
        relative = ball.body.velocity - part.body.velocity
        self.body = max(self.body, relative.dot(arbiter.normal) * Config.pitch_scale)
        return True

    def _impact(self, arbiter, space, data):
        if not arbiter.is_first_contact:
            return
        ball, target = arbiter.shapes
        # 以法线方向的速度改变量控制音量。擦过、慢滚和静止支撑不发声。
        strength = abs(arbiter.total_impulse.dot(arbiter.normal)) * Config.pitch_scale / ball.body.mass
        tip = getattr(target, "goal_tip", None)
        # 圆形横梁和门顶三角形的场内尖端相切，正上方击中尖端时可能只报告多边形。
        if target.collision_type == e.GOAL_FRAME or (tip and any(
                p.point_b.get_dist_sqrd(tip) <= 1 for p in arbiter.contact_point_set.points)):
            self.metal = max(self.metal, strength)
        else:
            self.ground = max(self.ground, strength)

    def flush(self, now, playing, material=None):
        if playing:
            if self.metal >= 5:
                if now >= self.next_post:
                    GoalSound.post(self.metal)
                    self.next_post = now + .105
            elif self.ground >= 7 and now >= self.next_bounce:
                GoalSound.bounce(self.ground, material)
                self.next_bounce = now + .065
        self.ground = self.metal = self.body = 0


class ItemAudio:
    """重复拾取只刷新道具计时。暂停期间不累计喊声间隔，不叠放音乐。"""
    def __init__(self):
        self.moon = self.paused = False
        self.next_siu = self.voice = None

    def update(self, active, now, paused=False):
        moon = Config.music_enabled and (0,"Moonwalk") in active
        if self.moon != moon or (moon and self.paused != paused):
            MenuAudio.moonwalk(moon,paused)
            self.moon = moon
        if not Config.sfx_enabled or (0,"Streaker") not in active:
            if self.voice is not None and pygame.mixer.get_init():
                self.voice.stop()
            self.next_siu = self.voice = None
        elif not paused and (self.next_siu is None or now>=self.next_siu):
            self.voice = GoalSound.item("Streaker")
            self.next_siu = (self.next_siu if self.next_siu is not None else now) + 3
            if self.next_siu <= now:
                self.next_siu = now+3
        elif self.voice is not None and self.paused != paused and pygame.mixer.get_init():
            self.voice.pause() if paused else self.voice.unpause()
        self.paused = paused

    def stop(self):
        self.update((),0)


class Crowd:
    """球场底噪连续循环。控球按物理子步判定，避免两帧间离开后又回到原处。"""
    def __init__(self, home):
        self.home = home
        self.rng = random.Random()
        self.ambient = self.paused = False
        self.owner = self.candidate = self.steps = 0

    def start(self):
        self.ambient = MenuAudio.enter("Game")

    def pause(self, value):
        if self.ambient and self.paused != value:
            if value:
                pygame.mixer.music.pause()
                GoalSound.quiet_fans()
            else:
                pygame.mixer.music.unpause()
            self.paused = value

    def close(self):
        # 交给下一页继续使用：回合间、加时和统计都不重载看台音轨。
        self.stop()
        self.pause(False)
        self.ambient = False

    def stop(self):
        if self.owner:
            GoalSound.quiet_fans()
        self.owner = self.candidate = self.steps = 0

    def sample(self, ball, left, right):
        # 以球心为圆心。两人都在圈内时属于争抢，哪怕仅有一个物理子步也需重新计时。
        x, y = ball.body.position
        side = 0
        for i, player in ((1,left),(2,right)):
            px, py = player.body.position
            if (x-px)**2 + (y-py)**2 <= (100 * Config.pitch_zoom())**2:
                side = 0 if side else i
        if side != self.candidate:
            if self.owner:
                GoalSound.quiet_fans()
                self.owner = 0
            self.steps = 0
            self.candidate = side
        if side:
            self.steps += 1

    def update(self, substeps_per_second):
        if self.candidate and not self.owner and self.steps >= substeps_per_second:
            self.owner = self.candidate
            GoalSound.fans(self.owner, self.home, self.rng.choice(GoalSound.SUPPORT))
