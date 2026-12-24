"""汇总主客场统计。单回合快照始终使用本回合时间，且不含点球大战数据。"""
from Functions.MatchData import HeaderTime, PenaltyTime, ShotTime


def away_winner(earlier, home, score1, score2):
    """按原始 P1/P2 累计各自作客时的进球，含本回合。只在总比分相同时决胜。"""
    if not earlier or home not in (1, 2):
        return 0
    total = score1 - score2
    away = score1 if home == 2 else -score2
    for part in earlier:
        if part.home_player not in (1, 2):
            return 0
        total += part.score1 - part.score2
        away += part.score1 if part.home_player == 2 else -part.score2
    if total or not away:
        return 0
    return 1 if away > 0 else 2


def combine(target):
    periods = target.periods
    current = periods[-1]
    target.leg = current.leg
    target.players = current.players
    # 合计页标记最近一回合的主队，各回合快照保留各自的主队编号。
    target.home_player = getattr(current, "home_player", 0)
    # 不在合计图上用某一回合的顶棚遮住另一回合的轨迹。
    target.ceiling_drop = min(getattr(p, "ceiling_drop", 0) for p in periods)
    target.open_ceiling = any(getattr(p, "open_ceiling", False) for p in periods)
    target.col1, target.col2 = current.col1, current.col2
    if hasattr(current, "goal_scales"):
        target.goal_scales = current.goal_scales
    # 非对称布局在两回合射门图中方向不同，合计页悬停时再按该次射门还原。
    layouts = {(getattr(p, "obstacles", ()), getattr(p, "boards", ())) for p in periods}
    target.obstacles, target.boards = layouts.pop() if len(layouts) == 1 else ((), ())
    # 每回合的直方图和射门落点已统一朝向，汇总只需逐列累加并合并落点。
    for key in ("ball_bins", "p1_bins", "p2_bins"):
        rows = (getattr(p,key) for p in periods)
        setattr(target, key, [sum(column) for column in zip(*rows)])
    target.shots = [shot for p in periods for shot in p.shots]
    # 单回合、加时及其合计均不含随后进行的点球大战。
    target.penalty_shots = []
    target.other_goals = [goal for p in periods for goal in getattr(p,"other_goals",())]
    for player in ("1","2"):
        for metric in ("score","ballhalf","playerhalf","dist","jump","touch","att","hitbar"):
            name = metric+player
            setattr(target, name, sum(getattr(p,name) for p in periods))
        goals, times, icons = [], [], []
        elapsed = 0
        for p in periods:
            for t in getattr(p,"scorelist"+player):
                # 加上回合偏移后保留进球类型，供总览排序及悬停提示使用。
                when = elapsed + t
                if isinstance(t, (PenaltyTime, HeaderTime, ShotTime)):
                    when = type(t)(when)
                goals.append(when)
            times.extend(elapsed+t for t in getattr(p,"ict"+player))
            icons.extend(getattr(p,"ic"+player))
            elapsed += p.duration
        setattr(target,"scorelist"+player,goals)
        setattr(target,"headers"+player,sum(isinstance(t, HeaderTime) for t in goals))
        setattr(target,"ict"+player,times)
        setattr(target,"ic"+player,icons)
