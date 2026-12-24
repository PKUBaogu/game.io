"""只在比赛进行时采样。图表统一按 P1 守左门、P2 守右门记录。"""
from dataclasses import dataclass, replace

from Functions import Config as f, Environment as e, Slope


COLUMNS = 100


def _cell(value, extent, count):
    return max(0, min(count-1, int(value*count/extent)))


def center_x(player, foot):
    body, shoe = player.body, foot.body
    return (body.mass*body.position.x + shoe.mass*shoe.position.x) / (body.mass + shoe.mass)


class PenaltyTime(float):
    """保留事件时间的数值排序和坐标，同时标出场内点球进球。"""
    penalty = True


class ShotTime(float):
    """记录由普通射门打进的球，未归属射门的进球保留原始时间。"""
    shot = True


class HeaderTime(float):
    """头球得分也使用数值时间，用独立标志和射门、点球区分。"""
    header = True


@dataclass(frozen=True)
class PitchState:
    """记录球场在本次射门或过线时的状态。所有横坐标均已对齐到 P1 守左门。"""
    scales: tuple = (1.0, 1.0)
    slope: Slope.Ramp | None = None
    patches: tuple = ()
    streaker: tuple | None = None
    obstacles: tuple = ()
    boards: tuple = ()
    ceiling_drop: int = 0
    open_ceiling: bool = False
    zoom: float = 1.0

    @classmethod
    def current(cls, swapped, patches, streaker, obstacles=(), boards=(), ceiling_drop=0, open_ceiling=False):
        scales = (e.goal1scale, e.goal2scale)
        ramp = e.slope
        if swapped:
            scales = scales[::-1]
            if ramp:
                ramp = replace(ramp, side=3-ramp.side)

        def chart_x(x):
            return e.pitch_width-x if swapped else x

        zones = tuple(sorted((tag, chart_x(x)) for tag,x in patches.items()))
        body = None
        if streaker is not None:
            x,y = streaker.body.position
            body = (chart_x(x), y, streaker.radius)
        bumpers = tuple(sorted((chart_x(x),y,r) for x,y,r in obstacles))
        panels = tuple(sorted((chart_x(x1),y1,chart_x(x2),y2,r) for x1,y1,x2,y2,r in boards))
        return cls(scales, ramp, zones, body, bumpers, panels, 0 if open_ceiling else ceiling_drop,
                   open_ceiling, f.pitch_zoom())


@dataclass
class Shot:
    player: int
    x: int
    y: int
    time: float
    leg: int
    goal: float | None = None
    penalty: bool = False
    header: bool = False
    # 进球轨迹到门线，点球大战罚失轨迹到判定瞬间。坐标使用场地像素。
    path: tuple[tuple[float, float], ...] = ()
    pitch: PitchState | None = None
    own_goal: bool = False
    # 点球大战用轮次表示时序，与比赛内标有 (P) 的点球分开。
    shootout: bool = False
    clip: object = None

    @property
    def crossing(self):
        return self.path[-1] if self.goal is not None and self.path else None


@dataclass(frozen=True)
class OtherGoal:
    """没有记作射门或头球的进球只展示实际过线信息，不增加射门次数。"""
    player: int
    leg: int
    goal: float
    path: tuple
    # player 是得分方；乌龙球提示显示实际触球的球员。
    own_by: int | None = None
    origin: tuple | None = None
    header: bool = False
    pitch: PitchState | None = None
    clip: object = None


