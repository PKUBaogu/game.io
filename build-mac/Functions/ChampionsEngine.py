"""欧冠抽签。表格行号决定球队身份，头像与球衣在本地名单中的先后不参与随机抽签。"""
from collections import Counter
from random import Random

from Functions import ChampionsDraw
from Functions.ChampionsRoster import ROWS
from Functions.TournamentEngine import Match, Team, cpu_levels


MODES = ('classic', 'dark', 'wild')
FORMAT = dict(mode='swiss', size=36, trophy=1, home_away=True, ko_home_away=True,
              final_two=False, third_place=False, player_seeded=False,
              qualified_count=24, tour_rules=5)
_STYLE = {'拦截': 1, '争顶': 2, '反击': 3, '高压': 4, '强压': 4, '劲射': 5}
_LEVEL = {'弱': 2, '中': 3, '强': 4}


def _select(order, players, dark):
    """随机顺序取 40 队。先保留玩家，再为受限的第一、二档保留足够可选球队。"""
    selected = set(players)
    if not dark:
        # 第一档候选也恰好是可抽到「强」的队。即使选了两支强队，仍留足 8 台强 CPU。
        eligible = [i for i in order if '1' in ROWS[i][4]]
        need = max(9, 8 + sum(i in players for i in eligible))
        eligible.sort(key=lambda i: i not in players)
        selected.update(eligible[:need])
        eligible = [i for i in order if '2' in ROWS[i][4]]
        eligible.sort(key=lambda i: i not in selected)
        selected.update(eligible[:18])
    for i in order:
        if len(selected) == 40:
            break
        selected.add(i)
    return [i for i in order if i in selected]


def classic_choices(strength, difficulty):
    """表格以中等为基准。在选队页显示本次难度下可能抽到的档位。"""
    base = [_LEVEL[k] for k in strength.split('/')]
    if difficulty in (0, 6):
        return (1,) if difficulty == 0 else (5,)
    if difficulty in (1, 5):
        low = 1 if difficulty == 1 else 4
        if max(base) < 3:
            return (low,)
        if min(base) > 3:
            return (low+1,)
        return (low+1, low)
    return tuple(n+difficulty-3 for n in base)


def _classic(bots, quota, rng):
    """先满足表中固定强度，再由可选队补足名额。quota 已换算为表格基准档。"""
    choices = {i: [_LEVEL[x] for x in ROWS[i][2].split('/')] for i in bots}
    picked = {i: options[0] for i, options in choices.items() if len(options) == 1}
    quota.subtract(picked.values())
    # 每支二选一球队都是强/中或中/弱，因此先抽两端，最后补齐中等。
    for level in (4, 2, 3):
        pool = [i for i in bots if i not in picked and level in choices[i]]
        for i in rng.sample(pool, quota[level]):
            picked[i] = level
    return picked


def _strengths(bots, difficulty, dark, rng):
    """所有模式共用普通锦标赛的档位数及余数分配，经典模式再决定每队的归属。"""
    levels = cpu_levels(len(bots), difficulty, rng)
    if dark or difficulty in (0, 6):
        return dict(zip(bots, levels))
    if difficulty in (2, 3, 4):
        shift = difficulty - 3
        picked = _classic(bots, Counter(n-shift for n in levels), rng)
        return {i:n+shift for i,n in picked.items()}
    # 非常简单和非常困难只有两个档。按表格基准由弱至强分配，
    # 处于中间档的队伍随机分到两侧，名额严格沿用 70/30 或 30/70。
    base = _classic(bots, Counter(cpu_levels(len(bots), 3, rng)), rng)
    order = sorted(rng.sample(bots, len(bots)), key=base.get)
    return dict(zip(order, sorted(levels)))


