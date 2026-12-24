"""五种赛制共同的晋级、三四名、种子和赛程重放约束。"""
import unittest
import pygame
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from Functions import TournamentSave as files, TournamentFormat as rules, TournamentRanks as ranks
from Functions.TournamentEngine import Season, STAGED
from Functions.TournamentSetup import Setup


def draw(mode, n, **options):
    return Season(mode, n, [(0,0),(1,1)], range(n), range(n), seed=849, **options)


def play(s):
    for m in s.current:
        if not m.bye:
            m.finish([(1,0)]*(1+m.two_legs))
    s.advance()


class TableKnockout(unittest.TestCase):
    def test_qualifier_range(self):
        for size in range(3,37):
            counts = rules.stage_counts(size)
            self.assertEqual(counts,tuple(i for i in (2,3,4,6,8,12,16,24,32) if i<size))
            for mode in STAGED:
                self.assertIn(draw(mode,size).qualified_count,counts)
                for k in (1,5,size,size+1):
                    with self.assertRaises(ValueError):
                        draw(mode,size,qualified_count=k)
        self.assertEqual(draw('swiss',36).qualified_count,24)
        self.assertEqual(draw('league_ko',8).qualified_count,4)

    def test_ranked_draw_and_final_order(self):
        for mode, qualified, bronze in product(STAGED,rules.stage_counts(36),(True,False)):
            n = max(qualified+1,6)
            s = draw(mode,n,qualified_count=qualified,home_away=True,third_place=bronze)
            while not s.bracket:
                play(s)
                self.assertIsNone(s.clinched)
                self.assertIsNone(s.champion)
            ranked = [r.team for r in s.table()]
            self.assertEqual(s.qualifiers(),ranked[:qualified])
            self.assertEqual({t for m in s.bracket[0] for t in (m.a,m.b) if t},set(ranked[:qualified]))
            byes = {m.a for m in s.bracket[0] if m.bye}
            self.assertEqual(byes,set(ranked[:qualified//3] if qualified%3==0 else []))
            while not s.champion:
                for m in s.current:
                    if m.two_legs:
                        self.assertEqual(m.host,2 if ranked.index(m.a)<ranked.index(m.b) else 1)
                play(s)
            self.assertEqual(s.bronze is not None,bronze)
            places=ranks.final_places(s)
            self.assertEqual(set(places),set(s.teams))
            for i in range(1,5):
                self.assertEqual(list(places.values()).count((i,False)),1)
            if qualified>=4:
                for i in range(qualified,n):
                    self.assertEqual(places[ranked[i]],(i+1,False))
            for first,second in zip(s.bracket,s.bracket[1:]):
                self.assertEqual([m.winner for m in first],[t for m in second for t in (m.a,m.b)])

    def test_swiss_36_playoff_bands(self):
        s=draw('swiss',36)
        while not s.bracket:
            play(s)
        order = s.qualifiers()
        self.assertEqual(len(order),24)
        self.assertEqual(len(s.rounds),8)
        self.assertEqual([r.played for r in s.table()],[8]*36)
        for i in range(0,16,2):
            first,second = sorted(s.current[i:i+2],key=lambda m:not m.bye)
            self.assertTrue(first.bye)
            a,b=sorted(order.index(t) for t in (second.a,second.b))
            self.assertEqual(a//2+b//2,15)
            self.assertEqual(order.index(first.a)//2+a//2,7)

    def test_no_player_star_or_special_bye(self):
        for mode in ('groups','cup'):
            for n in range(3,37):
                s=draw(mode,n,seeded=True,player_seeded=False)
                if mode=='groups':
                    self.assertEqual(len(s.group_seeds),s.group_count)
                    for pool in s.groups:
                        self.assertEqual(max(t.level for t in pool if not t.human),
                                         next(t.level for t in pool if t in s.group_seeds))
                    while not s.bracket:
                        play(s)
                    self.assertLessEqual(s.knockout_seeds,s.group_seeds)
                self.assertFalse(any(t.human for t in s.group_seeds|s.knockout_seeds))
        draws=[Season('cup',12,[(0,0)],range(12),range(12),seed=seed,seeded=True,player_seeded=False)
               for seed in range(32)]
        self.assertTrue(any(s.next_match for s in draws))

    def test_bronze_points_then_head_to_head(self):
        s=draw('league_ko',5,qualified_count=4)
        a,b,c,d,e=s.teams
        for day in s.rounds:
            for m in day:
                left,right=m.a,m.b
                # a 胜 b，b 大胜 c，c 胜 a。a 与 b 积分相同，净胜球与交锋次序相反。
                if {left,right} <= {a,b,c}:
                    win,loss=next(pair for pair in [(a,b),(b,c),(c,a)] if set(pair)=={left,right})
                    goals=5 if win==b else 1
                    score=(goals,0) if win==left else (0,goals)
                else:
                    score=(1,0) if s.teams.index(left)<s.teams.index(right) else (0,1)
                m.finish([score])
        for _ in s.rounds:
            s.advance()
        for match, teams in zip(s.current,[(a,c),(b,d)]):
            match.a,match.b=teams
            match.finish([(0,1)])
        s.advance()
        play(s)
        self.assertEqual(ranks.final_places(s)[b], (3,False))
        s.head_to_head=True
        self.assertEqual(ranks.final_places(s)[a], (3,False))
        s.bracket[0][1].scores=[(0,0)]
        s.bracket[0][1].penalties=(0,1)
        self.assertEqual(ranks.final_places(s)[b], (3,False))

    def test_save_through_draw_and_finish(self):
        pygame.init()
        with TemporaryDirectory() as tmp, patch.object(files,'SAVE',Path(tmp)/'tournament.json'):
            faces=files.prepare()
            for mode in (*STAGED,'cup','groups'):
                setup=Setup(faces)
                setup.change(('mode',mode))
                setup.change(('size',8))
                setup.player_seeded=False
                setup.change(('players',2))
                setup.third_place=True
                if mode in STAGED:
                    setup.change(('qualified_count',6))
                game=files.Progress(*setup.entries(),seed=123,slot=30)
                s=game.season
                if mode=='swiss':
                    game.set_home_left(False)
                while not s.champion:
                    m=s.next_match
                    game.update(([(1,0)]*(1+m.two_legs),None) if m else None)
                    if s.bracket:
                        self.assertTrue(game.save())
                        restored=files.Progress.load(faces,30).season
                        self.assertEqual(s.days,restored.days)
                        self.assertEqual(s.pots,restored.pots)
                txt=Path(tmp)/'finished.txt'
                game.export_txt(txt)
                copy=files.Progress.import_txt(faces,txt,slot=1)
                self.assertEqual(ranks.final_places(copy.season),ranks.final_places(s))
                self.assertEqual(copy.season.knockout_seeds,s.knockout_seeds)
                self.assertEqual(copy.season.days,s.days)
