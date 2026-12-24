"""电脑只输出方向、射门和起跳。坐标以本方在左、进攻向右为准。"""
from collections import deque
from math import sqrt
from random import uniform, choice
from typing import NamedTuple

from Functions import Config, Environment


class Plan(NamedTuple):
    style: str
    line: int        # 无球时的防线，在本方门线外的距离
    lead: float      # 预判时间上限，单位为物理时间
    margin: int      # 用头的哪个部位迎球
    rise: float      # 到达迎球点前多久起跳
    reach: int       # 起跳时允许的横向偏差
    brake: float     # 接近目标时提前减速
    range: int       # 脚前多远开始摆腿
    cover: int = 0   # 对方高球越顶时回防的提前量
    recover: bool = False   # 门楣上收脚撤回
    loose: bool = False     # 主动接近无人带动的地滚球
    block: float = 0.       # 提前封堵平射和快速下落的球
    chase: int = 0          # 二点球前压幅度
    early: float = 0.       # 提前截住来球的时间


WORDS = {
    'press': ('强压', 'Press'),
    'air': ('争顶', 'Aerial'),
    'break': ('反击', 'Counter'),
    'sweep': ('拦截', 'Sweep'),
    'strike': ('劲射', 'Striker'),
}
# 对应 Benchmark/Results/selected.json。直接打包在游戏里，运行时无需测试目录。
PLANS = (
    Plan('sweep', 170, 1.49, 31, 1.35, 86, 0.72, 64, 12, True, True, 1.38, 30, 1.1),
    Plan('air', 260, 1.32, 25, 1.82, 150, 0.64, 72, 0, True, True, 0.72, 56, 0.38),
    Plan('break', 59, 1.49, 19, 1.74, 135, 0.56, 100, 12, True, True, 1.38, 62, 1.1),
    Plan('press', 340, 1.77, 45, 1.81, 159, 0.74, 78, 47, True, True, 0.54, 32, 0.05),
    Plan('strike', 240, 1.55, 36, 1.82, 172, 0.53, 139, 28, True, True, 1.32, 56, 0.95),
)
LABELS = tuple(WORDS[p.style] for p in PLANS)
STILL = (False, False, False, False)


