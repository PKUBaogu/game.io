"""欧冠赛制的完整重演、玩家出局和两种资格赛。写入仅在临时目录。"""
from collections import Counter
from random import Random
from dataclasses import replace
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import pygame as pg

from Functions import Character as ch, Config, Display, Language, TournamentSave, TournamentUI
from Functions.ChampionsRoster import ROWS
from Functions.ChampionsEngine import classic_choices
from Functions.TournamentBoard import Board, active_stage
from Functions.TournamentEngine import Season, cpu_levels
from Functions.TournamentRanks import final_places
from Functions.TournamentSlots import Slots, completed, stage_info


def season(players=(0,), seed=0, mode='classic', **kwargs):
    return Season('swiss', 36, [(i, i) for i in players], range(50), range(50),
                  champions=mode, seed=seed, **kwargs)


def result(s):
    if s.next_match:
        return {'forfeit': s.next_match.a.human or s.next_match.b.human}
    return None


class ChampionsTests(unittest.TestCase):
    def test_classic_levels_all_difficulties(self):
        styles = ('拦截', '争顶', '反击', '高压', '劲射')
        for i in range(250):
            players = [i%50, (i+1+i//50)%50][:1+i%2]
            s = season(players, seed=i, mode='classic', difficulty=i%7)
            self.assertEqual((s.player_seeded, s.trophy, s.swiss_games), (False, 1, 8))
            self.assertEqual({p.kit for p in s.entrants if p.human}, set(players))
            self.assertEqual(len(set(s.entrants)), 40)
            self.assertEqual([len(p) for p in s.pots], [9, 9, 9, 5, 8])
            self.assertEqual(s.group_seeds, frozenset(s.pots[0]))
            levels = Counter(t.level for t in s.entrants if not t.human)
            expected = cpu_levels(40-len(players), i%7, Random(f'levels/{i}'))
            self.assertEqual(levels, Counter(expected))
            for n, pot in enumerate(s.pots, 1):
                for team in pot:
                    _, _, allowed, style, pots = ROWS[team.kit]
                    self.assertIn(str(n), pots)
                    if not team.human:
                        self.assertIn(team.level, classic_choices(allowed, i%7))
                        if i%7 in (2,3,4):
                            self.assertIn('弱中强'[team.level+1-i%7], allowed)
                    if style != '随机':
                        self.assertEqual(styles[team.style-1], style)

    def test_random_pots_and_difficulties(self):
        draws = [season(seed=i, mode='dark') for i in range(100)]
        pots = {n for s in draws for n, pot in enumerate(s.pots, 1) if any(t.human for t in pot)}
        self.assertEqual(pots, {1, 2, 3, 4, 5})
        styles = {t.style for s in draws for t in s.teams if t.human}
        self.assertEqual(styles, {1, 2, 3, 4, 5})
        for d, level in ((0,1),(6,5)):
            for mode in ('classic','dark','wild'):
                s = season(seed=3, difficulty=d, mode=mode)
                self.assertTrue(all(t.level == level for t in s.teams if not t.human))
        for i, dark in enumerate(draws):
            wild = season(seed=i, mode='wild')
            self.assertEqual(wild.pots, dark.pots)
            self.assertEqual(wild.prelim, dark.prelim)

    def test_uefa_paths_and_country_draw(self):
        from Functions.ChampionsDraw import CODES
        for i in range(40):
            s = season(seed=i, mode=('classic', 'wild', 'dark')[i%3])
            while not s.bracket:
                for m in s.current:
                    self.assertNotEqual(CODES[m.a.kit], CODES[m.b.kit])
                    m.finish([(1,0)] * (2 if m.two_legs else 1))
                s.advance()
            ranking = {team: i+1 for i, team in enumerate(s.group_order())}
            halves = [s.current[:8], s.current[8:]]
            for half in halves:
                self.assertEqual({(ranking[t]-1)//2 for m in half for t in (m.a,m.b) if t}, set(range(12)))
                for m in half[::2]:
                    self.assertEqual((ranking[m.a]-1)//2 + (ranking[m.b]-1)//2, 15)
                    self.assertEqual(m.host,1)
                    m.finish([(3,0),(2,1)])
            s.advance()
            for half in (s.current[:4],s.current[4:]):
                self.assertEqual([(ranking[m.b]-1)//2 for m in half],[2,1,3,0])
                for m in half:
                    self.assertEqual((ranking[m.a]-1)//2 - (ranking[m.b]-1)//2,8)
            # 所有非种子都爆冷晋级，往后仍是下方路径次回合主场。
            while len(s.current) > 1:
                winners = []
                for m in s.current:
                    self.assertEqual(m.host, 1)
                    winners.append(m.a)
                    m.finish([(3,0),(2,1)])
                s.advance()
                self.assertEqual([t for m in s.current for t in (m.a,m.b)], winners)
            self.assertFalse(s.current[0].host or s.current[0].two_legs)

    def test_full_competition(self):
        crowded = season((28,14), seed=378, difficulty=0)
        self.assertEqual({t.kit for t in crowded.teams if t.human}, {28,14})
        self.assertEqual(len(crowded.prelim),4)
        for seed in range(20):
            s = season((37, 16), seed=seed, home_left=bool(seed%2))
            self.assertTrue(all(m.two_legs and m.host and m.knockout for m in s.prelim))
            self.assertEqual(completed(s), (0, 171))
            for m in s.prelim:
                m.finish([(1,0), (0,1)], (5,4))
            s.advance()
            self.assertFalse(s.in_prelim)
            self.assertEqual([len(p) for p in s.pots], [9]*4)
            self.assertTrue(all(m.winner in s.pots[3] for m in s.prelim))
            self.assertTrue(all(row.played == 0 for row in s.table()))
            self.assertEqual([len(day) for day in s.rounds], [18]*8)
            for team in s.teams:
                home, away = [], []
                for day in s.rounds:
                    m, = [match for match in day if team in (match.a, match.b)]
                    self.assertFalse(m.knockout or m.two_legs)
                    pair = (m.a, m.b)
                    (home if pair[m.host-1] == team else away).append(pair[1-pair.index(team)])
                self.assertEqual(len(set(home+away)), 8)
                for pot in s.pots:
                    self.assertEqual(len(set(pot).intersection(home)), 1)
                    self.assertEqual(len(set(pot).intersection(away)), 1)
            while not s.champion:
                if s.next_match:
                    s.forfeit(result(s)['forfeit'])
                else:
                    s.advance()
            self.assertEqual(completed(s), (171,171))
            self.assertEqual([sum(not m.bye for m in day) for day in s.bracket], [8,8,4,2,1])
            self.assertEqual({m.a for m in s.bracket[0] if m.bye}, set(s.group_order()[:8]))
            for day in s.bracket[:-1]:
                for m in day:
                    if not m.bye:
                        self.assertTrue(m.two_legs and m.host)
            self.assertFalse(s.bracket[-1][0].two_legs or s.bracket[-1][0].host)
            places = final_places(s)
            self.assertEqual(len(places), 40)
            self.assertTrue(all(places[m.b][0] >= 37 for m in s.prelim))

    def assets(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(TournamentSave, 'SAVE', folder/'tournament.json'))
        faces = [replace(ch.characterlist[i%len(ch.characterlist)], key=f'star-{i+1:02}')
                 for i in range(50)]
        kits = [replace(ch.shirts[i%len(ch.shirts)], key=f'test-kit-{i}') for i in range(50)]
        self.enterContext(patch.object(ch, 'characterlist', faces))
        self.enterContext(patch.object(ch, 'shirts', kits))
        return folder

    def test_tournament_save_wild_reordered_roster(self):
        folder = self.assets()
        path = folder/'test.txt'
        faces = list(reversed(range(50)))
        kits = list(range(50))
        game = TournamentSave.Progress(dict(champions='wild', seconds=60, custom_fields=True,
                                            away_goals=True, away_goals_extra=True,
                                            venues=[(1,1),(2,2)]), [(faces[45],45),(faces[0],0)],
                                       faces, kits, seed=39)
        s = game.season
        game.set_home_left(False)
        while True:
            self.assertTrue(game.save())
            game.export_txt(path)
            for replay in (TournamentSave.Progress.load([]), TournamentSave.Progress.import_txt([], path)):
                self.assertEqual(replay.season.entrants, s.entrants)
                self.assertEqual(replay.season.cpu_venues, s.cpu_venues)
                self.assertEqual(replay.season.pots, s.pots)
                self.assertEqual(replay.season.days, s.days)
            if s.champion:
                break
            game.update(result(s))
            if s.round_index == 2:
                game.set_home_left(True)
        ch.characterlist.reverse()
        ch.shirts.reverse()
        restored = TournamentSave.Progress.load([]).season
        self.assertEqual([t.face for t in restored.entrants], [49-t.face for t in s.entrants])
        self.assertEqual([t.kit for t in restored.entrants], [49-t.kit for t in s.entrants])
        self.assertEqual(restored.champion.kit, 49-s.champion.kit)

    def test_existing_classic_keeps_results_and_corrects_levels(self):
        self.assets()
        import json
        options = dict(champions='classic', ucl_rules=1, difficulty=4, avoid_country=False)
        old = TournamentSave.Progress(options, [(0,0)], list(range(50)), list(range(50)), seed=378)
        while old.season.in_prelim or old.season.round_index < 4:
            old.update(result(old.season))
        del old.data['options']['ucl_rules'], old.data['options']['avoid_country']
        def restore(game):
            return TournamentSave.Progress._restore([], 1, json.loads(json.dumps(game.data)))
        loaded = restore(old)
        self.assertEqual(loaded.season.days, old.season.days)
        self.assertIsNone(loaded.season.replay_levels)
        self.assertEqual(Counter(t.level for t in loaded.season.entrants if not t.human), {3:8,4:23,5:8})
        while not loaded.season.champion:
            loaded.update(result(loaded.season))
            self.assertEqual(restore(loaded).season.days, loaded.season.days)

    def test_seven_difficulty_bands_and_old_v2_replay(self):
        import json
        self.assets()
        counts = [(39,0,0,0,0),(27,12,0,0,0),(8,23,8,0,0),(0,8,23,8,0),
                  (0,0,8,23,8),(0,0,0,12,27),(0,0,0,0,39)]
        for mode in ('classic', 'dark', 'wild'):
            for difficulty, expected in enumerate(counts):
                s = season(seed=7,mode=mode,difficulty=difficulty)
                levels = Counter(t.level for t in s.entrants if not t.human)
                self.assertEqual(tuple(levels[n] for n in range(1,6)), expected)
        old = TournamentSave.Progress(dict(champions='classic', ucl_rules=2, difficulty=5),
                                      [(0,0)],list(range(50)),list(range(50)),seed=288)
        while old.season.round_index < 3:
            old.update(result(old.season))
        self.assertEqual(Counter(old.season.replay_levels.values()), {2:8,3:23,4:8})
        restored = TournamentSave.Progress._restore([],1,json.loads(json.dumps(old.data)))
        self.assertEqual(old.season.days, restored.season.days)
        self.assertIsNone(restored.season.replay_levels)
        self.assertEqual(Counter(t.level for t in restored.season.entrants if not t.human), {4:12,5:27})
        while not restored.season.champion:
            restored.update(result(restored.season))
        again = TournamentSave.Progress._restore([],1,json.loads(json.dumps(restored.data)))
        self.assertEqual(again.season.days, restored.season.days)

    def test_bracket_icons_winner_and_live_preview(self):
        pg.font.init()
        self.assets()
        from Functions.TournamentBoard import ADVANCED, TREE_WIDTH
        self.enterContext(patch.object(Display,'open_page',side_effect=pg.Surface))
        self.enterContext(patch.object(Display,'mouse_pos',return_value=(0,0)))
        self.enterContext(patch.object(Language,'current','zh'))
        for mode in ('league', 'league_ko', 'swiss'):
            s = Season(mode,8,[(0,0)],range(8),range(8),seed=19)
            s.record([(2,0)])
            board = Board(s)
            board.mouse = (0,0)
            with patch.object(board,'text') as text:
                board.footer()
                labels = [call.args[0] for call in text.call_args_list]
                for team in (s.next_match.a,s.next_match.b):
                    rank = next(i for i,r in enumerate(s.table(),1) if r.team==team)
                    self.assertIn(f'第{rank}名',labels)
        for n, w in ((8,224),(32,TREE_WIDTH)):
            s = Season('cup',n,[(0,0)],range(n),range(n),seed=123)
            m = s.next_match
            m.finish([(1,0)]*(1+m.two_legs))
            board = Board(s)
            board.mouse = (0,0)
            for shirts in (False,True):
                with patch.object(Config,'shirt_names',shirts), patch.object(board,'avatar') as avatar, \
                     patch.object(board,'kit') as kit, patch.object(board,'text') as text:
                    board.tie(m,300,300,w,84,(None,None))
                    self.assertEqual((kit.call_count,avatar.call_count), (2,0) if shirts else (0,2))
                    self.assertTrue(any(c.args[4]==ADVANCED for c in text.call_args_list if len(c.args)>4))

    def test_eliminated_player_and_all_board_pages(self):
        pg.font.init()
        self.assets()
        self.enterContext(patch.object(Config, 'shirt_names', True))
        self.enterContext(patch.object(Language, 'current', 'zh'))
        self.enterContext(patch.object(Display, 'open_page', side_effect=pg.Surface))
        self.enterContext(patch.object(Display, 'mouse_pos', return_value=(280, 264)))
        self.enterContext(patch.object(TournamentUI, 'backdrop', return_value=pg.Surface((1050,750))))
        seed = next(i for i in range(50) if season((49,), i).next_match)
        game = TournamentSave.Progress(dict(champions='classic'), [(49,49)], list(range(50)),
                                       list(range(50)), seed=seed)
        s = game.season
        b = Board(s)
        self.assertIn('附加赛', active_stage(s))
        self.assertIn('附加赛', stage_info(s)[0])
        b.draw()
        b.change(('tab', 'pots'))
        for _ in range(5):
            b.draw()
            b.change(('pot_page', 1))
        game.update({'forfeit':1})
        self.assertFalse(any(t.human for t in s.teams))
        self.assertTrue(any(t.human for t in s.entrants))
        while not s.champion:
            b.focus_round()
            b.draw()
            self.assertEqual(b.days[b.active_day], s.current)
            game.update(None)
        b.focus_round()
        b.change(('award', 1))
        self.assertEqual(b.summary_page, 3)
        for _ in range(4):
            b.draw()
            b.change(('summary_page', 1))
        b.change(('tab', 'games'))
        for i in range(len(s.days)):
            b.change(('jump', i))
            self.assertEqual([m for m, _ in b.fixture_rows()], s.days[i])
            b.draw()
        b.change(('calendar', 0))
        b.draw()
        Slots({1: (game, 'QA')}, False).draw()
