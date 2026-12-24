"""欧冠协会分配、无同国对手的赛程以及第 19 条淘汰赛路径。"""
from collections import Counter
from random import Random
import unicodedata
from Functions.ChampionsRoster import PLAYERS

NATIONS = dict(zip(
    'ESP GER ENG FRA ITA POR NED DEN POL CRO NOR BEL USA KSA BRA SCO TUR MDA'.split(),
    zip('西班牙 德国 英格兰 法国 意大利 葡萄牙 荷兰 丹麦 波兰 克罗地亚 挪威 比利时 美国 沙特阿拉伯 巴西 苏格兰 土耳其 摩尔多瓦'.split(),
        'Spain|Germany|England|France|Italy|Portugal|Netherlands|Denmark|Poland|Croatia|Norway|Belgium|USA|Saudi Arabia|Brazil|Scotland|Türkiye|Moldova'.split('|'))))
CODES = tuple("""
 ESP ESP GER ENG ENG FRA ITA ESP ENG ENG
 ENG GER POR POR POR ITA ENG ENG ESP ESP
 FRA ITA ITA NED ESP FRA DEN POL CRO NOR
 NED NED FRA ENG ITA ITA GER ESP ESP ENG
 ENG USA KSA BRA SCO SCO TUR TUR MDA TUR
""".split())
BY_KIT = {p[3]:CODES[i] for i,p in enumerate(PLAYERS)}


def english(value):
    return ''.join(c for c in unicodedata.normalize('NFKD',value.casefold().replace('ø','o'))
                   if not unicodedata.combining(c))


ORDER = tuple(sorted(range(len(PLAYERS)),key=lambda i:english(PLAYERS[i][2])))


def valid_pots(pots):
    # 第四档须能接纳任意附加赛胜者。九队同档需要构成无同国相邻的环。
    if any(max(Counter(CODES[i] for i in pot).values())>4
           for pot in (*pots[:3],pots[3]+pots[4])):
        return False
    return all(CODES[a]!=CODES[b] for a,b in zip(pots[4][::2],pots[4][1::2]))


def _matching(a, b, countries, rng, banned=()):
    """异国二分匹配。第二组对阵排除已经交手的对手。"""
    edges = {u:[v for v in b if countries[u]!=countries[v] and (u,v) not in banned] for u in a}
    owners = {}
    def assign(u, seen):
        for v in edges[u]:
            if v in seen:
                continue
            seen.add(v)
            if v not in owners or assign(owners[v],seen):
                owners[v]=u
                return True
        return False
    for u in a:
        rng.shuffle(edges[u])
        if not assign(u,set()):
            return None
    return [(u,v) for v,u in owners.items()]


def _balanced(teams, countries):
    # 九队中每个协会至多四队。按人数从多到少隔位放置，同国不相邻。
    counts = Counter(countries[t] for t in teams)
    ordered = sorted(teams, key=lambda t:(-counts[countries[t]], countries[t]))
    ring = [None] * 9
    for i, team in enumerate(ordered):
        ring[2*i % 9] = team
    return ring


def _circle(teams, countries, rng):
    ring = list(teams)
    for _ in range(128):
        rng.shuffle(ring)
        if all(countries[a]!=countries[b] for a,b in zip(ring,ring[1:]+ring[:1])):
            return ring
    return _balanced(ring, countries)


def league(s):
    """两档一组，档内九边环拆成三轮，空出的三队同期跨档交手，第四轮反向换对手。"""
    countries = {team:CODES[s.kits.index(team.kit)] for team in s.teams}
    rng = Random(f'league/{s.seed}')
    pots = rng.sample(s.pots,4)
    days = [[] for _ in range(8)]
    for left,right in ((0,1),(2,3)):
        for attempt in range(35):
            if attempt < 32:
                a,b = (_circle(pots[p],countries,rng) for p in (left,right))
            else:
                # 隔位放置后，仅有四队的协会可能在同一三人组中出现两次。
                # 每档至多两个这样的协会，尝试三种相对偏移必有可用的对阵。
                a,b = (_balanced(pots[p],countries) for p in (left,right))
                offset = attempt-32
                b = b[offset:]+b[:offset]
            pairs = [_matching(a[i::3], b[i::3], countries,rng) for i in range(3)]
            if all(pairs):
                reverse = _matching(a,b,countries,rng,sum(pairs,[]))
                if reverse:
                    break
        for ring in (a,b):
            for i,u in enumerate(ring):
                days[(i+2)%3].append((u,ring[(i+1)%9]))
        for i,group in enumerate(pairs):
            days[i].extend(group)
        days[3].extend((v,u) for u,v in reverse)
    for d,i,j in ((4,0,2),(4,1,3),(6,0,3),(6,1,2)):
        first = _matching(pots[i],pots[j],countries,rng)
        second = _matching(pots[i],pots[j],countries,rng,first)
        days[d].extend(first)
        days[d+1].extend((v,u) for u,v in second)
    rng.shuffle(days)
    for day in days:
        rng.shuffle(day)
    return days


def playoff(ranking,seed):
    """相邻两名分列银蓝两侧。轮空位和附加赛按相邻两格通往同一场十六强。"""
    rng = Random(f'playoff/{seed}')
    pairs = {i:rng.sample(ranking[i:i+2],2) for i in range(8,24,2)}
    ties = []
    for side in (0,1):
        for i in (4,2,6,0):
            ties.append((pairs[16+i][side],pairs[14-i][side]))
            # 两侧各留一格，附加赛结束时再抽这一对直通队的具体位置。
            ties.append((ranking[i+side], None))
    return ties


def round_of_16(playoffs, seed):
    """只调换同一对直通球队的轮空位，不动已经踢完的附加赛和比赛记录。"""
    rng = Random(f'round16/{seed}')
    for i in range(1, 8, 2):
        if rng.randrange(2):
            playoffs[i], playoffs[i+8] = playoffs[i+8], playoffs[i]