class Bot:
    def __init__(self, index):
        self.plan = index if isinstance(index, Plan) else PLANS[index - 1]
        self.reset()

    def reset(self):
        self.hold = 0
        self.command = STILL
        self.penalty = None
        self.stalled = 0

    def decide(self, side, ball, player, opponent, foot, stats, gravity, penalty):
        if self.plan.recover and not penalty:
            # 身体压到横梁、脚还挂在下方时，松开跳跃和射门，回到场内。
            x, y = player.body.position
            z = Config.pitch_zoom()
            if x > Environment.bar2-55*z and y < Environment.gh2+26*z:
                self.hold = 0
                return True, False, False, False
            if x < Environment.bar1+55*z and y < Environment.gh1+26*z:
                self.hold = 0
                return False, True, False, False
        # 普通跑位以 30 Hz 观察，两个决策之间保持按键。点球逐步响应。
        if not penalty and self.hold:
            self.hold -= 1
            return self.command
        sign = 1 if side == 1 else -1
        width = Environment.pitch_width
        zoom = Config.pitch_zoom()
        x, y = player.body.position
        ax, ay = ball.body.position
        vx, vy = ball.body.velocity
        speed = player.body.velocity.x * sign
        dx, vx = (ax-x) * sign, vx * sign
        if penalty:
            self.hold = 0
            return self._penalty(sign, dx/zoom, (ay-y)/zoom, vx/zoom, vy/zoom,
                                 (opponent.body.position.x - x)*sign/zoom, penalty)
        cfg = self.plan
        line = Environment.bar1
        pos = x if sign == 1 else width-x
        bx = pos+dx
        ox = pos+(opponent.body.position.x-x)*sign
        g = max(1., gravity)
        radius = player.radius
        ground = Environment.ground_at(x)
        top = ground-radius - min(160*zoom, stats.jump**2/(2*g))
        # 求球下降到头球高度的时刻。面对平射时改用球到身前的时间。
        h = top - (radius+ball.radius)*.68
        disc = vy*vy + 2*g*(h-ay)
        eta = max(0., (sqrt(disc)-vy)/g) if disc > 0 else 0.
        low = ay > ground-radius*2-ball.radius and vy > -52*zoom
        horizon = min(cfg.lead, max(.14, eta))
        if vx < -28*zoom and dx > 0:
            horizon = min(horizon, dx/-vx)
        landing = bx + vx*horizon
        guard = line + cfg.line*zoom
        # 反弹到本方身后的球优先回追；其余场面由各打法决定压上的深度。
        target = landing - (radius+ball.radius)*cfg.margin/51
        if low:
            target = bx + min(.32, horizon)*vx + 12*zoom
        if cfg.style == 'press':
            # 趁对方控球贴身封堵，争夺落点和被挡回的第二脚球。
            if vx > -55*zoom and dx > -radius:
                push = cfg.chase*zoom
                if ox > pos and abs(bx-ox) < 155*zoom:
                    target = max(target, min(ox+push, bx+push))
                elif vx > -12*zoom or low:
                    target = max(target, bx+push*.55)
        elif cfg.style == 'strike':
            # 追上低球及反弹球，在身前留出摆腿空间。
            if low and dx > 0:
                target = bx + min(.42, horizon)*vx + cfg.chase*zoom
            elif ay > ground-155*zoom and vy>0 and dx>0:
                target = max(target, bx+vx*.18-radius)
        elif cfg.style == 'break':
            # 远端让出控球，等对手推进或球速变慢才迎前截击。
            if bx+min(0.,vx)*cfg.early > guard+225*zoom and ox < bx+155*zoom and vx < 38*zoom:
                target = min(target, guard+max(0., (bx-width/2)*.2))
        elif cfg.style == 'sweep':
            if bx+min(0.,vx)*cfg.early > width/2 and vx < 36*zoom:
                target = min(target, guard)
        elif cfg.style == 'air' and cfg.chase and vx > 35*zoom and dx>0:
            target += cfg.chase*zoom
        # 例如对手原地不动，球在远端停下。连续半秒没有明显位移时打破等待。
        if cfg.loose:
            self.stalled = self.stalled+1 if low and abs(vx)+abs(vy)<12*zoom else 0
            if self.stalled >= 15:
                target = bx+12*zoom
        if cfg.early and -stats.vmax < vx < -12*zoom and dx>0 and low:
            target -= min(dx, -vx*cfg.early*.5)
        if dx < -radius or (vx < -stats.vmax and landing < pos):
            target = min(target, bx-80*zoom)
        if cfg.cover and vx < -25*zoom and not low:
            # 球从头顶越过时先退向落点后侧，避免在上升段追着球跑。
            if eta > .4 and bx + vx*eta < pos+cfg.cover*zoom:
                target = min(target, bx + vx*eta - cfg.cover*zoom)
        target = min(width-line+4*zoom, max(line-6*zoom, target))
        acceleration = stats.acc*Config.input_rate*Config.dt**-1/120
        stopping = speed * abs(speed) * cfg.brake / max(1., 2*acceleration)
        error = target-pos-stopping
        movement = (1 if error > 5*zoom else -1 if error < -5*zoom else 0) * sign
        # 判断起跳后的拦截范围，避免球已经贴地时从它上方跃过。
        jump = False
        if not low:
            intercept = max(.12, min(eta, cfg.rise))
            if vx < -25*zoom and dx > 0:
                intercept = min(intercept, dx/-vx)
            gap = dx + vx*intercept
            reach = cfg.reach*zoom + stats.vmax*intercept*.82
            arrival = ay + vy*intercept + .5*g*intercept**2
            jump = (-radius < gap < reach and eta <= cfg.rise
                    and arrival > top - 95*zoom and arrival < ground-1.65*radius)
        if cfg.block and vx < -55*zoom and dx > radius:
            # 用相对速度求球到达身前的时刻。若站立就能挡下，保持在地面。
            meet = (dx-radius*.7)/max(-vx*.55, speed-vx)
            if meet < cfg.block:
                arrival = ay + vy*meet + .5*g*meet*meet
                if arrival > ground-radius*1.75:
                    jump = False
                elif arrival >= y-stats.jump*meet+g*meet*meet*.5-radius-ball.radius:
                    jump = True
        if abs(ox-pos) < radius*2+16*zoom and dx < -radius and ox < pos:
            jump = True
        shoot = (-8*zoom < dx < cfg.range*zoom + radius-36*zoom
                 and -28*zoom < ay-y < radius+ball.radius+16*zoom)
        if cfg.style == 'strike':
            # 近身凌空、落地前和反弹后都尝试起脚，射门力量与键盘玩家相同。
            shoot = (-radius-ball.radius < dx < cfg.range*zoom+radius-36*zoom
                     and -radius-ball.radius-30*zoom < ay-y < radius+ball.radius+30*zoom)
        self.hold = 3
        self.command = movement < 0, movement > 0, shoot, jump
        return self.command

    def _penalty(self, sign, dx, dy, vx, vy, distance, role):
        if self.penalty is None:
            self.penalty = (uniform(55, 100), choice((0, 56, 95, 125, 160)))
        kick, dive = self.penalty
        if role == 1:
            return sign < 0, sign > 0, dx < kick, False
        if role == 2:
            return False, False, False, distance-dx < dive
        if role == 3:
            return sign > 0, sign < 0, False, False
        return sign < 0, sign > 0, dx < 95, dy < -10 or vy < -35


class TournamentBot(Bot):
    """沿用抽中的打法，各档在同一物理步上模拟不同的反应时间。"""

    def __init__(self, index, level):
        self.level = level
        super().__init__(index)

    def reset(self):
        super().reset()
        # 每秒 120 个输入步。重新开球不能沿用上一次射门的按键。
        self.pending = deque([STILL] * (78, 38, 22, 9, 0)[self.level-1])

    def decide(self, side, ball, player, opponent, foot, stats, gravity, penalty):
        keys = super().decide(side, ball, player, opponent, foot, stats, gravity, penalty)
        # 场内点球与点球大战要求触球后立即收脚，不能延迟整组指令。
        if penalty or not self.pending:
            return keys
        self.pending.append(keys)
        return self.pending.popleft()

    def _penalty(self, sign, dx, dy, vx, vy, distance, role):
        if self.penalty is None:
            # 每轮独立决定起脚距离与门将起跳距离。高档更少提前起跳。
            kick = (uniform(42, 135), uniform(48, 115), uniform(55, 100),
                    choice((60, 64, 79, 98)), choice((58, 60, 64, 96)))[self.level-1]
            dives = ((0, 0, 34, 170, 195), (0, 42, 78, 145, 174),
                     (0, 56, 95, 125, 160), (0, 65, 90, 120), (0, 68, 76, 98))
            self.penalty = kick, choice(dives[self.level-1])
        return super()._penalty(sign, dx, dy, vx, vy, distance, role)