class Flight:
    """单次触球后的球心轨迹。进球时用实际门线截断，正式得分仍按整球入网判定。"""
    MAX_POINTS = 2048

    def __init__(self, origin, *, track=True):
        self.last = tuple(origin)
        self.points = [self.last] if track else []
        self.entry = None
        self.pitch = None
        self.spacing = 3

    def follow(self, point, pitch_now=None):
        x, y = point
        x0, y0 = self.last
        # 用相邻物理子步插值。擦过横梁、弹回场内再入网时取最后一次向门内穿越。
        if x0 < e.bar2 <= x or x0 > e.bar1 >= x or (
                self.entry is None and (x0 == e.bar2 < x or x0 == e.bar1 > x)):
            line = e.bar2 if x > x0 else e.bar1
            height = y0 + (y-y0) * (line-x0) / (x-x0)
            self.entry = line, height, len(self.points)
            if pitch_now:
                self.pitch = pitch_now()
        self.last = x, y
        if not self.points:
            return
        # 过线测试逐步进行。超长飞行只降低中间轨迹的密度，保留首点和过线点。
        px, py = self.points[-1]
        if (x-px)**2 + (y-py)**2 >= self.spacing**2:
            if len(self.points) >= self.MAX_POINTS:
                self.points = self.points[::2]
                self.spacing *= 2
                if self.entry:
                    line, height, stop = self.entry
                    self.entry = line, height, (stop+1)//2
            self.points.append(self.last)

    def finish(self, side, mirror, *, scored=True):
        if scored:
            line = e.bar2 if side == 1 else e.bar1
            if self.entry is None or self.entry[0] != line:
                return ()
            _, height, stop = self.entry
            points = self.points[:stop]
            points.append((line, height))
        else:
            # 罚失时保留所有反弹。最后一个物理子步可能不足采样间距，仍要补上判定位置。
            points = self.points.copy()
            if not points or points[-1] != self.last:
                points.append(self.last)
        if mirror:
            return tuple((e.pitch_width-x, y) for x,y in points)
        return tuple(points)


