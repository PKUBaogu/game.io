"""两回合淘汰赛在实战、模拟与读档时使用相同的客场进球判定。"""
from itertools import product
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import pygame as pg
from Functions import Character, Config, Display, LegStats, TournamentEngine as engine
from Functions import TournamentMatch as bridge, TournamentSave as saves, TournamentUI
from Functions.TournamentSetup import Setup


def fixture(host=1, regular=False, extra=False):
    return engine.Match(engine.Team(0, 0, 1), engine.Team(1, 1), host, True, True,
                        away_goals=regular, away_goals_extra=extra)


class AwayGoalTests(unittest.TestCase):
    def test_both_host_orders_match_live_scoreboard(self):
        for host, a, b, c, d in product((1, 2), *[range(4)]*4):
            first = SimpleNamespace(home_player=host, score1=a, score2=b)
            actual = engine.Match.away_result([(a, b), (c, d)], host)
            self.assertEqual(actual, LegStats.away_winner([first], 3-host, c, d))

    def test_swap_legs_and_penalties(self):
        m = fixture(regular=True)
        for args in (((5, 4),), (None, True, (0, 0))):
            with self.assertRaises(ValueError):
                m.finish([(1, 0), (1, 2)], *args)
            self.assertFalse(m.scores)
        m.finish([(1, 0), (1, 2)])
        winner = m.a
        self.assertEqual((m.winner, m.away_winner), (winner, 1))
        m._swap()
        self.assertEqual((m.winner, m.away_winner, m.host), (winner, 2, 2))

        m = fixture(regular=True, extra=True)
        with self.assertRaises(ValueError):
            m.finish([(1, 0), (1, 2)], (5, 4), True, (1, 1))
        m.finish([(1, 0), (1, 2)], None, True, (1, 1))
        self.assertEqual(m.regulation_scores, [(1, 0), (0, 1)])
        self.assertEqual((m.winner, m.away_winner), (m.a, 1))

    def test_independent_rules_simulation_and_live_game(self):
        self.enterContext(patch.object(bridge.Character, 'select_lineup'))
        self.enterContext(patch.object(bridge.MenuAudio, 'enter'))
        stats = self.enterContext(patch.object(bridge, 'Statistics'))
        self.enterContext(patch.object(Config, 'away_goals', True))
        self.enterContext(patch.object(Config, 'away_goals_extra', False))
        for host, regular, extra, away, et_goals in product((1, 2), (False, True), (False, True), (0, 1), (0, 1)):
            # 1:0 + 0:1 两队客场进球数相同；1:0 + 1:2 先做客的球队少一个客场进球（host=1）。
            live = fixture(host, regular, extra)
            cpu = fixture(host, regular, extra)
            use_extra = not (regular and away)
            shootout = use_extra and not (extra and (away or et_goals))
            winner = 0 if shootout else host

            def play_period():
                self.assertEqual((Config.away_goals, Config.away_goals_extra), (regular, extra))
                stats.periods = [SimpleNamespace(score1=1, score2=0)]
                if Config.mode == 'Penalty':
                    stats.score1, stats.score2 = 4, 5
                else:
                    stats.score1 = stats.score2 = 1 + away + (et_goals if Config.et else 0)
                return 'Statistics'

            with patch.object(bridge.Game, 'Game', side_effect=play_period) as game:
                result = bridge.play(live.a, live.b, host, True, True, 0,
                                     away_goals=regular, away_goals_extra=extra)
                live.finish(*result)
                self.assertEqual(game.call_count, 1+use_extra+shootout)
                self.assertEqual((Config.away_goals, Config.away_goals_extra), (True, False))
            goals = [1, 0, away, 1+away, et_goals, et_goals]
            with patch.object(engine, '_goals', side_effect=goals), patch.object(engine, '_shootout', return_value=(4, 5)):
                engine._simulate(cpu, 60, Random(0))
            self.assertEqual(live, cpu)
            self.assertEqual((cpu.extra_time, bool(cpu.penalties), cpu.away_winner), (use_extra, shootout, winner))
            self.assertEqual(cpu.winner, cpu.a if winner == 1 else cpu.b)

    def test_statistics_next_action(self):
        # 终场统计从常规时间和加时两处进入时，客场进球决胜均应直接返回赛事。
        stats = bridge.Statistics
        self.enterContext(patch.multiple(Config, mode='HomeAway', mode0='HomeAway',
                                        fixture=bridge.Fixture(True, (2, 2), (1, 0), False)))
        self.enterContext(patch.multiple(stats, score1=2, score2=2, periods=()))
        self.enterContext(patch.object(Display, 'open_page', side_effect=pg.Surface))
        self.enterContext(patch.object(Display, 'mouse_pos', return_value=(0, 0)))
        key = pg.event.Event(pg.KEYDOWN, key=pg.K_RETURN)
        self.enterContext(patch.object(Display, 'events', return_value=[key]))
        self.enterContext(patch.object(stats, '_board', return_value=(pg.Surface((1050,750)), [])))
        footer = self.enterContext(patch.object(stats, '_footer', wraps=stats._footer))
        for et, winner in product((False, True), (0, 1, 2)):
            with patch.object(Config, 'et', et), patch.object(stats, 'away_winner', winner):
                stats.Statistics()
                expected = 'Continue' if winner else 'Penalty' if et else 'Extra Time'
                self.assertEqual(footer.call_args.args[2], [expected])

    def test_all_knockout_stages(self):
        for mode, champions in [('cup', None), ('groups', None), ('swiss', None), ('league_ko', None),
                                 ('swiss', 'classic'), ('swiss', 'dark'), ('swiss', 'wild')]:
            s = engine.Season(mode, 36 if champions else 8, [(0, 0)], range(50), range(50),
                              seed=1, champions=champions, home_away=True, final_two=not champions,
                              away_goals=True, away_goals_extra=True)
            if champions:
                self.assertTrue(all(m.away_goals and m.away_goals_extra for m in s.prelim))
            while not s.champion:
                for m in s.current:
                    applies = m.two_legs and m.knockout and not m.bye
                    self.assertEqual((m.away_goals, m.away_goals_extra), (applies, applies))
                if s.next_match:
                    s.record([(1, 0), (1, 2)] if s.next_match.two_legs else [(1, 0)])
                else:
                    s.advance()
            final = s.bracket[-1][0]
            self.assertEqual(final.away_goals, not champions)

    def test_custom_settings_and_save_reload(self):
        pg.font.init()
        self.enterContext(patch.object(Display, 'open_page', side_effect=pg.Surface))
        self.enterContext(patch.object(Display, 'mouse_pos', return_value=(0, 0)))
        self.enterContext(patch.object(TournamentUI, 'backdrop', return_value=pg.Surface((1050,750))))
        self.enterContext(patch.object(Character, 'characterlist', Character.characterlist[:]))
        folder = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.object(saves, 'SAVE', Path(folder)/'tournament.json'))
        setup = Setup(saves.prepare())
        for mode in ('league', 'groups', 'league_ko', 'swiss', 'cup'):
            setup.change(('mode', mode))
            setup.draw(True)
            for option in ('away_goals', 'away_goals_extra'):
                self.assertEqual(option in [key for _, key in setup.hits], mode != 'league')
                self.assertFalse(getattr(setup, option))
                if mode != 'league':
                    setup.change(option)
                    self.assertTrue(setup.entries()[0][option])
                    setup.change(option)
        setup.change(('size', 2))
        setup.change(('final', True))
        for regular, extra in ((True, False), (False, True), (False, False)):
            options, players, faces, kits = setup.entries()
            if not (regular or extra):
                for key in ('away_goals', 'away_goals_extra'):
                    options.pop(key)  # 旧版存档
            else:
                options.update(away_goals=regular, away_goals_extra=extra)
            game = saves.Progress(options, players, faces, kits, seed=17)
            if regular:
                game.update(([(1, 0), (1, 2)], None, False))
            else:
                game.update(([(1, 0), (1, 2)], None if extra else (5, 4), True, (1, 1)))
            self.assertTrue(game.save())
            restored = saves.Progress.load(faces).season
            self.assertEqual((restored.away_goals, restored.away_goals_extra), (regular, extra))
            self.assertEqual(restored.bracket, game.season.bracket)
            self.assertEqual(restored.champion, game.season.champion)
            self.assertTrue(restored.champion)
