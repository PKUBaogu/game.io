"""新赛制设置、出线名额和种子队的界面联动。所有修改仅在内存中。"""
import itertools
import unittest
from unittest.mock import patch

import pygame as pg

from Functions import Character as ch, Display, Language, TournamentFormat, TournamentSave, TournamentUI
from Functions.TournamentSetup import MODES, Setup
from Tests.test_tournament_save import full_roster


class StageSetupTests(unittest.TestCase):
    def setUp(self):
        pg.font.init()
        self.enterContext(patch.object(ch, 'characterlist', ch.characterlist[:]))
        self.enterContext(patch.object(Language, 'current', 'zh'))
        self.enterContext(patch.object(Display, 'open_page', side_effect=pg.Surface))
        self.enterContext(patch.object(Display, 'mouse_pos', return_value=(0, 0)))
        self.enterContext(patch.object(Display, 'canvas_pos', side_effect=lambda p: p))
        self.enterContext(patch.object(TournamentUI, 'backdrop', return_value=pg.Surface((1050, 750))))
        self.page = Setup(full_roster(self))

    def click(self, action):
        q = self.page
        q.draw(True)
        rect = next(r for r, a in q.hits if a == action)
        event = pg.event.Event(pg.MOUSEBUTTONDOWN, pos=rect.center, button=1)
        with patch.object(Display, 'events', return_value=[event]):
            result = q.get_action()
        self.assertEqual(action, result)
        q.change(result)

    def slide(self, key, value):
        q = self.page
        q.draw(True)
        rect, choices, _ = q.sliders[key]
        x = rect.left + round(rect.width*choices.index(value)/(len(choices)-1))
        pos = x, rect.centery
        start = pg.event.Event(pg.MOUSEBUTTONDOWN, pos=rect.center, button=1)
        move = pg.event.Event(pg.MOUSEMOTION, pos=pos)
        end = pg.event.Event(pg.MOUSEBUTTONUP, pos=pos, button=1)
        with patch.object(Display, 'events', return_value=[start, move]):
            self.assertIsNone(q.get_action())
        q.draw(True)  # 松开前也要根据预览队数给出有效名额。
        with patch.object(Display, 'events', return_value=[end]):
            result = q.get_action()
        self.assertEqual(result, (key, value))
        q.change(result)

    def test_qualifiers_by_team_count(self):
        q = self.page
        for mode, default_size, default_places in (('league_ko', 8, 4), ('swiss', 16, 12)):
            self.click(('mode', mode))
            self.assertEqual((q.sizes[mode], q.qualified_count), (default_size, default_places))
            for size in range(3, 37):
                self.slide('size', size)
                q.draw(True)
                choices = tuple(i for i in (2, 3, 4, 6, 8, 12, 16, 24, 32) if i < size)
                expected = (min(choices, key=lambda i: (abs(3*i-2*size), -i)) if mode == 'swiss'
                            else min(TournamentFormat.defaults(size)[1],choices[-1]))
                self.assertEqual(q.entries()[0]['qualified_count'], expected)
                if size == 3:
                    self.assertNotIn('qualified_count', q.sliders)
                    self.assertNotIn('third_place', [a for _, a in q.hits])
                else:
                    self.assertEqual(q.sliders['qualified_count'][1], choices)
            self.slide('qualified_count', 2)
            self.assertEqual(q.entries()[0]['qualified_count'], 2)
            self.slide('qualified_count', 32)
            self.assertEqual(q.entries()[0]['qualified_count'], 32)

    def test_modes_retain_their_own_qualification_totals(self):
        q = self.page
        self.click(('mode', 'league_ko'))
        self.slide('qualified_count', 6)
        self.click(('mode', 'swiss'))
        self.slide('qualified_count', 4)
        self.click(('mode', 'groups'))
        self.click('group_rules')
        self.slide('qualified_count', 16)
        self.click('group_apply')
        for mode, expected in (('swiss', 4), ('league_ko', 6), ('groups', 16)):
            self.click(('mode', mode))
            options = q.entries()[0]
            self.assertEqual(options['qualified_count'], expected)
            self.assertEqual('group_count' in options, mode == 'groups')
            self.assertEqual(TournamentSave.Progress(*q.entries(), seed=19).season.qualified_count, expected)

    def test_stage_formats_and_home_controls(self):
        q = self.page
        self.click(('mode', 'swiss'))
        q.draw(True)
        actions = [a for _, a in q.hits]
        self.assertTrue(q.home_away and q.has_home and q.has_neutral)
        self.assertFalse(q.final_two)
        self.assertNotIn(('home', False), actions)
        for key in ('home_left', 'home_advantage', 'custom_fields', 'third_place',
                    ('final', True), ('rank', True)):
            self.click(key)
        opts = q.entries()[0]
        self.assertTrue(opts['home_away'] and opts['final_two'] and opts['third_place'])
        self.assertTrue(opts['head_to_head'] and opts['custom_fields'])
        self.assertFalse(opts['home_left'] or opts['home_advantage'])
        self.assertTrue(q.has_neutral)
        self.click('third_place')
        self.assertFalse(q.has_neutral)
        self.click(('mode', 'league_ko'))
        self.assertFalse(q.home_away)
        self.click(('final', False))
        self.assertFalse(q.has_home)
        self.assertFalse(q.entries()[0]['custom_fields'])
        self.click(('home', True))
        self.assertTrue(q.has_home and q.has_neutral)
        self.assertTrue(q.entries()[0]['custom_fields'])

    def test_independent_swiss_stages(self):
        q = self.page
        self.click(('mode','swiss'))
        self.assertTrue(q.swiss_home and q.ko_home_away)
        for home, two in ((False,True),(False,False),(True,False),(True,True)):
            if q.swiss_home != home:
                self.click(('swiss_home',home))
            if q.ko_home_away != two:
                self.click(('ko_home',two))
            q.draw(True)
            options=q.entries()[0]
            self.assertEqual((options['home_away'],options['ko_home_away']),(home,two))
            self.assertEqual('home_left' in [a for r,a in q.hits],home)
            self.assertEqual(q.has_home,home or two)
            self.assertTrue(q.has_neutral)

    def test_player_seed_toggle(self):
        q = self.page
        q.change(('players', 2))
        for mode in ('cup', 'groups'):
            self.click(('mode', mode))
            self.assertTrue(q.entries()[0]['player_seeded'])
            self.click('player_seeded')
            self.assertFalse(q.entries()[0]['player_seeded'])
            season = TournamentSave.Progress(*q.entries(), seed=22).season
            seeds = season.group_seeds if mode == 'groups' else season.knockout_seeds
            self.assertTrue(seeds)
            self.assertFalse(any(t.human for t in seeds))
            self.click('seeded')
            q.draw(True)
            self.assertNotIn('player_seeded', [a for _, a in q.hits])
            self.assertFalse(q.entries()[0]['seeded'])
            self.assertTrue(q.entries()[0]['player_seeded'])  # 恢复资格赛的默认保护。
            self.click('seeded')
            self.assertFalse(q.entries()[0]['player_seeded'])
            self.click('player_seeded')
        self.click(('mode', 'cup'))
        self.click(('rank', True))
        self.assertTrue(q.entries()[0]['head_to_head'])
        for mode in ('league', 'league_ko', 'swiss'):
            self.click(('mode', mode))
            q.draw(True)
            for key in ('seeded', 'player_seeded'):
                self.assertNotIn(key, [a for _, a in q.hits])
                self.assertNotIn(key, q.entries()[0])

    def test_click_targets_do_not_overlap(self):
        q = self.page
        for language, mode in itertools.product(('zh', 'en'), MODES):
            Language.current = language
            q.change(('mode', mode))
            for home, final, bronze in itertools.product((False, True), repeat=3):
                q.home_away, q.final_two, q.third_place = home, final, bronze
                q.draw(True, 30)
                self.assertEqual(q.default, 'players')
                hits = q.hits + [(r.inflate(28, 0), key) for key, (r, _, _) in q.sliders.items()]
                for (rect, a), (other, b) in itertools.combinations(hits, 2):
                    self.assertFalse(rect.colliderect(other), (mode, a, b))
