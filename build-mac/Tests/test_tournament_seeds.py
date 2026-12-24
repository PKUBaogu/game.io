"""验证种子签位、首轮轮空、分组及出线后的跨组抽签。"""
from itertools import product
from random import Random
import unittest

from Functions.TournamentEngine import Season, Team
from Functions.TournamentSeeds import cup_pool, group_pool, qualifier_pool


def roster(size, top, players):
    return [Team(i, 0, human=i+1 if i < players else 0,
                 level=1 if i < players else 5 if i < top else 1+i%4)
            for i in range(size)]


def ties(draw, byes):
    pool = iter(draw)
    return [[next(pool)] if i in byes else [next(pool), next(pool)]
            for i in range((len(draw)+len(byes))//2)]


class SeedTests(unittest.TestCase):
    def test_knockout_never_promotes_a_new_star(self):
        for version, places in ((1, 8), (2, 8), (3, 2), (3, 3), (3, 6), (3, 8), (3, 12), (3, 16)):
            with self.subTest(version=version, places=places):
                s = Season('groups', 16, [(0, 0)], range(16), range(16), tour_rules=version,
                           group_count=4, qualified_count=places, seeded=True,
                           third_place=True, seed=17)
                original = s.group_seeds
                self.assertEqual(len(original), 4)
                # 强制每个小组原种子都垫底，覆盖资格赛上档、轮空和季军赛。
                while not s.champion:
                    for m in s.current:
                        if m.bye or m.scores:
                            continue
                        m.finish([(0, 2) if m.a in original else (2, 0)])
                    s.advance()
                    self.assertEqual(s.group_seeds, original)
                    self.assertLessEqual(s.knockout_seeds, original)
                if places < 16:
                    self.assertFalse(s.knockout_seeds)
                else:
                    self.assertEqual(s.knockout_seeds, original)
                if places in (3, 6, 12):
                    self.assertEqual(len(s.playoff_seeds), places // 3)

    def check_balance(self, regions):
        # 每个档及以上的种子，在同一层任意两区中人数最多相差一人。
        while len(regions) > 1:
            for threshold in range(2, 6):
                counts = [sum(bool(t.human) or t.level >= threshold for t in region)
                          for region in regions]
                self.assertLessEqual(max(counts)-min(counts), 1)
            regions = [a+b for a,b in zip(regions[::2], regions[1::2])]

    def test_seeded_tournaments(self):
        for mode, size, level, players in product(('cup','groups'), (4,6,8,12,16), range(7), (1,2)):
            with self.subTest(mode=mode, size=size, difficulty=level, players=players):
                s = Season(mode, size, [(0,1),(1,2)][:players], range(18), range(18),
                           home_away=True, final_two=True, third_place=True, seeded=True,
                           difficulty=level, seed=size*10+level)
                if s.groups:
                    self.check_balance(s.groups)
                else:
                    first = s.bracket[0]
                    self.assertEqual(sum(m.bye for m in first), {6:2, 12:4}.get(size, 0))
                    if size in (6,12):
                        self.assertTrue(all(a.bye != b.bye for a,b in zip(first[::2], first[1::2])))
                    sectors = [[m.a] if m.bye else [m.a,m.b] for m in first]
                    self.assertCountEqual([t for sector in sectors for t in sector], s.teams)
                    self.check_balance(sectors)
                while not s.champion:
                    match = s.next_match
                    if match:
                        s.record([(1,0)]*(1+match.two_legs))
                    else:
                        s.advance()
                if s.groups:
                    positions = {row.team:(group, rank) for group in range(len(s.groups))
                                 for rank,row in enumerate(s.table(group)[:2])}
                    self.assertCountEqual([t for m in s.bracket[0] for t in (m.a,m.b)], list(positions))
                    for m in s.bracket[0]:
                        self.assertNotEqual(positions[m.a][1], positions[m.b][1])
                        if len(s.groups)>1:
                            self.assertNotEqual(positions[m.a][0], positions[m.b][0])
                for previous, current in zip(s.bracket, s.bracket[1:]):
                    self.assertEqual([m.winner for m in previous], [t for m in current for t in (m.a,m.b)])
                if s.groups and size == 4:
                    third, fourth = s.table()[2:]
                    self.assertEqual((s.bronze.a,s.bronze.b), (third.team,fourth.team))
                else:
                    losers = [m.b if m.a == m.winner else m.a for m in s.bracket[-2]]
                    self.assertEqual([s.bronze.a,s.bronze.b], losers)
                self.assertIs(s.champion,s.bracket[-1][0].winner)

    def test_cup_all_sizes_and_bye_patterns(self):
        for n in (4, 6, 8, 12, 16):
            vacancies = (1 << (n-1).bit_length()) - n
            for flips in product(range(2), repeat=vacancies):
                byes = {2*i+v for i,v in enumerate(flips)}
                for top, players in product(range(2, n+1), (1, 2)):
                    teams = roster(n, top, players)
                    draw = cup_pool(teams, byes, Random(top))
                    self.assertCountEqual(draw, teams)
                    self.assertEqual(draw, cup_pool(teams, byes, Random(top)))
                    self.check_balance(ties(draw, byes))

    def test_four_top_bots_plus_humans(self):
        for players, seed in product((1, 2), range(32)):
            teams = roster(16, 4+players, players)
            for draw in (cup_pool(teams, set(), Random(seed)), group_pool(teams, 4, Random(seed))):
                for start in range(0, 16, 4):
                    self.assertEqual(sum(t.level == 5 for t in draw[start:start+4]), 1)
                if players == 2:
                    self.assertEqual(sum(bool(t.human) for t in draw[:8]), 1)

    def test_groups(self):
        for n in (4, 6, 8, 12, 16):
            width = 3 if n in (6,12) else 4
            for top in range(1, n+1):
                teams = roster(n, top, 1)
                draw = group_pool(teams, width, Random(top))
                self.assertCountEqual(draw, teams)
                self.check_balance([draw[i:i+width] for i in range(0, n, width)])

    def test_qualifiers_obey_group_rules(self):
        for n in (1, 2, 4):
            teams = roster(2*n, n, 1)
            for seed in range(16):
                Random(seed).shuffle(teams)
                qualifiers = [teams[i:i+2] for i in range(0, len(teams), 2)]
                draw = qualifier_pool(qualifiers, Random(seed))
                self.assertEqual(draw, qualifier_pool(qualifiers, Random(seed)))
                self.assertCountEqual(draw[::2], teams[::2])
                self.assertCountEqual(draw[1::2], teams[1::2])
                if n > 1:
                    for first, second in zip(draw[::2], draw[1::2]):
                        self.assertNotEqual(teams.index(first)//2, teams.index(second)//2)

    def test_qualifier_draws_vary_and_keep_seeds_apart(self):
        teams = roster(8, 4, 2)
        # 两名种子是小组第一，两名种子是小组第二，存在四场各一名种子的合法签表。
        qualifiers = [[teams[i], teams[i+1]] for i in range(0, 8, 2)]
        draws = set()
        for seed in range(16):
            draw = qualifier_pool(qualifiers, Random(seed))
            draws.add(tuple(draw))
            for first, second in zip(draw[::2], draw[1::2]):
                self.assertEqual(sum(t in teams[:4] for t in (first, second)), 1)
            self.assertEqual(sum(bool(t.human) for t in draw[:4]), 1)
        self.assertGreater(len(draws), 1)
