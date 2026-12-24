"""在游戏目录执行 python -m unittest discover -s Tests，不读取真实键盘。"""
import unittest
from itertools import product
from unittest.mock import patch

import pygame as pg

from Functions import Config, Game, HomeBadge, MatchKeys
from Functions.TournamentMatch import Fixture


class KeyboardTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(pg.key, "get_focused", return_value=True))
        self.enterContext(patch.object(Config, 'single_player_keys', True))
        self.enterContext(patch.object(Config, 'solo_wad', False))
        self.enterContext(patch.object(Config, 'solo_p', False))

    def check_keys(self, layout, key, expected):
        """相同的键位映射应适用于按住和快速点按，包括只有 KEYDOWN 的短按。"""
        for held in (True, False):
            controls = Game.HoldInput(*layout)
            jumps = Game.JumpInput(*layout)
            jumps.attempt = lambda side, requested, *args: int(requested)
            if not held:
                event = pg.event.Event(pg.KEYDOWN, key=key)
                controls.event(event)
                jumps.event(event)
            with patch.object(MatchKeys, 'pressed', return_value={key} if held else set()):
                controls.sample(True, None)
            movement = controls.movement(controls.swapped, True)
            jumping = jumps.update(True, None, None, None, held=controls.jump_keys)
            actual = [(side, action) for side in (1, 2)
                      for action, down in zip(('left', 'right', 'shoot', 'jump'),
                                               (*movement[side-1], jumping[side-1])) if down]
            self.assertEqual(actual, expected, (layout, pg.key.name(key), held))
            if not held:
                self.assertFalse(any(any(row) for row in controls.movement(controls.swapped, True)))

    def test_one_human_either_slot_either_side(self):
        for human, side, swapped in product((1, 2), (1, 2), (True, False)):
            slots = (human, 0) if side == 1 else (0, human)
            layout = Fixture(False, (2, 2), slots, False).inputs(swapped)
            position = 3-side if swapped else side
            self.check_keys(layout, pg.K_LEFT, [(position, 'left')])
            self.check_keys(layout, pg.K_RIGHT, [(position, 'right')])
            self.check_keys(layout, pg.K_UP, [(position, 'jump')])
            self.check_keys(layout, pg.K_SPACE, [(position, 'shoot')])
            for key in (pg.K_a, pg.K_d, pg.K_w, pg.K_p):
                self.check_keys(layout, key, [])

    def test_custom_controls_both_sides_and_legs(self):
        for wad, use_p, side, swapped in product((False,True), (False,True), (1,2), (False,True)):
            Config.solo_wad, Config.solo_p = wad, use_p
            left, right, jump = (pg.K_a, pg.K_d, pg.K_w) if wad else (pg.K_LEFT, pg.K_RIGHT, pg.K_UP)
            shoot = pg.K_p if use_p else pg.K_SPACE
            active = {left:'left', right:'right', jump:'jump', shoot:'shoot'}
            position = 3-side if swapped else side
            humans = (2,0) if side == 1 else (0,2)
            tournament = Fixture(True,(2,2),humans,False).inputs(swapped)
            with patch.object(Config,'fixture',None), patch.object(Config,'controllers',[0,3] if side == 1 else [3,0]):
                ordinary = Game._input_layout(False, swapped, swapped)
            for layout in (tournament, ordinary):
                for key in MatchKeys.KeyTest.KEYS:
                    self.check_keys(layout, key, [(position,active[key])] if key in active else [])
            double = Fixture(True,(2,2),(2,1),False).inputs(swapped)
            self.check_keys(double, pg.K_SPACE, [(1 if swapped else 2,'shoot')])
            self.check_keys(double, pg.K_p, [(2 if swapped else 1,'shoot')])
            self.check_keys(double, pg.K_UP, [(2 if swapped else 1,'jump')])
            self.check_keys(double, pg.K_w, [(1 if swapped else 2,'jump')])

    def test_solo_disabled_still_follows_player_id(self):
        Config.single_player_keys = False
        for human, side, swapped in product((1, 2), (1, 2), (False, True)):
            slots = (human, 0) if side == 1 else (0, human)
            layout = Fixture(True, (2, 2), slots, False).inputs(swapped)
            position = 3-side if swapped else side
            self.assertEqual(layout[1], 0)
            for action, first, second in (('left', pg.K_a, pg.K_LEFT),
                                          ('right', pg.K_d, pg.K_RIGHT),
                                          ('jump', pg.K_w, pg.K_UP),
                                          ('shoot', pg.K_SPACE, pg.K_p)):
                self.check_keys(layout, first if human == 1 else second, [(position, action)])

    def test_normal_game_and_training(self):
        self.enterContext(patch.object(Config, 'fixture', None))
        self.enterContext(patch.object(Config, 'swap_keys', True))
        for slots in ([0, 0], [0, 3], [1, 0], [2, 3]):
            with patch.object(Config, 'controllers', slots):
                for enabled in (False, True):
                    Config.single_player_keys = enabled
                    self.assertEqual(Game._input_layout(True, False, False), (False, 0))
                    side = slots.index(0)+1 if enabled and slots.count(0) == 1 else 0
                    self.assertEqual(Game._input_layout(False, False, False), (False, side))
                    self.assertEqual(Game._input_layout(False, True, True), (False, 3-side if side else 0))
                    self.assertEqual(Game._input_layout(False, True, False), (not side, side))

    def test_humans_follow_selection_order_and_ordinary_games_unchanged(self):
        for slots, swapped in product(((1, 2), (2, 1)), (True, False)):
            layout = Fixture(True, (2, 2), slots, False).inputs(swapped)
            p1 = slots.index(1)+1
            if swapped:
                p1 = 3-p1
            for action, first, second in (('left', pg.K_a, pg.K_LEFT),
                                          ('right', pg.K_d, pg.K_RIGHT),
                                          ('jump', pg.K_w, pg.K_UP),
                                          ('shoot', pg.K_SPACE, pg.K_p)):
                self.check_keys(layout, first, [(p1, action)])
                self.check_keys(layout, second, [(3-p1, action)])
                self.check_keys((swapped,), first, [(2 if swapped else 1, action)])
                self.check_keys((swapped,), second, [(1 if swapped else 2, action)])

    def test_scoreboard_labels(self):
        with patch.object(Config, 'fixture', Fixture(False, (2, 2), (2, 0), True)), \
                patch.object(HomeBadge.art, 'label') as label, patch.object(HomeBadge, '_pitch') as icon:
            scene = pg.Surface((200, 60))
            for index in (1, 2):
                HomeBadge.identity(scene, index, 1, (100*index-50, 30), (0, 0, 0))
            self.assertEqual(scene.get_at((50,30))[:3], HomeBadge.art.PLAYER_COLORS[2])
            self.assertEqual([c.args[1] for c in label.call_args_list], ['P2', 'CPU'])
            icon.assert_not_called()
        with patch.object(Config, 'fixture', Fixture(True, (3, 3), (2, 1), False)):
            self.assertEqual([Config.side_label(i) for i in (1, 2)], ['P2', 'P1'])
        with patch.object(Config, 'fixture', None):
            self.assertEqual([Config.side_label(i) for i in (1, 2)], ['P1', 'P2'])

    def test_rolling_scores_keep_player_badges_after_switching_ends(self):
        pg.font.init()
        art = HomeBadge.art
        fixture = Fixture(True, (2, 2), (2, 1), False)
        with patch.object(Config, 'fixture', fixture), patch.object(Config, 'mode', 'Time'), \
                patch.object(Config, 'home_side', 1), patch.object(art, 'player_tag', wraps=art.player_tag) as tag:
            for swapped, expected in ((False, ['P2', 'P1']), (True, ['P1', 'P2'])):
                for elapsed in (None, .28):
                    tag.reset_mock()
                    for side in (1, 2):
                        Game.t.score_card(side, 3, 'ABC', art.MINT, elapsed, swapped)
                    self.assertEqual([c.args[1] for c in tag.call_args_list], expected)
