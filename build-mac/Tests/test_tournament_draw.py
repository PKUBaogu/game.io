"""抽签预览必须复用已排定的赛程，不能改变抽签、模拟或存档。"""
import unittest
from unittest.mock import patch

import pygame as pg

from Functions import Character as ch, Display, Language, TournamentDraw, TournamentUI
from Functions.TournamentDraw import Draw
from Functions.TournamentEngine import Season
from Tests.test_tournament_save import full_roster


class DrawTests(unittest.TestCase):
    def setUp(self):
        pg.font.init()
        self.enterContext(patch.object(ch, 'characterlist', ch.characterlist[:]))
        self.enterContext(patch.object(Language, 'current', 'zh'))
        self.enterContext(patch.object(Display, 'open_page', side_effect=pg.Surface))
        self.enterContext(patch.object(Display, 'mouse_pos', return_value=(0, 0)))
        self.enterContext(patch.object(Display, 'canvas_pos', side_effect=lambda value: value))
        self.enterContext(patch.object(TournamentUI, 'backdrop', return_value=pg.Surface((1050, 750))))
        self.faces = full_roster(self)

    def season(self, mode, size, seeded=True, third_place=False, **options):
        season = Season(mode, size, [(self.faces[0], 0), (self.faces[1], 1)], self.faces,
                        range(len(ch.shirts)), seeded=seeded, seed=542, third_place=third_place,
                        home_away=True, tour_rules=3, **options)
        self.assertEqual(len({team.kit for team in season.teams}), size)
        self.assertEqual(len({team.face for team in season.teams}), size)
        return season

    def inspect_page(self, page):
        page.started -= 1500
        state = page.s._rng.getstate()
        with patch.object(page, 'text', wraps=page.text) as text, \
                patch.object(page, 'avatar', wraps=page.avatar) as avatar, \
                patch.object(page, '_team', wraps=page._team) as card, \
                patch.object(TournamentDraw, 'seed_star', wraps=TournamentDraw.seed_star) as star:
            page.draw()
        self.assertEqual(page.s._rng.getstate(), state)
        self.assertEqual(page.default, 'continue')
        self.assertEqual(page.scene.get_clip(), page.scene.get_rect())
        teams = [call.args[0] for call in avatar.call_args_list]
        boxes = [call.args[1] for call in card.call_args_list]
        for i, rect in enumerate(boxes):
            self.assertTrue(pg.Rect(25, 135, 1000, 485).contains(rect), rect)
            self.assertGreaterEqual(rect.height, 60)
            self.assertGreaterEqual(rect.width, 200)
            self.assertEqual(rect.collidelist(boxes[i+1:]), -1)
        self.assertEqual(star.call_count, len(set(teams) & page.seeds) + bool(page.seeds))
        labels = [call.args[0] for call in text.call_args_list]
        self.assertEqual('种子队' in labels, bool(page.seeds))
        return teams, labels

    def inspect_all(self, page):
        entrants, captions = [], []
        for i in range(page.pages):
            self.assertEqual(page.page, i)
            players, labels = self.inspect_page(page)
            entrants.extend(players)
            captions.extend(labels)
            if page.pages > 1:
                area = next(r for r, action in page.hits if action == ('page', 1))
                event = pg.event.Event(pg.MOUSEBUTTONDOWN, pos=area.center, button=1)
                with patch.object(Display, 'events', return_value=[event]):
                    page.change(page.get_action())
        self.assertEqual(page.page, 0)
        return entrants, captions

    def test_cup_pairs_and_byes(self):
        for n in range(2, 37):
            for seeded in (True, False):
                s = self.season('cup', n, seeded)
                page = Draw(s)
                self.assertEqual(page.pairs, [(m.a, m.b) for m in s.bracket[0]])
                self.assertEqual(page.seeds, s.knockout_seeds)
                teams, labels = self.inspect_all(page)
                self.assertCountEqual(teams, s.teams)
                self.assertEqual(labels.count('VS'), sum(not m.bye for m in s.bracket[0]))
                if s.qualifying:
                    self.assertIn('资格赛对阵', labels)
                    self.assertIn('轮空 · 直通正赛', labels)
                    self.assertEqual(page.byes, [m.a for m in s.bracket[0] if m.bye])
                    self.assertEqual(page.matches, [(m.a,m.b) for m in s.bracket[0] if not m.bye])
                elif n == 2:
                    self.assertIn('决赛', labels)
                else:
                    for half in ('上半区', '下半区'):
                        self.assertTrue(any(label.startswith(half) for label in labels))
                self.assertEqual(s.round_index, 0)

    def test_two_teams_skip_group_stage(self):
        s = self.season('groups', 2, third_place=True)
        self.assertFalse(s.groups)
        teams, labels = self.inspect_all(Draw(s))
        self.assertCountEqual(teams, s.teams)
        self.assertIn('决赛', labels)
        self.assertNotIn('三四名决赛', labels)

    def test_variable_groups_and_wildcards(self):
        for size, groups, count in ((3,1,2), (15,5,3), (18,6,2), (27,9,12), (33,9,32),
                                    (35,8,16), (35,7,16), (35,5,12), (35,3,6),
                                    (36,12,24), (36,1,32), (36,2,16), (36,4,24)):
            with self.subTest(teams=size, groups=groups, advance=count):
                s = self.season('groups', size, group_count=groups, qualified_count=count)
                page = Draw(s)
                teams, labels = self.inspect_all(page)
                self.assertEqual(teams, [t for group in s.groups for t in group])
                for i in range(groups):
                    self.assertIn(chr(65+i)+' 组', labels)
                if (size, groups) == (35, 8):
                    self.assertEqual(labels.count('5 队'), 3)
                    self.assertEqual(labels.count('4 队'), 5)
                direct, extra = divmod(count, groups)
                if not direct:
                    self.assertIn(f'成绩最好的 {extra} 个小组第一晋级', labels)
                elif extra:
                    self.assertIn(f'另取第 {direct+1} 名中成绩最好的 {extra} 队', labels)
                while not s.bracket:
                    if s.next_match:
                        s.record([(1, 0)])
                    else:
                        s.advance()
                drawn = Draw(s)
                teams, labels = self.inspect_all(drawn)
                self.assertCountEqual(teams, s.qualifiers())
                self.assertEqual(drawn.seeds, page.seeds & set(teams))
                self.assertNotIn('资格赛种子', labels)
                self.assertEqual(labels.count('资格赛上档'), len(s.playoff_seeds))
                self.assertIn(f'淘汰赛  ·  {count} 队', labels)
                for team in teams:
                    self.assertTrue(any(label.endswith(drawn.places[team]) for label in labels))

    def test_groups_and_qualifiers(self):
        for n in (4, 6, 8, 12, 16):
            for third_place in (False, True):
                s = self.season('groups', n, third_place=third_place)
                page = Draw(s)
                self.assertEqual(page.seeds, s.group_seeds)
                teams, labels = self.inspect_page(page)
                self.assertEqual(teams, [team for group in s.groups for team in group])
                for i in range(len(s.groups)):
                    self.assertIn(chr(65+i)+' 组', labels)
                while not s.bracket:
                    if s.next_match:
                        s.record([(2, 1)])
                    else:
                        s.advance()
                page = Draw(s)
                self.assertEqual(page.seeds, s.knockout_seeds)
                teams, labels = self.inspect_page(page)
                self.assertEqual(page.seeds, s.group_seeds & set(teams))
                self.assertEqual(page.pairs[-len(s.bracket[0]):], [(m.a, m.b) for m in s.bracket[0]])
                if n == 4 and third_place:
                    self.assertEqual(page.pairs[0], (s.bronze.a, s.bronze.b))
                    self.assertIn('三四名决赛', labels)
                expected = [row.team for i in range(len(s.groups))
                            for row in s.table(i)[:4 if n == 4 and third_place else 2]]
                self.assertCountEqual(teams, expected)
                for team in expected:
                    self.assertTrue(any(label.endswith(page.places[team]) for label in labels))

    def test_every_league_team_and_round_one(self):
        for n in range(3, 37):
            s = self.season('league', n)
            page = Draw(s)
            self.assertEqual(page.pairs[:n//2], [(m.a, m.b) for m in s.rounds[0]])
            entrants, labels = self.inspect_all(page)
            self.assertEqual(labels.count('轮空'), n%2)
            self.assertCountEqual(entrants, s.teams)
            self.assertEqual(page.page, 0)
            self.assertTrue(all(not m.scores for day in s.rounds for m in day))

    def test_continue_available_during_reveal(self):
        Language.current = 'en'
        page = Draw(self.season('groups', 16))
        page.draw()
        button = next(r for r, action in page.hits if action == 'continue')
        for event in (pg.event.Event(pg.MOUSEBUTTONDOWN, pos=button.center, button=1),
                      pg.event.Event(pg.KEYDOWN, key=pg.K_RETURN)):
            with patch.object(Display, 'events', return_value=[event]):
                self.assertEqual(page.get_action(), 'continue')
