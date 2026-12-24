"""瑞士轮分档、对阵、主客配额、轮空和存档种子重演。"""
from collections import Counter
from random import Random
import unittest

from Functions.TournamentEngine import Team
from Functions.TournamentSwiss import draw


class SwissDrawTests(unittest.TestCase):
    @staticmethod
    def teams(size):
        return [Team(i, i, human=i+1 if i < 2 else 0, level=1+i%5) for i in range(size)]

    def test_36_teams_each_host_and_visit_every_pot(self):
        teams = self.teams(36)
        for seed in range(40):
            with self.subTest(seed=seed):
                pots, days = draw(teams, Random(seed))
                self.assertEqual([len(p) for p in pots], [9]*4)
                self.assertEqual([len(d) for d in days], [18]*8)
                self.assertTrue(set(teams[:2]).issubset(pots[0]))
                for team in teams:
                    home = [b for games in days for a,b in games if a == team]
                    away = [a for games in days for a,b in games if b == team]
                    self.assertEqual(len(set(home + away)), 8)
                    self.assertNotIn(team, home + away)
                    for pot in pots:
                        self.assertEqual(sum(b in pot for b in home), 1)
                        self.assertEqual(sum(a in pot for a in away), 1)

    def test_every_size_and_bye_count(self):
        for size in range(3,37):
            teams = self.teams(size)
            matches = min(8, (size-1)//2*2)
            for seed in (0,1,28,71,112):
                with self.subTest(size=size, seed=seed):
                    pots, days = draw(teams, Random(seed))
                    self.assertEqual(len(pots), min(4, size))
                    self.assertCountEqual([p for pot in pots for p in pot], teams)
                    self.assertLessEqual(max(map(len, pots))-min(map(len, pots)), 1)
                    levels = [[5 if p.human else p.level for p in pot] for pot in pots]
                    for stronger, weaker in zip(levels, levels[1:]):
                        self.assertGreaterEqual(min(stronger), max(weaker))
                    self.assertEqual(len(days), matches + size%2)
                    self.assertLessEqual(max(map(len, days))-min(map(len, days)), 1)
                    played = Counter()
                    hosts = Counter()
                    opponents = {p: set() for p in teams}
                    for day in days:
                        present = set()
                        for home,away in day:
                            self.assertNotEqual(home, away)
                            self.assertNotIn(home, present)
                            self.assertNotIn(away, present)
                            self.assertNotIn(away, opponents[home])
                            present.update((home,away))
                            hosts[home] += 1
                            opponents[home].add(away)
                            opponents[away].add(home)
                        played.update(present)
                    for team in teams:
                        self.assertEqual(played[team], matches)
                        self.assertEqual(hosts[team]*2,matches)
                        if size < 9:
                            self.assertEqual(len(opponents[team]), matches)
                        else:
                            for pot in pots:
                                total = len(opponents[team].intersection(pot))
                                self.assertLessEqual(abs(total-2), int(size%4 != 0))

    def test_deterministic_replay_and_ties(self):
        teams = [Team(i,i,level=3) for i in range(36)]
        original = teams[:]
        rng1, rng2 = Random(44), Random(44)
        self.assertEqual(draw(teams,rng1),draw(teams,rng2))
        self.assertEqual(rng1.getstate(),rng2.getstate())
        self.assertEqual(teams,original)
        pots,days = draw(teams,Random(104))
        others,fixtures = draw(teams,Random(105))
        self.assertNotEqual(set(pots[0]), set(others[0]))
        self.assertNotEqual(days,fixtures)
        self.assertEqual(teams,original)

    def test_invalid_entrants_are_rejected(self):
        for teams in (self.teams(2), self.teams(37), self.teams(3)*2):
            with self.assertRaises(ValueError):
                draw(teams,Random(1))
