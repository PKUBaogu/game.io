"""种子队抽签。只重排参赛队，不修改球队强度、主客场或晋级方向。"""
from itertools import permutations


def _strength(team):
    return 5 if team.human else team.level


def representatives(pools, rng, player_seeded=True):
    """真人可退出种子池。剩余候选中同档随机，只标记原始签位的种子。"""
    selected = set()
    for pool in pools:
        players = [team for team in pool if team.human]
        if players and player_seeded:
            selected.update(players)
        else:
            bots = [t for t in pool if not t.human]
            if bots:
                strongest = max(t.level for t in bots)
                selected.add(rng.choice([t for t in bots if t.level == strongest]))
    return frozenset(selected)


def bracket_seeds(matches, rng, player_seeded=True):
    """首轮签表分成半区或四分区。轮空不算队伍，种子标记在以后各轮保留。"""
    size = sum(1 if m.bye else 2 for m in matches)
    width = max(1, len(matches) // (2 if size <= 6 else 4))
    regions = [[team for m in matches[i:i+width] for team in (m.a, m.b) if team]
               for i in range(0, len(matches), width)]
    return representatives(regions, rng, player_seeded)


def _unseeded_draw(teams, protected, rng):
    """保留首档电脑的位置，再将真人随机插入其余签位，不给予额外轮空优先权。"""
    pool = list(teams)
    rng.shuffle(pool)
    bots = sorted((t for t in pool if not t.human), key=lambda t: -t.level)
    for t in pool:
        if t.human:
            bots.insert(rng.randint(min(protected, len(bots)), len(bots)), t)
    return bots


def _seed_order(teams, rng):
    # 同档随机排序。满档电脑与真人各自连续发签，随机决定哪一批先发。
    # 例如四个满档电脑加两名真人，四区各有一个满档电脑，真人分处不同半区。
    draw = list(teams)
    rng.shuffle(draw)
    first = bool(rng.randrange(2))
    draw.sort(key=lambda t: (-_strength(t), bool(t.human) != first))
    return draw


def _deal(teams, sizes, rng):
    """把相邻的两支种子分别发到两侧，再递归分配到各四分区、各对阵或各组。"""
    if len(sizes) == 1:
        # 组内的初始签位也用于完全同分时排序，不能按强度固定。
        rng.shuffle(teams)
        return teams
    mid = len(sizes) // 2
    upper, lower = teams[::2], teams[1::2]
    if rng.randrange(2):
        upper, lower = lower, upper
    # 6/12 队首轮，同一分区的一场轮空、一场正常踢。
    # 前两支种子分开后，第三支放入未轮空的那场。
    target = sum(sizes[:mid])
    if len(upper) > target:
        lower.append(upper.pop())
    elif len(upper) < target:
        upper.append(lower.pop())
    return _deal(upper, sizes[:mid], rng) + _deal(lower, sizes[mid:], rng)


def cup_pool(teams, byes, rng, player_seeded=True):
    """仅供杯赛首轮。byes 为已抽到轮空的比赛序号，下标从 0 开始。"""
    count = (len(teams) + len(byes)) // 2
    sizes = [1 if i in byes else 2 for i in range(count)]
    pool = _seed_order(teams, rng) if player_seeded else _unseeded_draw(teams, min(count,4), rng)
    return _deal(pool, sizes, rng)


def group_pool(teams, width, rng):
    """返回可按 width 顺序切分的小组名单。"""
    return _deal(_seed_order(teams, rng), [width] * (len(teams) // width), rng)


def split_groups(teams, sizes, seeded, rng, player_seeded=True):
    """每档从高到低轮流落入各组。人数不等时先填满小组的共同名额。"""
    if not seeded:
        it = iter(teams)
        return [[next(it) for _ in range(n)] for n in sizes]
    if player_seeded and len(set(sizes)) == 1 and (len(sizes) & (len(sizes)-1)) == 0:
        ordered = group_pool(teams, sizes[0], rng)
        return [ordered[i:i+sizes[0]] for i in range(0, len(teams), sizes[0])]
    buckets = [[] for _ in sizes]
    if player_seeded:
        pool = _seed_order(teams, rng)
        pool.sort(key=lambda t: not t.human)
    else:
        pool = _unseeded_draw(teams, len(sizes), rng)
    order = list(range(len(sizes)))
    rng.shuffle(order)
    for row in range(max(sizes)):
        for i in order:
            if sizes[i] > row:
                buckets[i].append(pool.pop(0))
    for group in buckets:
        rng.shuffle(group)
    return buckets


def _spread(entries):
    """按排位从两侧、四分区到八分区交错落位。相邻签位在下一轮相遇。"""
    order = [0]
    while len(order) < len(entries):
        last = 2*len(order)-1
        order = [n for i in order for n in (i, last-i)]
    return [entries[i] for i in order]


def shuffle_regions(games, rng):
    """从每一对相邻签位到上下半区，逐层随机交换整块签位。

    保持每组对手、轮空资格和种子间隔。只在淘汰赛开始前执行一次，
    之后始终按签表顺序晋级。
    """
    width = 1
    while width < len(games):
        for left in range(0, len(games), 2 * width):
            if rng.randrange(2):
                middle, right = left + width, left + 2 * width
                games[left:right] = games[middle:right] + games[left:middle]
        width *= 2


def cup_playoffs(teams, count, seeded, rng, player_seeded=True):
    """末档 2*count 支打资格赛，只有开启玩家种子时才保护玩家轮空。"""
    if player_seeded:
        ordered = list(teams)
        rng.shuffle(ordered)
        ordered.sort(key=lambda p: (bool(p.human), _strength(p)), reverse=True)
    else:
        ordered = _unseeded_draw(teams, min(2 if len(teams)<=6 else 4, len(teams)-2*count), rng)
    direct, play = ordered[:-2*count], ordered[-2*count:]
    if not seeded:
        rng.shuffle(direct)
        rng.shuffle(play)
    ties = [(team, None) for team in direct]
    ties += list(zip(play[:count], reversed(play[count:])))
    return _spread(ties)


def from_table(ranking, qualifying, rng):
    """相邻名次两两成档，在对应的对手档内随机，随后按排名分散到不同半区。"""
    n = len(ranking) // (3 if qualifying else 2)
    order = list(ranking)
    # 例：24 队时，9/10 对 23/24，15/16 对 17/18。1/2 直面后者的胜者。
    if n > 1:
        for i in range(0, len(order), 2):
            if rng.randrange(2):
                order[i], order[i+1] = order[i+1], order[i]
    start = n if qualifying else 0
    ties = [(t,None) for t in order[:start]]
    ties += list(zip(order[start:start+n], reversed(order[start+n:])))
    return _spread(ties)


def from_swiss(ranking, qualifying, rng):
    """固定瑞士轮上档队的签位，只随机抽对应下档对手。"""
    count = len(ranking)//(3 if qualifying else 2)
    # 每一层由对手占上位，种子占下位。从上到下的四个区依次为 3、2、4、1。
    anchors = [0]
    while len(anchors) < count:
        last = 2*len(anchors)-1
        anchors = [rank for i in anchors for rank in (last-i, i)]
    opponents = list(reversed(ranking[-count:]))
    if count == 2 and not qualifying:
        # 只出线四队时，四个位置完全由名次决定。
        return [(ranking[2],ranking[1]), (ranking[3],ranking[0])]
    for i in range(0, count-1, 2):
        if rng.randrange(2):
            opponents[i], opponents[i+1] = opponents[i+1], opponents[i]
    if not qualifying:
        return [(opponents[i], ranking[i]) for i in anchors]
    # 比如 24 队：1、2 等待 15/16 对 17/18 的胜者，7、8 等待 9/10 对 23/24。
    ties = []
    for i in anchors:
        upper = count-1-i
        ties.append((opponents[upper], ranking[count+upper]))
        ties.append((ranking[i], None))
    return ties


def from_groups(ranking, groups, qualifying, seeded, rng, player_seeded=True):
    """人数为三倍档时按排位打资格赛。其余按前后两档跨组抽签。"""
    if qualifying:
        n = len(ranking)//3
        byes = [(t, None) for t in ranking[:n]]
        ties = list(zip(ranking[n:2*n], reversed(ranking[2*n:])))
        return _spread(byes + ties)
    half = len(ranking)//2
    top, low = ranking[:half], ranking[half:]
    rng.shuffle(low)
    origin = {team: i for i, group in enumerate(groups) for team in group}
    # 尽量回避同组对手。给已分配的对手改签，避免最后一对被迫同组。
    owners = {}
    def assign(team, seen):
        for opponent in low:
            if origin[opponent] == origin[team] or opponent in seen:
                continue
            seen.add(opponent)
            if opponent not in owners or assign(owners[opponent], seen):
                owners[opponent] = team
                return True
        return False
    for team in top:
        assign(team, set())
    remaining = iter(t for t in low if t not in owners)
    paired = {t: opp for opp, t in owners.items()}
    ties = [(t, paired[t] if t in paired else next(remaining)) for t in top]
    rng.shuffle(ties)
    if seeded and player_seeded:
        ties.sort(key=lambda pair: (sum(bool(p.human) for p in pair),
                                    max(map(_strength, pair)), min(map(_strength, pair))), reverse=True)
    elif seeded:
        ties.sort(key=lambda pair: max(t.level if not t.human else 0 for t in pair), reverse=True)
    return _spread(ties)


def _concentration(draw):
    """同档种子越集中，区内种子数的平方和越大。优先平衡最高档的半区、四分区。"""
    levels = [_strength(t) for t in draw]
    measures = []
    for threshold in (5, 4, 3, 2):
        seeds = [level >= threshold for level in levels]
        pools = [seeds]
        if threshold == 5:
            pools.append([bool(t.human) for t in draw])
            pools.append([not t.human and t.level == 5 for t in draw])
        for pool in pools:
            width = len(draw) // 2
            while width >= 2:
                measures.append(sum(sum(pool[i:i+width]) ** 2 for i in range(0, len(draw), width)))
                width //= 2
    return tuple(measures)


def qualifier_pool(qualifiers, rng):
    """跨组第一对第二优先。在所有能最大限度分散种子的合法签表中等概率抽一个。"""
    count = len(qualifiers)
    if count == 1:
        return list(qualifiers[0])
    # 最多四组，只有 9 种跨组配对，每种可以按 24 种顺序放入签表。
    choices = []
    best = None
    for opponents in permutations(range(count)):
        if any(i == j for i, j in enumerate(opponents)):
            continue
        ties = [(qualifiers[i][0], qualifiers[j][1]) for i, j in enumerate(opponents)]
        for order in permutations(ties):
            draw = [team for tie in order for team in tie]
            score = _concentration(draw)
            if best is None or score < best:
                best = score
                choices.clear()
            if score == best:
                choices.append(draw)
    return rng.choice(choices)