class MatchLog:
    def __init__(self, leg, previous=None, *, swapped_penalties=False, pitch_now=None, swap_ends=True):
        self.leg = leg
        self.pitch_now = pitch_now or (lambda: None)
        self.order = (2, 1) if swap_ends and (leg in (2, 3) or swapped_penalties) else (1, 2)
        self.ball = list(getattr(previous, "ball_bins", [0.0]*COLUMNS))
        self.players = [list(getattr(previous, key, [0.0]*COLUMNS)) for key in ("p1_bins","p2_bins")]
        self.shots = list(getattr(previous, "shots", []))
        self.penalty_shots = []
        self.other_goals = list(getattr(previous, "other_goals", []))
        self.clear_touch()
        self.elapsed = 0
        self.last_position = None
        self.ball_half = [getattr(previous, f"ballhalf{i}", 0) for i in (1,2)]
        self.player_half = [getattr(previous, f"playerhalf{i}", 0) for i in (1,2)]

    def _column(self, x):
        # 先按实际场宽分格，再沿中线镜像，门后和恰在分界线上的点也逐格对应。
        col = _cell(x, e.pitch_width, COLUMNS)
        return col if self.order[0] == 1 else COLUMNS - 1 - col

    def sample(self, seconds, x, left, right):
        # 用比赛时钟的差值做权重，避免高帧率区间在直方图里占比过大。
        self.last_position = x, left, right
        dt = max(0, seconds-self.elapsed)
        self.elapsed = seconds
        mid = e.pitch_width/2
        # 只转换图表的横坐标。半场时间按球员在场上实际的进攻方向统计。
        self.ball[self._column(x)] += dt
        self.ball_half[self.order[0 if x >= mid else 1]-1] += dt
        for side, pos in enumerate((left, right)):
            # 深坑离场期间，球员没有球场位置。
            if pos is None:
                continue
            i = self.order[side]-1
            self.players[i][self._column(pos)] += dt
            if (pos >= mid if side == 0 else pos <= mid):
                self.player_half[i] += dt

    def finish_period(self, seconds):
        if self.last_position is not None:
            self.sample(seconds, *self.last_position)
        self.restart(seconds)

    def clear_touch(self):
        self.last_side = None
        self.pending = None
        self.last_header = None
        self.flight = None
        self.before_line = None

    def restart(self, seconds):
        self.clear_touch()
        self.last_position = None
        self.elapsed = seconds

    def _point(self, side, point, seconds, **flags):
        x, y = point
        return Shot(self.order[side-1], self._column(x),
                    _cell(y,e.ground,50), seconds, self.leg, **flags)

    def follow(self, point):
        if self.flight is None:
            # 没有球员触球时，只检测过线，避免凭空添加射门或轨迹。
            self.flight = Flight(point, track=False)
        else:
            self.flight.follow(point, self.pitch_now)

    def _start_flight(self, point):
        # 球心过线到整球入网之间仍可能碰到球员。保留过线前的路径，
        # 不从门后那次触球倒画一条线。若弹出再入网则采用新的过线记录。
        if e.bar1 < point[0] < e.bar2:
            self.before_line = None
        elif self.flight is not None:
            self.flight.follow(point, self.pitch_now)
            if self.flight.entry:
                self.before_line = self.flight
        self.flight = Flight(point)

    def shoot(self, side, point, seconds, *, penalty=False, flight=None):
        self.last_side = side
        if flight is None:
            self._start_flight(point)
        else:
            self.flight = flight
            self.before_line = None
        self.last_header = None
        self.pending = self._point(side, point, seconds, penalty=penalty, pitch=self.pitch_now())
        self.shots.append(self.pending)

    def record_kick(self, side, origin, number, scored, flight, clip=None):
        """点球大战每罚结算一次。轮次从 1 开始，不写入常规比赛的射门、进球和位置。"""
        shot = self._point(side, origin, number, shootout=True, pitch=flight.pitch or self.pitch_now())
        # 结算时球还未因犯规归位，动画期间的移动不进入快照。
        shot.path = flight.finish(side, self.order[0] == 2, scored=scored)
        if scored:
            shot.goal = number
            shot.clip = clip
        self.penalty_shots.append(shot)

    def deflect(self, side, point):
        # 禁射状态下的碰球不算射门，但仍然可能造成乌龙。
        self._start_flight(point)
        self.last_side = side
        self.pending = self.last_header = None

    def header(self, side, point, seconds):
        # 未按射门键触球，只有得分才进入射门图。
        self.deflect(side, point)
        self.last_header = side, point, seconds

    def goal(self, side, seconds, clip=None):
        scored = self.pending
        mirror = self.order[0] == 2
        flight = self.flight
        path = flight.finish(side, mirror) if flight else ()
        if not path and self.before_line is not None:
            flight = self.before_line
            path = flight.finish(side, mirror)
        # 若第一帧已经过线，只标记实际记录到的最后球心，仍可在统计图找到录像。
        if not path and clip is not None and self.flight is not None:
            x, y = self.flight.last
            path = ((e.pitch_width-x if mirror else x, y),)
        pitch = (flight.pitch if flight else None) or self.pitch_now()
        beneficiary = self.order[side-1]
        if self.last_header and self.last_header[0] == side:
            scored = self._point(*self.last_header, header=True)
            self.shots.append(scored)

        if scored is not None and scored.player == beneficiary:
            scored.goal = seconds
            scored.path = path
            scored.pitch = pitch
            scored.clip = clip
        else:
            # 以实际的最后触球归属判断。无触球的进球、门将扑救后的点球不误标。
            own_by = self.order[self.last_side-1] if self.last_side and self.last_side != side else None
            if path or own_by or clip is not None:
                origin = None
                if own_by and self.flight.points:
                    x, y = self.flight.points[0]
                    origin = self._column(x), _cell(y,e.ground,50)
                    if scored:
                        scored.own_goal = True
                self.other_goals.append(OtherGoal(beneficiary, self.leg, seconds, path, own_by, origin,
                                                  bool(self.last_header), pitch, clip))
            scored = None
        self.clear_touch()
        self.last_position = None
        return scored

    def capture(self, target):
        target.leg = self.leg
        target.ballhalf1, target.ballhalf2 = self.ball_half
        target.playerhalf1, target.playerhalf2 = self.player_half
        target.ball_bins = self.ball.copy()
        target.p1_bins, target.p2_bins = (bins.copy() for bins in self.players)
        target.shots = [replace(shot) for shot in self.shots]
        target.penalty_shots = [replace(shot) for shot in self.penalty_shots]
        target.other_goals = self.other_goals.copy()
        target.headers1, target.headers2 = (
            sum(s.header and s.player == player for s in target.shots) for player in (1,2))