def _pots(rows, dark, rng):
    """按剩余可选档位抽签。只剩当前档可入的球队须先落位，其他位置随机。"""
    remaining = list(rows)
    pots = []
    for number, size in enumerate((9, 9, 9, 5, 8), 1):
        eligible = [i for i in remaining if dark or str(number) in ROWS[i][4]]
        mandatory = [i for i in eligible if not dark and ROWS[i][4][-1] == str(number)]
        pool = [i for i in eligible if i not in mandatory]
        pot = mandatory + rng.sample(pool, size-len(mandatory))
        rng.shuffle(pot)
        pots.append(pot)
        remaining = [i for i in remaining if i not in pot]
    return pots


def draw(s):
    if (s.champions not in MODES or len(s.faces) != len(ROWS) or len(s.kits) != len(ROWS)
            or any(s.faces.index(face) != s.kits.index(kit) for face, kit in s.humans)):
        raise ValueError('Invalid Champions League lineup')
    players = {s.kits.index(kit): n for n, (_, kit) in enumerate(s.humans, 1)}
    dark = s.champions == 'dark' or (s.champions == 'wild' and s.ucl_rules >= 2)
    rng = Random(f'clubs/{s.seed}')
    # 当只有九支第一档候选、其中五支同国时，单独重排档位不可能成功。
    # 保留玩家，只重抽电脑队；未抽中的存档占位符也按相同的行号参与重放。
    for attempt in range(128):
        if attempt % 8 == 0:
            order = rng.sample(range(len(ROWS)), len(ROWS))
            rows = _select(order, players, dark)
        pots = _pots(rows, dark, rng)
        if not s.avoid_country or ChampionsDraw.valid_pots(pots):
            break
    else:
        raise ValueError('No valid association draw')
    bots = [i for i in rows if i not in players]
    levels = _strengths(bots, s.difficulty, dark, Random(f'levels/{s.seed}'))
    if s.ucl_rules < 3 and s.champions == 'classic':
        # 旧存档的模拟结果依赖当时的强度、倍率与随机数消耗，按原算法回放历史轮次。
        fixed = _strengths(bots, 3, False, Random(f'levels/{s.seed}'))
        s.fixed_replay_levels = {s.kits[i]:n for i,n in fixed.items()}
        s.replay_levels = s.fixed_replay_levels
        if s.ucl_rules == 1:
            old = _strengths(bots, s.difficulty, s.difficulty != 3, Random(f'levels/{s.seed}'))
            s.replay_levels = {s.kits[i]:n for i,n in old.items()}
    elif s.champions == 'wild' and s.ucl_rules == 1:
        levels = _strengths(bots, s.difficulty, s.difficulty != 3, Random(f'levels/{s.seed}'))
    styles = Random(f'styles/{s.seed}')
    teams = {}
    for i in rows:
        style = ROWS[i][3]
        tactic = styles.randint(1, 5) if dark or style == '随机' else _STYLE[style]
        teams[i] = Team(s.faces[i], s.kits[i], players.get(i, 0), tactic, levels.get(i, 3))
    s.teams = list(teams.values())
    s.pots = [[teams[i] for i in pot] for pot in pots]
    s.group_seeds = frozenset(s.pots[0])
    s.size = len(s.teams)
    s.swiss_games = 8
    s.in_prelim = True
    play = s.pots[-1]
    s.prelim = [Match(a, b, rng.choice((1, 2)), knockout=True, two_legs=True, qualifier=True)
                for a, b in zip(play[::2], play[1::2])]


def qualify(s):
    """附加赛胜者落入第四档，抽正赛时只打乱档内签位。"""
    from Functions import TournamentSwiss

    s.in_prelim = False
    s.pots = [pot[:] for pot in s.pots[:4]]
    s.pots[-1].extend(m.winner for m in s.prelim)
    for pot in s.pots:
        s._rng.shuffle(pot)
    s.teams = [team for pot in s.pots for team in pot]
    s._rng.shuffle(s.teams)  # 所有比较项均相同时，以随机签位排位，不按档次排。
    s.size = len(s.teams)
    s.groups = [s.teams[:]]
    if s.avoid_country:
        days = ChampionsDraw.league(s)
    else:
        _, days = TournamentSwiss.from_pots(s.pots, s._rng)
    s._swiss_rounds(days, s.home_left)
