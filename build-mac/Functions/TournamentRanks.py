"""从本届赛果计算最终名次。并列队伍占用对应数量的排名。"""
from itertools import groupby
from Functions.TournamentEngine import Row, STAGED


def event_rows(season):
    """整届按每个实际回合计 3/1/0。包括加时进球，轮空、点球大战不产生额外积分。"""
    rows = {team: Row(team) for team in season.entrants}
    for day in season.days:
        for match in day:
            for a, b in match.scores:
                rows[match.a].add(a, b)
                rows[match.b].add(b, a)
    return rows


def _bronze_order(season, totals, candidates):
    """未安排季军赛时，先看整届积分。同分时可优先比较两队交手。"""
    direct = {t: Row(t) for t in candidates}
    if season.head_to_head:
        for day in season.days:
            for m in day:
                if m.a in direct and m.b in direct:
                    for a,b in m.scores:
                        direct[m.a].add(a,b)
                        direct[m.b].add(b,a)
    def key(t):
        r, h = totals[t], direct[t]
        return (-r.points, -h.points, -h.gd, -h.gf, -r.gd, -r.gf, season.teams.index(t))
    return sorted(candidates, key=key)


def final_places(season):
    """返回 {球队: (名次, 是否并列)}，不改动积分榜和抽签。"""
    if not season.champion:
        return {}
    if season.mode == 'league':
        return {row.team: (i, False) for i, row in enumerate(season.table(), 1)}

    totals = event_rows(season)
    places = {season.champion: (1, False)}

    def assign(entries):
        entries.sort(key=lambda item: item[0])
        for _, bucket in groupby(entries, key=lambda item: item[0]):
            tied = list(bucket)
            place = len(places)+1, len(tied)>1
            for _, team in tied:
                places[team] = place

    def performance(team):
        row = totals[team]
        return -row.points, -row.gd, -row.gf

    # 金银牌由决赛决定。即使没有季军赛，三、四名也各自独占一个名次。
    final = season.bracket[-1][0]
    places[final.b if final.winner == final.a else final.a] = (2, False)
    if season.bronze:
        m = season.bronze
        places[m.winner] = (3, False)
        places[m.b if m.winner == m.a else m.a] = (4, False)
    elif season.size > 2:
        semis = season.bracket[-2] if len(season.bracket)>1 else []
        candidates = [m.b if m.winner == m.a else m.a for m in semis if not m.bye]
        if len(candidates)<2 and season.rounds:
            # 仅两、三队出线时，候选与开启三四名决赛时完全一致。
            order = season.group_order() if len(season.groups)>1 else [r.team for r in season.table()]
            candidates.extend(t for t in order if t not in places and t not in candidates)
        for rank, team in enumerate(_bronze_order(season, totals, candidates[:2]), 3):
            places[team] = (rank, False)

    for day in reversed(season.bracket[:-1]):
        losers = [m.b if m.winner == m.a else m.a for m in day if not m.bye]
        assign([(performance(team), team) for team in losers if team not in places])
    if season.mode in STAGED:
        for row in season.table():
            if row.team not in places:
                places[row.team] = (len(places)+1,False)
        if season.prelim:
            assign([(performance(team), team) for team in season.entrants if team not in places])
    if season.mode == 'groups':
        assign([((i, *performance(row.team)), row.team)
                for group in range(len(season.groups))
                for i, row in enumerate(season.table(group))
                if row.team not in places])
    return places
