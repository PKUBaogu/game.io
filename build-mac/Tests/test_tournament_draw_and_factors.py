"""淘汰签区、电脑属性、主客场叠加和旧赛事重放。"""
import json
from itertools import product
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from Functions import Character as ch, TournamentEngine as engine
from Functions import TournamentSave as saves
from Functions.TournamentMatch import Fixture


def all_wins(s):
    """让玩家在小组全胜，确保最高排位也能抽到不同签区。"""
    while not s.bracket:
        for m in s.current:
            m.finish([(4,0) if m.a.human else (0,4) if m.b.human else (1,1)])
        s.advance()


class DrawAndFactors(unittest.TestCase):
    def test_knockout_positions_and_fixed_progression(self):
        for mode, size, count in [('cup', 16, 16), ('cup', 12, 12),
                                  ('groups', 16, 8), ('groups', 16, 12)]:
            with self.subTest(mode=mode, size=size, qualified=count):
                starts = set()
                for seed in range(96):
                    s = engine.Season(mode,size,[(0,0)],range(16),range(16),seed=seed,
                                      seeded=True, qualified_count=count)
                    all_wins(s)
                    starts.add(next(i for i,m in enumerate(s.current) if m.a.human or m.b and m.b.human))
                    if s.qualifying:
                        self.assertTrue(any(m.bye and m.a.human for m in s.current))
                    while not s.champion:
                        day = s.current
                        for m in day:
                            if not m.bye:
                                m.finish([(2,0)])
                        s.advance()
                        if not s.champion:
                            self.assertEqual([m.winner for m in day], [t for m in s.current for t in (m.a,m.b)])
                self.assertEqual(starts, set(range(len(s.bracket[0]))))

    def test_difficulty_follows_cpu_on_either_side_and_in_return_leg(self):
        for diff, humans, swapped, home, enabled in product(
                (None,0,1,2,3,4,5,6), ((0,1),(2,0),(1,2),(0,0)), (False,True), (0,1,2), (False,True)):
            f = Fixture(True,(1,1),humans,False,difficulty=diff)
            venue = ch.venue_factors(home, enabled)
            figures = f.factors(venue,swapped)
            for i,player in enumerate(humans[::-1] if swapped else humans):
                expected = 1. if player else {0:.9, 6:1.1}.get(diff,1.)
                self.assertAlmostEqual(figures[i],venue[i]*expected)
                normal = ch.effective_stats(i+1,venue[i])
                scaled = ch.effective_stats(i+1,figures[i])
                for a,b in zip(normal,scaled):
                    self.assertAlmostEqual(a*expected,b)

    def test_both_simulated_sides_scale_with_venue(self):
        for diff, factor in ((None,1.),(0,.9),(1,1.),(5,1.),(6,1.1)):
            m = engine.Match(engine.Team(1,1),engine.Team(2,2),host=1,knockout=True,two_legs=True)
            with patch.object(engine, '_goals', side_effect=(1,1,1,1,2,1)) as goals:
                engine._simulate(m,60,Random(0),True,diff)
            self.assertTrue(m.extra_time)
            base = engine._RATES[0][0]*factor
            for call, multiplier in zip(goals.call_args_list,(1.1,.9,.9,1.1,.9/3,1.1/3)):
                self.assertAlmostEqual(call.args[0], base * multiplier)

    def test_existing_draw_and_scores_survive_upgrade_and_next_save(self):
        faces, kits = saves.prepare(), list(range(len(ch.shirts)))
        with TemporaryDirectory() as tmp, patch.object(saves,'SAVE',Path(tmp)/'tournament.json'):
            for mode, difficulty in product(('cup','league','groups'),(0,6)):
                original = saves.Progress(dict(mode=mode,size=8,seconds=60,seeded=True,
                                          difficulty=difficulty,tour_rules=3),[(faces[0],0)],faces,kits,seed=6)
                original.update(([(2,0)],None))
                original.data['version'] = 7
                saves.SAVE.write_text(json.dumps(original.data),'utf8')
                game = saves.Progress.load(faces)
                self.assertEqual(game.season.days, original.season.days)
                self.assertTrue(game.season.modern_play)
                while not game.season.champion:
                    game.update(([(3,0)],None) if game.season.next_match else None)
                self.assertTrue(game.save())
                loaded = saves.Progress.load(faces)
                self.assertEqual(loaded.season.days, game.season.days)
                self.assertEqual(loaded.events.count({'modern_play':True}),1)
