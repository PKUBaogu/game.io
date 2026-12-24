"""资格赛分档、跨组排名、种子和总积分的比赛级回归测试。"""
import unittest

from Functions import TournamentFormat as rules
from Functions.TournamentEngine import Season
from Functions.TournamentRanks import event_rows, final_places


def make(mode, size, **options):
    return Season(mode, size, [(0,0), (1,1)], range(36), range(36),
                  seeded=True, seed=options.pop('seed', 7), **options)


def finish(s):
    while not s.champion:
        for m in s.current:
            if not m.bye and not m.scores:
                m.finish([(1,0)]*(1+m.two_legs))
        s.advance()


class QualificationTests(unittest.TestCase):
    def test_available_totals_and_group_size(self):
        self.assertEqual(rules.qualified_counts(18), (2,3,4,6,8,12,16))
        self.assertEqual(rules.group_sizes(42,9), [5]*6 + [4]*3)
        self.assertEqual(rules.default_qualified(42,9), 24)
        self.assertEqual(divmod(24,9), (2,6))
        for size in range(3,37):
            for groups in rules.group_counts(size):
                widths = rules.group_sizes(size, groups)
                self.assertEqual(sum(widths), size)
                self.assertGreaterEqual(min(widths), 3)
                self.assertLessEqual(max(widths)-min(widths), 1)
        for n in (1,5,7,9,10,11,13,14,15,17,18,24):
            with self.assertRaises(ValueError):
                make('groups',18,group_count=5,qualified_count=n)
        with self.assertRaises(ValueError):
            make('groups',18,group_count=7)

    def test_lowest_cpus_play_first(self):
        for n in range(2,37):
            s = make('cup',n, difficulty=4)
            games = [m for m in s.current if not m.bye]
            byes = [m.a for m in s.current if m.bye]
            if n & (n-1):
                self.assertEqual(len(games),rules.cup_prelim(n))
                self.assertTrue(all(m.qualifier for m in s.current))
                played = [t for m in games for t in (m.a,m.b)]
                key = lambda t:(bool(t.human),t.level)
                self.assertLessEqual(max(map(key,played)),min(map(key,byes)))
                self.assertEqual(sum(bool(t.human) for t in played), max(0,2-len(byes)))
            self.assertTrue(all(t in s.knockout_seeds for t in s.teams if t.human))
            finish(s)
            self.assertEqual(set(final_places(s)),set(s.teams))

    def test_ranked_playoff_pots(self):
        s = make('groups',36,group_count=9,qualified_count=24,third_place=True)
        finish(s)
        ranked = s.group_order()
        positions = {row.team:j for i in range(9) for j,row in enumerate(s.table(i),1)}
        self.assertEqual([positions[t] for t in ranked[:24]], [1]*9+[2]*9+[3]*6)
        self.assertEqual({m.a for m in s.bracket[0] if m.bye}, set(ranked[:8]))
        self.assertEqual(s.playoff_seeds, set(ranked[8:16]))
        pairs = {frozenset((m.a,m.b)) for m in s.bracket[0] if not m.bye}
        self.assertEqual(pairs, {frozenset((ranked[i],ranked[31-i])) for i in range(8,16)})
        self.assertEqual(len(s.bracket[1]), 8)
        self.assertEqual([r.team for r in s.wildcard_table()[:6]], ranked[18:24])

    def test_uneven_schedules_and_no_automatic_places(self):
        for groups, n in ((6,2),(5,16),(4,12),(3,3),(1,2),(6,6)):
            s = make('groups',18,group_count=groups,qualified_count=n,home_away=True,third_place=True)
            self.assertEqual((s.direct,s.wildcards), divmod(n,groups))
            finish(s)
            self.assertEqual(set(s.qualifiers()), {t for m in s.bracket[0] for t in (m.a,m.b) if t})
            self.assertEqual(len(final_places(s)),18)
            self.assertEqual(final_places(s)[s.bronze.winner], (3,False))
            for i, members in enumerate(s.groups):
                self.assertTrue(all(r.played==2*(len(members)-1) for r in s.table(i)))
            if s.wildcards:
                self.assertEqual(len(s.wildcard_table()),sum(len(g)>s.direct for g in s.groups))

    def test_quarter_finalists_order_by_all_legs(self):
        s = make('cup',8,home_away=True)
        # 四支负队分别 3、1、1、1 分。第三队与第四队同分同净胜球，按进球数排序。
        pairs = ([(1,0),(0,6)], [(0,0),(0,1)], [(2,2),(0,2)], [(0,0),(0,2)])
        eliminated = []
        for match, scores in zip(s.current, pairs):
            match.finish(scores)
            eliminated.append(match.a)
        s.advance()
        finish(s)
        self.assertEqual([event_rows(s)[p].points for p in eliminated], [3,1,1,1])
        self.assertEqual([final_places(s)[p] for p in eliminated], [(n,False) for n in range(5,9)])

    def test_group_matches_count_for_knockout_ranking(self):
        s = make('groups',16,group_count=4,qualified_count=8)
        while not s.bracket:
            for m in s.current:
                group = next(g for g in s.groups if m.a in g)
                m.finish([(2,0) if group.index(m.a)<group.index(m.b) else (0,2)])
            s.advance()
        losers = []
        for i,m in enumerate(s.current):
            top = next(s.table(j)[0].team for j,g in enumerate(s.groups) if m.a in g)
            left_top = m.a==top
            lose_a = left_top if i<2 else not left_top
            m.finish([(0,1) if lose_a else (1,0)])
            losers.append(m.a if lose_a else m.b)
        s.advance()
        finish(s)
        self.assertEqual([final_places(s)[p] for p in losers],[(5,True)]*2+[(7,True)]*2)

    def test_equal_strength_and_unchanged_seed_markers(self):
        chosen=set()
        for seed in range(24):
            s = make('groups',16,group_count=4,qualified_count=8,difficulty=6,seed=seed)
            self.assertEqual(len(s.group_seeds),4)
            for group in s.groups:
                selected, = [t for t in group if t in s.group_seeds]
                if any(t.human for t in group):
                    self.assertTrue(selected.human)
                else:
                    chosen.add(group.index(selected))
        self.assertEqual(chosen,set(range(4)))
