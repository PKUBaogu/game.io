"""瑞士轮签位、赛制分离、背景及加时明细的端到端约束。"""
from itertools import product
from pathlib import Path
from types import SimpleNamespace
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from Functions import Config as f, Character as ch, Environment as env, FieldArt as art, Game
from Functions import TournamentMatch as bridge, TournamentSave as saves, Tournament
from Functions.TournamentEngine import Season
from Functions.TournamentFormat import stage_counts


def swiss(n,seed=7,**options):
    return Season('swiss',n,[(0,0)],range(n),range(n),seed=seed,**options)


def advance(s):
    for m in s.current:
        if not m.bye:
            m.finish([(0,1)]*(1+m.two_legs))
    s.advance()


class SwissStages(unittest.TestCase):
    def test_seed_quarters_and_leg_order(self):
        for places, seed in product(stage_counts(36), (19,205,1234)):
            s = swiss(36,seed,qualified_count=places,final_two=True)
            while not s.bracket:
                advance(s)
            ranked=s.qualifiers()
            line=[(m.a if m.bye else m.b) for m in s.current]
            if places>=6:
                self.assertEqual(line[len(line)//4-1::len(line)//4],
                                 [ranked[i] for i in (2,1,3,0)])
            elif places==4:
                self.assertEqual([p for m in s.current for p in (m.a,m.b)],
                                 [ranked[i] for i in (2,1,3,0)])
            else:
                self.assertEqual(line[-1],ranked[0])
            while not s.champion:
                for m in s.current:
                    if not m.bye:
                        self.assertEqual(m.host, 1 if ranked.index(m.a)>ranked.index(m.b) else 2)
                advance(s)

    def test_stages_are_independent_and_home_games_equal(self):
        for n,home,two in product(range(3,37),(False,True),(True,False)):
            s=swiss(n,home_away=home,ko_home_away=two,neutral_layout=3,home_left=False)
            matches=[m for day in s.rounds for m in day]
            self.assertEqual(s.swiss_games,min(8,(n-1)//2*2))
            for t in s.teams:
                games=[m for m in matches if t in (m.a,m.b)]
                self.assertEqual(len(games),s.swiss_games)
                self.assertEqual(sum(m.host==(1 if t==m.a else 2) for m in games),s.swiss_games//2 if home else 0)
            self.assertEqual(all(m.host==0 and m.neutral_layout==3 for m in matches),not home)
            while not s.bracket:
                advance(s)
            while not s.champion:
                for m in s.current:
                    if not m.bye:
                        self.assertEqual(m.two_legs,two and not s.in_final)
                advance(s)

    def test_ordinary_and_finals_background_all_formats(self):
        for mode in ('swiss','cup','groups','league_ko','league'):
            s=Season(mode,12,[(0,0)],range(12),range(12),seed=15,home_away=True,third_place=True,
                     custom_fields=True,venues=[(4,5)],final_two=True)
            while not s.champion:
                for m in s.current:
                    if m.bye:
                        continue
                    fields=s.match_venues(m)
                    special=m.knockout and not m.qualifier and len(s.current)<=2
                    for j,t in enumerate((m.a,m.b)):
                        self.assertEqual(fields[j][0] in env.FINAL_BACKGROUNDS,special)
                        if m.host:
                            self.assertEqual(fields[j][1],s.venue(t)[1])
                            if not special:
                                self.assertEqual(fields[j],s.venue(t))
                advance(s)
        for home in (False, True):
            s=swiss(16,home_away=home)
            other=swiss(16,home_away=home)
            self.assertEqual(s.rounds,other.rounds)
            self.assertGreater(len({m.backgrounds[0] for day in s.rounds for m in day}),3)

    def test_old_draw_remains_readable(self):
        for n in (4,6,8):
            old=swiss(n,tour_rules=4)
            self.assertEqual(old.swiss_games,n-1)
            self.assertEqual(swiss(n).swiss_games,n-2)

    def test_match_data_including_extra_time_roundtrips(self):
        with TemporaryDirectory() as tmp,patch.object(saves,'SAVE',Path(tmp)/'tournament.json'):
            faces=saves.prepare()
            for two in (False,True):
                p=saves.Progress(dict(mode='cup',size=2,seconds=60,final_two=two),
                                 [(faces[0],0)],faces,list(range(len(ch.shirts))),seed=1)
                stats=SimpleNamespace(periods=[SimpleNamespace(score1=2,score2=1)])
                totals=iter([(3,3),(4,4),(5,4)])
                def run():
                    stats.score1,stats.score2=next(totals)
                    return 'Tournament'
                with patch.object(bridge,'Statistics',stats),patch.object(Game,'Game',side_effect=run), \
                     patch.object(bridge.MenuAudio,'enter'),patch.object(Tournament,'_caption'):
                    Tournament._play(p)
                self.assertTrue(p.save())
                path=Path(tmp)/'scores.txt'
                p.export_txt(path)
                for g in (p,saves.Progress.load(faces),saves.Progress.import_txt(faces,path,2)):
                    m=g.season.bracket[0][0]
                    self.assertEqual(m.regulation_scores,[(2,1),(1,2)] if two else [(3,3)])
                    self.assertEqual(m.extra_score,(1,1))
                    self.assertEqual(m.penalties,(5,4))
                    self.assertEqual(m.aggregate,(4,4))

    def test_background_and_colors_at_leg_transitions(self):
        self.addCleanup(ch.select_lineup,(ch.p1num,ch.p2num),(ch.shirtnum1,ch.shirtnum2))
        old=env.bgnum,f.home_side,f.home_advantage,f.stadium_lights
        for by_shirt,swap,advantage in product((True,False),repeat=3):
            s=swiss(8)
            a,b=s.teams[:2]
            venues=((9,1),(10,3))
            active=[]
            def frame(training,leg,first_leg=None):
                active.append((env.bgnum,f.obstacle_layout,art.home_colors(f.home_side)))
                return SimpleNamespace(score1=1,score2=1)
            with patch.multiple(f,swap_ends=swap,shirt_names=by_shirt), \
                 patch.object(bridge.MenuAudio,'enter'),patch.object(Game,'_play',side_effect=frame), \
                 patch.object(bridge,'_rounds',side_effect=Game.Game):
                bridge.play(a,b,1,True,True,0,home_advantage=advantage,venues=venues)
            colors=[(ch.shirts[t.kit] if by_shirt else ch.characterlist[t.face]).colors for t in (a,b)]
            self.assertEqual(active,[(9,1,colors[0] if advantage else None),(10,3,colors[1] if advantage else None)])
            self.assertEqual((env.bgnum,f.home_side,f.home_advantage,f.stadium_lights),old)
