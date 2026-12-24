"""在 BigHeadV7.1 目录执行 python -m unittest discover -s Tests。"""
from collections import Counter
from copy import deepcopy
from itertools import combinations, product
from random import Random
import unittest
from unittest.mock import patch

from Functions import TournamentEngine as engine
from Functions.TournamentRanks import final_places


def new(mode, size, players=2, **options):
    options.setdefault("seed", 53)
    options.setdefault("tour_rules", 2)  # 保留历史版本的固定签位和重复球衣作为重放基准
    return engine.Season(mode, size, [(3, 1), (5, 1)][:players], range(36), range(4), **options)


def finish(season):
    """让 P1 只要出场就取胜，只有 P2 的场次由 P2 取胜。电脑交手由游戏模拟。"""
    while not season.champion:
        match = season.next_match
        if match:
            score = (3, 1) if match.a.human == 1 or not match.b.human else (1, 3)
            season.record([score] * (2 if match.two_legs else 1))
        else:
            season.advance()


def set_league(season, results):
    """按抽签次序给出每对球队的比分，与实际场次的左右顺序无关。"""
    teams = season.teams
    for day in season.rounds:
        for m in day:
            i, j = teams.index(m.a), teams.index(m.b)
            key = tuple(sorted((i, j)))
            score = results[key].pop(0)
            m.finish([score if i < j else score[::-1]])
        season.advance()


