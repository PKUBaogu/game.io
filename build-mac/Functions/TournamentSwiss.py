"""瑞士轮联赛阶段。一次抽出所有对手、主客场和轮次，不依赖中途成绩。"""
from math import gcd


def _round_robin(size):
    """不足九队时打单循环；奇数队加入一个空签，轮到空签时休息。"""
    wheel = list(range(size))
    if size % 2:
        wheel.insert(0, None)
    days = []
    for turn in range(len(wheel)-1):
        games = []
        for i in range(len(wheel)//2):
            a, b = wheel[i], wheel[-i-1]
            if a is not None:
                games.append((b, a) if (i or turn) % 2 else (a, b))
        days.append(games)
        wheel.insert(1, wheel.pop())
    return days


def _four_days(size, odd, even):
    """在偶数个签位上，把顺时针跨 odd、even 格的所有比赛排进四个比赛日。"""
    days = [[], [], [], []]
    # 奇数步将偶签和奇签配成对。以奇签为主队的比赛单独占一天。
    for x in range(1, size, 2):
        days[3].append((x, (x+odd) % size))
    # 偶数步形成若干个环。每个偶签环平移 odd 格，就得到配套的奇签环。
    # 环上相邻的比赛交替排在两天，环长为奇数时把最后一场排到第三天。
    count = gcd(size, even)
    length = size // count
    colors = [i % 2 for i in range(length)]
    if length % 2:
        colors[-1] = 2
    for root in range(0, count, 2):
        for i, day in enumerate(colors):
            a = (root+i*even) % size
            b = (a+odd) % size
            days[day].append((a, (a+even) % size))
            days[day].append((b, (b+even) % size))
            # 两环对应签位有相同的空闲日，在该日安排两签之间的比赛。
            free = 3 - colors[i-1] - day
            days[free].append((a, b))
    return days


def _rebalance(full, light):
    """两个比赛日的对阵只会组成交替路径或环。互换一条路径，让少赛日多一场。"""
    graph = {}
    for a, b in full + light:
        graph.setdefault(a, []).append(b)
        graph.setdefault(b, []).append(a)
    while graph:
        start = next(iter(graph))
        group, todo = {start}, [start]
        while todo:
            for other in graph.pop(todo.pop()):
                if other not in group:
                    group.add(other)
                    todo.append(other)
        # full 场次更多，必定有一条路径在 full 比在 light 多一场。
        give = [m for m in full if m[0] in group]
        take = [m for m in light if m[0] in group]
        if len(give) > len(take):
            full[:] = [m for m in full if m[0] not in group] + take
            light[:] = [m for m in light if m[0] not in group] + give
            return
    raise AssertionError("Unbalanced matchdays")


def games_per_team(size):
    """每队最多八场，取严格少于队数的最大可用偶数。"""
    return min(8, (size-1)//2*2)


def _schedule(size, balanced):
    if size < 9:
        days = _round_robin(size)
        if not balanced or size%2:
            return days
        # 偶数队删去一整轮，令略过的对手在圆环上正好相对。
        # 其余每对签位都由顺时针距离较短的一方主场，主客严格对半。
        omitted = days.pop()
        ring = [a for a,b in omitted] + [b for a,b in omitted]
        pos = {seat:i for i,seat in enumerate(ring)}
        return [[(a,b) if (pos[b]-pos[a])%size < size//2 else (b,a)
                 for a,b in day] for day in days]
    # 每队主场迎战顺时针的四个邻队，客场挑战逆时针的四个邻队。
    slots = size + size % 2
    days = _four_days(slots, 1, 2) + _four_days(slots, 3, 4)
    if slots != size:
        # 移除末尾的空签后，跨过空签的四个新邻队配对正好构成第九轮。
        days = [[m for m in day if size not in m] for day in days]
        days.append([(size-4+i, i) for i in range(4)])
        while len(max(days, key=len)) > len(days[-1])+1:
            _rebalance(max(days, key=len), days[-1])
    return days


def _mix_opponents(days, pot_of, rng):
    """在同一轮交换同档对手，打散相邻签位的固定组合，保持每队的分档和主客配额。"""
    faced = {tuple(sorted(pair)) for day in days for pair in day}
    for games in days:
        rng.shuffle(games)
        for i, (a,b) in enumerate(games):
            for j in range(i+1, len(games)):
                c, d = games[j]
                if pot_of[a] != pot_of[c] or pot_of[b] != pot_of[d]:
                    continue
                ad, cb = tuple(sorted((a,d))), tuple(sorted((c,b)))
                if ad in faced or cb in faced:
                    continue
                faced.remove(tuple(sorted((a,b))))
                faced.remove(tuple(sorted((c,d))))
                faced.update((ad, cb))
                games[i], games[j] = (a,d), (c,b)
                break


def draw(teams, rng, *, balanced=True):
    """返回按实力排序的各档和完整赛程。每场元组第一支为主队，轮空队不列入该轮。"""
    ranking = list(teams)
    size = len(ranking)
    if not 3 <= size <= 36 or len(set(ranking)) != size:
        raise ValueError('A Swiss draw requires 3 to 36 different teams')
    rng.shuffle(ranking)
    ranking.sort(key=lambda team: 5 if team.human else team.level, reverse=True)
    # 按实力切档，同档独立摇号。按 1、2、3、4 档循环落座使四个邻队来自不同档。
    # 不能均分时把余数从第一档起各加一队，只有首尾接缝处会少遇或多遇一支同档对手。
    count = min(size, 4)
    width, extra = divmod(size, count)
    pots, start = [], 0
    for i in range(count):
        end = start + width + (i < extra)
        pot = ranking[start:end]
        rng.shuffle(pot)
        pots.append(pot)
        start = end

    return from_pots(pots, rng, balanced=balanced)


def from_pots(pots, rng, *, balanced=True):
    """保留已抽定的档位。欧冠只用这个步骤，玩家不再按最高档重排。"""
    size, count = sum(map(len, pots)), len(pots)
    seats = [pots[i % count][i // count] for i in range(size)]
    days = _schedule(size, balanced)
    if size < 9:
        # 小规模赛事随机分配圆环签位，未交手的对手也由抽签决定。
        rng.shuffle(seats)
    else:
        _mix_opponents(days, [i % count for i in range(size)], rng)
    rng.shuffle(days)
    for games in days:
        rng.shuffle(games)
    return pots, [[(seats[a], seats[b]) for a,b in games] for games in days]