class TournamentTests(unittest.TestCase):
    def test_difficulty_all_cpu_counts(self):
        expected = ((10,0,0,0,0), (7,3,0,0,0), (2,6,2,0,0), (0,2,6,2,0),
                    (0,0,2,6,2), (0,0,0,3,7), (0,0,0,0,10))
        for d, weights in enumerate(expected):
            for count in range(1, 36):
                levels = engine.cpu_levels(count, d, Random(17))
                self.assertEqual(len(levels), count)
                actual = Counter(levels)
                errors = [actual[i+1]*10 - count*w for i, w in enumerate(weights)]
                self.assertEqual(sum(errors), 0)
                self.assertLessEqual(max(errors)-min(errors), 10)
                self.assertTrue(all(not actual[i+1] for i,w in enumerate(weights) if not w))
            for mode,n in (('cup', 12), ('groups', 16), ('league', 36)):
                s = new(mode,n,difficulty=d,third_place=True)
                bots = {team.face:(team.level,team.style) for team in s.teams if not team.human}
                self.assertEqual(len(bots), n-2)
                self.assertEqual(Counter(level for level,_ in bots.values()),
                                 Counter(engine.cpu_levels(n-2, d, Random(f'levels/{s.seed}'))))
                finish(s)
                for day in s.days:
                    for m in day:
                        self.assertEqual(m.level,0)
                        for team in (m.a,m.b):
                            if team and not team.human:
                                self.assertEqual(bots[team.face],(team.level,team.style))
        for invalid in (-1, 7, True, 3.0):
            with self.assertRaises(ValueError):
                new('cup', 4, difficulty=invalid)

    def test_forfeits_and_points(self):
        for mode in ('cup', 'league', 'groups'):
            for seed in range(20):
                s = new(mode,8,seed=seed,home_away=True)
                m = s.next_match
                with self.assertRaises(ValueError):
                    s.forfeit(0)
                p = m.a if m.a.human else m.b
                s.forfeit(p.human)
                self.assertNotEqual(m.winner, p)
                self.assertEqual(m.aggregate, (0,3) if p == m.a else (3,0))
                self.assertEqual(m.forfeited_by, p.human)
                if mode != 'cup':
                    group = next(i for i,g in enumerate(s.groups) if p in g)
                    rows = {row.team:row for row in s.table(group)}
                    self.assertEqual((rows[p].lost,rows[p].gd,rows[p].points), (1,-3,0))
                    self.assertEqual((rows[m.winner].won,rows[m.winner].points), (1,3))
                finish(s)

    def test_venue_advantage_in_simulated_games(self):
        a,b = engine.Team(1,1),engine.Team(2,2)
        for enabled in (True,False):
            match = engine.Match(a,b,host=2)
            with patch.object(engine, '_goals', return_value=0) as goals:
                engine._simulate(match,60,Random(0),enabled)
            x,y = (c.args[0] for c in goals.call_args_list)
            self.assertEqual(y > x,enabled)

    def test_new_draw_unique_shirts_and_all_five_styles(self):
        for size in range(2, 37):
            for mode in ('groups', 'cup', 'league'):
                if mode == 'league' and size < 3:
                    continue
                for humans in ([(0, 1)], [(0, 1), (1, 0)]):
                    args = mode, size, humans, range(36), range(36)
                    s = engine.Season(*args, seed=size, seeded=True)
                    self.assertEqual(s.teams, engine.Season(*args, seed=size, seeded=True).teams)
                    self.assertEqual(len({t.kit for t in s.teams}), size)
                    self.assertEqual(len({t.face for t in s.teams}), size)
                    counts = Counter(t.style for t in s.teams if not t.human)
                    values = [counts[i] for i in range(1, 6)]
                    self.assertEqual(sum(values), size - len(humans))
                    self.assertLessEqual(max(values)-min(values), 1)
        with self.assertRaisesRegex(ValueError, 'different kit'):
            engine.Season('cup', 8, [(0, 0), (1, 0)], range(8), range(8))
        with self.assertRaisesRegex(ValueError, 'different kit'):
            engine.Season('league', 8, [(0, 0)], range(8), range(7))

    def test_draw_and_validation(self):
        s = new("league", 36, seed=0)
        self.assertEqual(len(set(t.face for t in s.teams)), 36)
        self.assertEqual(sorted((t.human, t.face, t.kit) for t in s.teams if t.human),
                         [(1, 3, 1), (2, 5, 1)])
        self.assertEqual({t.level for t in s.teams if not t.human}, {2, 3, 4})
        self.assertEqual({t.style for t in s.teams if not t.human}, {1, 2, 3})
        self.assertEqual({t.kit for t in s.teams}, set(range(4)))
        self.assertNotEqual(s.teams, new("league", 36).teams)
        for mode, size in (("league", 2), ("league", 37), ("cup", 1), ("groups", 37), ("x", 4)):
            with self.assertRaises(ValueError):
                new(mode, size)
        for humans in ([], [(3, 1), (3, 0)], [(4, 2)], [(0, 0), (1, 0), (2, 0)]):
            with self.assertRaises(ValueError):
                engine.Season("cup", 4, humans, range(4), range(2))
        with self.assertRaises(ValueError):
            engine.Season("cup", 4, [(0, 1)], [0, 1, 1, 3], range(2))

    def test_full_league_range(self):
        for count, (double, lock) in product(range(3, 37), ((False, True), (True, True), (True, False))):
            s = new("league", count, home_away=double, home_left=lock)
            self.assertEqual(len(s.rounds), (count - 1 + count % 2) * (1 + double))
            self.assertEqual(s.home_left, lock and double)
            self.assertEqual({m.host for day in s.rounds for m in day},
                             {0} if not double else {1} if lock else {1, 2})
            pairs, homes = Counter(), Counter()
            left, right = Counter(), Counter()
            for day in s.rounds:
                self.assertEqual(len(day), count // 2)
                self.assertEqual(len({t for m in day for t in (m.a, m.b)}), 2 * len(day))
                for m in day:
                    self.assertFalse(m.knockout or m.two_legs or m.level)
                    left[m.a] += 1
                    right[m.b] += 1
                    pairs[frozenset((m.a, m.b))] += 1
                    if double:
                        self.assertIn(m.host, (1, 2))
                        homes[(m.a, m.b) if m.host == 1 else (m.b, m.a)] += 1
                    else:
                        self.assertEqual(m.host, 0)
            for team in s.teams:
                self.assertGreater(min(left[team], right[team]), 0)
                self.assertLessEqual(abs(left[team]-right[team]), 0 if double else 1)
            for a, b in combinations(s.teams, 2):
                self.assertEqual(pairs[frozenset((a, b))], 1 + double)
                self.assertEqual(homes[a, b], double)
                self.assertEqual(homes[b, a], double)
            finish(s)
            table = s.table()
            self.assertEqual(s.champion.human, 1)
            self.assertEqual(table[0].team, s.champion)
            self.assertEqual(sum(r.gd for r in table), 0)
            self.assertEqual(sum(r.won for r in table), sum(r.lost for r in table))
            self.assertTrue(all(r.played == (count - 1) * (1 + double) for r in table))
            self.assertTrue(all(r.points == 3 * r.won + r.drawn for r in table))

    def test_early_title_keeps_odd_league_running(self):
        s = new('league', 7, players=1, home_away=True)
        player = next(team for team in s.teams if team.human)
        # 玩家先全胜，锁冠后全负。电脑之间均战平，各队轮空时间不同。
        remaining = 0
        with patch.object(engine, '_goals', return_value=0):
            for index, day in enumerate(s.rounds):
                self.assertIs(s.current, day)
                self.assertIsNone(s.champion)
                match = s.next_match
                if not match:
                    s.advance()
                elif s.clinched:
                    remaining += 1
                    s.forfeit(player.human)
                else:
                    s.record([(1, 0) if match.a == player else (0, 1)])
                self.assertEqual(s.round_index, index + 1)
                if not s.champion:
                    leader, *others = s.table()
                    ceiling = max(r.points + 3*(12-r.played) for r in others)
                    self.assertEqual(s.clinched, player if leader.points > ceiling else None)
                    self.assertEqual(final_places(s), {})
        self.assertGreater(remaining, 0)
        self.assertEqual((s.clinched, s.champion), (player, player))
        self.assertEqual(s.table()[0].lost, remaining)
        self.assertTrue(all(r.played == 12 for r in s.table()))
        self.assertTrue(all(m.scores for day in s.rounds for m in day))

    def test_early_title_with_head_to_head(self):
        # 最后一轮，领头羊对垫底队，另两队直接交手。所有可能追平者均已输给领头羊。
        for head, multiple in product((False, True), repeat=2):
            s = new('league', 4, head_to_head=head)
            first, second = s.rounds[-1]
            leader, bottom = first.a, first.b
            rival = second.a
            for day in s.rounds[:2]:
                for m in day:
                    if not multiple and {m.a, m.b} == {bottom, second.b}:
                        m.finish([(0, 0)])
                    else:
                        m.finish([(1, 0) if m.a == leader or m.b == bottom else (0, 1)])
                s.advance()
            self.assertEqual([r.points for r in s.table()], [6, 3, 3, 0] if multiple else [6, 3, 1, 1])
            self.assertEqual(s.clinched, leader if head else None)
            self.assertIsNone(s.champion)
            # 最后一轮，追赶者大胜，领头羊大败。净胜球和胜负关系产生不同的冠军。
            first.finish([(0, 5)])
            second.finish([(5, 0)])
            s.advance()
            self.assertEqual([r.points for r in s.table()][:2], [6, 6])
            self.assertEqual(s.champion, leader if head else rival)

    def test_no_early_title_until_direct_meeting(self):
        # 同为 6、3、3、0 分，但此时领头羊和一位追赶者还没有交手。
        s = new('league', 4, head_to_head=True)
        first, second = s.rounds[-1]
        leader, rival = first.a, first.b
        bottom = second.b
        for day in s.rounds[:2]:
            for m in day:
                m.finish([(1, 0) if m.a == leader or m.b == bottom else (0, 1)])
            s.advance()
        self.assertEqual([r.points for r in s.table()], [6, 3, 3, 0])
        self.assertIsNone(s.clinched)
        first.finish([(0, 1)])
        second.finish([(0, 0)])
        s.advance()
        self.assertEqual(s.champion, rival)

    def test_live_home_left(self):
        for legacy in (True, False):
            s = new("league", 8, home_away=True, legacy=legacy, home_left=False)
            self.assertFalse(s.home_left)
            while s.round_index < 4:
                s.record([(2, 1)])
            before = deepcopy(s.rounds)
            table = s.table()
            pending = {s.next_match.a, s.next_match.b}
            s.set_home_left(True)
            s.set_home_left(True)
            self.assertTrue(s.home_left)
            self.assertEqual(s.table(), table)
            self.assertEqual({s.next_match.a, s.next_match.b}, pending)
            for day, old in zip(s.rounds, before):
                for match, original in zip(day, old):
                    self.assertEqual(match.host, 1)
                    self.assertEqual(match.a, original.a if original.host == 1 else original.b)
                    self.assertEqual(match.winner, original.winner)
            s.set_home_left(False)
            self.assertEqual(s.rounds, before)
            s.set_home_left(True)
            finish(s)
            full = s.table()
            s.set_home_left(False)
            self.assertEqual(s.table(), full)
            self.assertEqual(s.champion, full[0].team)

    def test_legacy_standings_and_seed(self):
        # 旧版 seed=53 的四队联赛双循环，按原有左右顺序重放到第六轮。
        s = new("league", 4, home_away=True, legacy=True)
        self.assertFalse(s.home_left)
        while not s.champion:
            m = s.next_match
            s.record([(2, 0) if m.a.human else (0, 2)])
        self.assertEqual([(m.a.face, m.b.face, m.host) for m in s.rounds[0]],
                         [(31, 5, 2), (3, 15, 2)])
        self.assertEqual([m.scores for day in s.rounds for m in day if not (m.a.human or m.b.human)],
                         [[(1, 3)], [(2, 2)]])
        for mode in ("groups", "cup"):
            s = new(mode, 8, home_away=True, final_two=True, legacy=True)
            finish(s)
            self.assertEqual([(m.a.face, m.b.face, m.host) for m in s.bracket[-1]],
                             [(3, 5, 2)] if mode == "groups" else [(3, 34, 2)])

    def test_upgrade_legacy_sides(self):
        def facts(s):
            # 每个位置记录双方参赛身份、主队、实际比分和晋级方，忽略左右。
            return [(frozenset((m.a, m.b)), (None, m.a, m.b)[m.host],
                     [{m.a: a, m.b: b} for a, b in m.scores], m.winner)
                    for day in s.rounds+s.bracket for m in day]

        for mode, sizes in (("league", range(3, 37)), ("groups", (4, 8, 16))):
            for size, double in product(sizes, (False, True)):
                s = new(mode, size, home_away=double, legacy=True)
                s.record([(2, 1)])
                before = facts(s)
                tables = [s.table(i) for i in range(len(s.groups))]
                s.upgrade_sides()
                self.assertFalse(s.legacy)
                self.assertEqual(facts(s), before)
                self.assertEqual(tables, [s.table(i) for i in range(len(s.groups))])
                self.assertEqual(s.home_left, mode == "league" and double)
                if s.home_left:
                    self.assertTrue(all(m.host == 1 for day in s.rounds for m in day))
                    s.set_home_left(False)
                    self.assertEqual(facts(s), before)
                self.assertEqual({m.a for day in s.rounds for m in day}, set(s.teams))
                self.assertEqual({m.b for day in s.rounds for m in day}, set(s.teams))
                finish(s)
                self.assertIsNotNone(s.champion)

        changed = False
        for seed in range(20):
            s = new("cup", 16, home_away=True, legacy=True, seed=seed)
            m = s.next_match
            s.record([(1, 1), (0, 0)], (3, 5))
            completed, drawn = deepcopy(m), deepcopy(s.current)
            before = facts(s)
            replay = deepcopy(s)
            s.upgrade_sides()
            self.assertEqual(facts(s), before)
            self.assertEqual(m, completed)
            changed |= drawn != s.current
            s.upgrade_sides()  # 多次读入只升级一次
            replay.upgrade_sides()
            finish(s)
            finish(replay)
            self.assertEqual(s.bracket, replay.bracket)
        self.assertTrue(changed)

    def test_draws_and_byes(self):
        s = new("league", 3, players=1)
        played = 0
        while not s.champion:
            if s.next_match:
                with self.assertRaises(ValueError):
                    s.advance()
                s.record([(1, 1)])
                played += 1
            else:
                s.advance()
        self.assertEqual(played, 2)
        row = next(r for r in s.table() if r.team.human)
        self.assertEqual((row.points, row.gf, row.ga, row.drawn, row.gd), (2, 2, 2, 2, 0))
        self.assertFalse(s.current)
        self.assertIsNone(s.next_match)
        with self.assertRaises(ValueError):
            s.record([(1, 2)])

    def test_tiebreakers(self):
        for head in (False, True):
            s = new("league", 4, head_to_head=head)
            set_league(s, {(0, 1): [(1, 0)], (0, 2): [(1, 0)], (0, 3): [(0, 2)],
                           (1, 2): [(6, 0)], (1, 3): [(2, 0)], (2, 3): [(1, 0)]})
            self.assertEqual(s.champion, s.teams[0 if head else 1])
            # 三队同分，三场互有胜负，其余场次的进球不计入相互战绩。
            s = new("league", 4, head_to_head=head)
            set_league(s, {(0, 1): [(2, 0)], (0, 2): [(0, 3)], (0, 3): [(10, 0)],
                           (1, 2): [(4, 0)], (1, 3): [(1, 0)], (2, 3): [(1, 0)]})
            self.assertEqual([s.teams.index(r.team) for r in s.table()],
                             [1, 2, 0, 3] if head else [0, 1, 2, 3])
            s = new("league", 3, home_away=True, head_to_head=head)
            set_league(s, {(0, 1): [(1, 0), (0, 2)], (0, 2): [(10, 0)] * 2,
                           (1, 2): [(1, 0)] * 2})
            self.assertEqual(s.champion, s.teams[1 if head else 0])
        s = new("league", 3)
        set_league(s, {pair: [(0, 0)] for pair in combinations(range(3), 2)})
        self.assertEqual(s.champion, s.teams[0])

    def test_partial_round_and_reproducibility(self):
        s = new("league", 36, home_away=True, seed=None)
        replay = new("league", 36, home_away=True, seed=s.seed)
        self.assertEqual(s.teams, replay.teams)
        m = s.next_match
        for scores, penalties in (([], None), ([(1, 0)], (1, 0)), ([(-1, 0)], None)):
            with self.assertRaises(ValueError):
                s.record(scores, penalties)
            self.assertEqual(m.scores, [])
        if not (m.a.human and m.b.human):
            s.record([(3, 1)] if m.a.human else [(1, 3)])
            self.assertEqual(sum(r.played for r in s.table()), 2)
            self.assertIsNotNone(s.next_match)
            self.assertIs(s.current, s.rounds[0])
        finish(s)
        finish(replay)
        self.assertEqual(s.rounds, replay.rounds)
        self.assertEqual(s.champion, replay.champion)

    def test_all_knockout_paths(self):
        for mode, n, double, final in product(("cup", "groups"), (4, 6, 8, 12, 16),
                                               (False, True), (False, True)):
            s = new(mode, n, home_away=double, final_two=final)
            teams = s.teams.copy()
            finish(s)
            self.assertEqual(s.teams, teams)
            self.assertEqual(s.champion.human, 1)
            if mode == "groups":
                width = 3 if n in (6, 12) else 4
                self.assertEqual(len(s.rounds), 6 if double else 3)
                self.assertEqual(len(s.groups), n // width)
                self.assertTrue(all(len(g) == width for g in s.groups))
                self.assertTrue(all(len(day) == len(s.groups)*(width//2) for day in s.rounds))
                drawn = {r.team: (idx, pos) for idx in range(n // width)
                         for pos, r in enumerate(s.table(idx)[:2])}
                self.assertEqual(set(drawn), {t for m in s.bracket[0] for t in (m.a, m.b)})
                for m in s.bracket[0]:
                    self.assertNotEqual(drawn[m.a][1], drawn[m.b][1])
                    if n > 4:
                        self.assertNotEqual(drawn[m.a][0], drawn[m.b][0])
                for i in range(n // width):
                    self.assertTrue(all(r.played == (width-1)*(1+double) for r in s.table(i)))
            else:
                self.assertFalse(s.groups or s.rounds)
                self.assertEqual(sum(not m.bye for day in s.bracket for m in day), n-1)
                self.assertCountEqual([t for m in s.bracket[0] for t in (m.a, m.b) if t], s.teams)
            last = None
            for games in s.bracket:
                for i, m in enumerate(games):
                    self.assertTrue(m.knockout)
                    self.assertEqual(m.level, 0)
                    if m.bye:
                        self.assertIsNone(last)
                        self.assertEqual(m.winner, m.a)
                        self.assertFalse(m.scores or m.penalties or m.host or m.two_legs)
                        with self.assertRaises(ValueError):
                            m.finish([(1, 0)])
                        continue
                    self.assertEqual(m.two_legs, final if len(games) == 1 else double)
                    self.assertEqual(len(m.scores), 1 + m.two_legs)
                    self.assertEqual(bool(m.host), m.two_legs)
                    self.assertIn(m.winner, (m.a, m.b))
                    if last:
                        self.assertEqual((m.a, m.b), (last[2*i].winner, last[2*i+1].winner))
                last = games
            self.assertEqual(s.champion, last[0].winner)

    def test_random_cup_sides_and_first_round_byes(self):
        for n in (4, 6, 8, 12, 16):
            positions = set()
            for seed in range(64):
                s = new("cup", n, players=1, seed=seed)
                first = s.current
                self.assertEqual(sum(m.bye for m in first), {6: 2, 12: 4}.get(n, 0))
                if n in (6, 12):
                    self.assertTrue(all(a.bye != b.bye for a, b in zip(first[::2], first[1::2])))
                if s.next_match:
                    positions.add("left" if s.next_match.a.human else "right")
                else:
                    positions.add("bye")
                    self.assertTrue(any(m.bye and m.a.human for m in first))
                    s.advance()
                    self.assertIsNotNone(s.next_match)
                finish(s)
                self.assertEqual(s.champion.human, 1)
            self.assertEqual(positions, {"bye"} if n in (6, 12) else {"left", "right"})

    def test_two_legs_and_eliminated_human(self):
        s = new("cup", 16, players=1, home_away=True)
        m = s.next_match
        for scores, pens in (([(1, 2)], None), ([(1, 0), (1, 2)], None),
                             ([(1, 0), (1, 2)], (2, 2)), ([(2, 0), (1, 2)], (0, 1))):
            with self.assertRaises(ValueError):
                s.record(scores, pens)
        s.record([(1, 0), (1, 2)], (4, 5) if m.a.human else (5, 4))
        self.assertEqual(m.aggregate, (2, 2))
        self.assertEqual(m.winner, m.b if m.a.human else m.a)
        self.assertIsNone(s.next_match)
        finish(s)
        self.assertFalse(s.champion.human)
        self.assertTrue(all(m.scores and m.winner for games in s.bracket for m in games))

    def test_third_place_precedes_final_and_is_independent(self):
        kinds = set()
        for n, players, seed in product((4, 6, 8, 12, 16), (1, 2), range(10)):
            s = new("cup", n, players, third_place=True, home_away=True, final_two=True, seed=seed)
            while not s.in_bronze:
                self.assertFalse(s.champion or s.in_final)
                m = s.next_match
                if m:
                    s.record([(1, 0), (0, 1)], (4, 2))
                else:
                    s.advance()
            playoff, final = s.bronze, s.bracket[-1][0]
            kinds.add(bool(playoff.a.human)+bool(playoff.b.human))
            self.assertFalse(playoff.host or playoff.two_legs or s.in_final)
            self.assertEqual(s.days[-2:], [[playoff], [final]])
            self.assertTrue(final.two_legs and playoff.knockout)
            self.assertEqual({final.a, final.b}, {m.winner for m in s.bracket[-2]})
            self.assertEqual({playoff.a, playoff.b},
                             {p for m in s.bracket[-2] for p in (m.a, m.b) if p != m.winner})
            if s.next_match:
                self.assertIs(s.next_match, playoff)
                s.record([(4, 3)], extra_time=True)
                self.assertTrue(playoff.extra_time)
            else:
                s.advance()
            self.assertTrue(s.in_final and playoff.winner)
            self.assertEqual(s.current, [final])
            finish(s)
            self.assertIs(s.champion, final.winner)
            self.assertNotIn(s.champion, (playoff.a, playoff.b))
            self.assertEqual(sum(not m.bye for d in s.days for m in d), n)
        self.assertEqual(kinds, {0, 1, 2})

    def test_group_third_place_and_final_rankings(self):
        for n, seeded, double in product((4, 6, 8, 12, 16), (False, True), (False, True)):
            with self.subTest(size=n, seeded=seeded, double=double):
                s = new('groups', n, third_place=True, seeded=seeded,
                        home_away=double, final_two=double)
                while not s.in_bronze:
                    self.assertFalse(s.in_final or s.champion)
                    m = s.next_match
                    if m:
                        # 四队赛中让 P1 小组垫底，再赢下季军赛，验证最终排名会变化。
                        score = (0, 1) if m.a.human == 1 else (1, 0)
                        s.record([score] * (1 + m.two_legs))
                    else:
                        s.advance()
                playoff, final = s.bronze, s.bracket[-1][0]
                self.assertEqual(s.current, [playoff])
                self.assertEqual(s.days[-2:], [[playoff], [final]])
                self.assertTrue(playoff.knockout)
                self.assertFalse(playoff.two_legs or playoff.host or final.scores)
                self.assertEqual(final.two_legs, double)
                qualified = {r.team for i in range(len(s.groups)) for r in s.table(i)[:2]}
                self.assertEqual({t for m in s.bracket[0] for t in (m.a, m.b)}, qualified)
                if n == 4:
                    self.assertEqual([playoff.a, playoff.b], [r.team for r in s.table()[2:]])
                    self.assertEqual(playoff.b.human, 1)
                else:
                    semis = s.bracket[-2]
                    self.assertEqual([final.a, final.b], [m.winner for m in semis])
                    self.assertEqual([playoff.a, playoff.b],
                                     [m.b if m.winner == m.a else m.a for m in semis])
                if s.next_match:
                    s.record([(0, 1)])
                else:
                    s.advance()
                self.assertTrue(s.in_final)
                self.assertEqual(s.current, [final])
                finish(s)
                places = final_places(s)
                self.assertEqual(set(places), set(s.teams))
                for game, rank in ((final, 1), (playoff, 3)):
                    loser = game.b if game.winner == game.a else game.a
                    self.assertEqual(places[game.winner], (rank, False))
                    self.assertEqual(places[loser], (rank+1, False))
                # 并列时名次占位，其余球队不得挤进前四。
                next_rank = 1
                for (rank, tied), count in sorted(Counter(places.values()).items()):
                    self.assertEqual((rank, tied), (next_rank, count > 1))
                    next_rank += count

    def test_no_third_place_when_disabled_or_in_league(self):
        for mode in ('cup', 'groups', 'league'):
            s = new(mode, 8, third_place=mode == 'league')
            finish(s)
            self.assertIsNone(s.bronze)
            self.assertEqual(s.days, s.rounds+s.bracket)
        s = new('league', 4)
        with self.assertRaises(ValueError):
            s.record([(2, 1)], extra_time=True)
        self.assertFalse(s.next_match.scores)

    def test_cpu_extra_time_in_second_leg(self):
        a, b = engine.Team(0, 0), engine.Team(1, 1)
        m = engine.Match(a, b, 1, True, True, 2)
        with patch.object(engine, "_goals", side_effect=[2, 1, 1, 2, 0, 1]):
            engine._simulate(m, 60, Random(8))
        self.assertEqual(m.scores, [(2, 1), (1, 3)])
        self.assertTrue(m.extra_time)
        self.assertEqual(m.winner, b)
        self.assertIsNone(m.penalties)
        m = engine.Match(a, b, 0, True, False, 3)
        with patch.object(engine, "_goals", return_value=0):
            engine._simulate(m, 3, Random(9))
        self.assertNotEqual(*m.penalties)
        self.assertTrue(m.extra_time)
        self.assertIsNotNone(m.winner)
        self.assertEqual(m.aggregate, (0, 0))


if __name__ == "__main__":
    unittest.main()
