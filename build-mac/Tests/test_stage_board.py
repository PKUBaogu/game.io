"""两种单榜晋级赛制的抽签、赛程、积分榜和存档进度，均用内存画布。"""
import unittest
from unittest.mock import patch

import pygame as pg

from Functions import Character as ch, Config, Display, Language, TournamentUI
from Functions.TournamentBoard import Board, WIN_FILL, active_stage
from Functions.TournamentDraw import Draw
from Functions.TournamentEngine import Season, STAGED
from Functions.TournamentSlots import completed, stage_info
from Tests.test_tournament_save import full_roster


class StageBoardTests(unittest.TestCase):
    def setUp(self):
        pg.font.init()
        self.enterContext(patch.object(ch, 'characterlist', ch.characterlist[:]))
        self.enterContext(patch.object(Config, 'shirt_names', False))
        self.enterContext(patch.object(Language, 'current', 'zh'))
        self.enterContext(patch.object(Display, 'open_page', side_effect=pg.Surface))
        self.enterContext(patch.object(Display, 'mouse_pos', return_value=(0, 0)))
        self.enterContext(patch.object(TournamentUI, 'backdrop', return_value=pg.Surface((1050, 750))))
        self.faces = full_roster(self)

    def season(self, mode, size, advance, **kwargs):
        return Season(mode, size, [(self.faces[0], 0), (self.faces[1], 1)],
                      self.faces, range(len(ch.shirts)), qualified_count=advance,
                      seed=315, home_away=True, third_place=True, **kwargs)

    def advance(self, s):
        if m := s.next_match:
            s.record([(2, 0)] * (1 + m.two_legs))
        else:
            s.advance()

    def draw(self, page):
        with patch.object(page, 'text', wraps=page.text) as text:
            page.draw()
        for i, (rect, action) in enumerate(page.hits):
            for other, key in page.hits[i+1:]:
                self.assertFalse(rect.colliderect(other), (action, key))
        return [call.args[0] for call in text.call_args_list]

    def test_heading_follows_name_setting_for_all_tables_and_overviews(self):
        for mode in ('league', 'groups', *STAGED):
            options = {'group_count': 3} if mode == 'groups' else {}
            s = self.season(mode, 12, 8 if mode != 'league' else None, **options)
            board = Board(s)
            for tab in ('table', 'wildcard', 'summary'):
                if tab == 'wildcard' and mode != 'groups':
                    continue
                if tab == 'summary':
                    while not s.champion:
                        self.advance(s)
                    board.focus_round()
                board.change(('tab', tab))
                for lang, names in (('zh', ('球员', '球队')), ('en', ('Player', 'Team'))):
                    Language.current = lang
                    for i, header in enumerate(names):
                        Config.shirt_names = bool(i)
                        labels = self.draw(board)
                        self.assertIn(header, labels)
                        self.assertNotIn(names[1-i], labels)

    def test_live_cutoff_and_knockout_slots(self):
        for mode in STAGED:
            s = self.season(mode, 17, 12)
            phase = '联赛' if mode == 'league_ko' else '瑞士轮'
            prelim = '资格赛' if mode == 'league_ko' else '附加赛'
            self.assertIn(f'前 12 名晋级，前 4 名免踢{prelim}', self.draw(Draw(s)))
            self.assertEqual(stage_info(s)[0], phase)
            self.assertIn(phase, active_stage(s))
            board = Board(s)
            played, total = completed(s)
            self.assertEqual(played, 0)
            self.assertEqual(total, sum(map(len, s.rounds)) + 12)
            while True:
                board.focus_round()
                board.change(('tab', 'table'))
                rows = s.table()
                self.assertEqual(board.advancing, {r.team for r in rows[:12]})
                for page in (0, 1):
                    board.page = page
                    self.assertIn('前 12 名晋级', self.draw(board))
                    visible = rows[12*page:12*(page+1)]
                    step = min(66, 432//min(12, len(rows)))
                    for j, row in enumerate(visible):
                        color = board.scene.get_at((52, 188+step//2+j*step))[:3]
                        self.assertEqual(color == WIN_FILL, row.team in board.advancing)
                if s.bracket:
                    break
                self.advance(s)
            self.assertEqual(stage_info(s), ('淘汰赛', prelim))
            self.assertEqual(active_stage(s), prelim)
            self.assertEqual(board.round_title(len(s.rounds)), prelim)
            self.assertEqual(board.group_places, {row.team: f'#{i}' for i, row in enumerate(rows,1)})
            drawn = Draw(s)
            self.assertEqual(drawn.places, board.group_places)
            self.assertEqual(set(drawn.byes), {row.team for row in rows[:4]})
            drawn.started -= 3000
            labels = self.draw(drawn)
            self.assertIn(prelim+'对阵', labels)
            self.assertIn(prelim+'上档', labels)
            if mode == 'swiss':
                self.assertFalse(any('资格赛' in label for label in labels))
                with patch.object(Language, 'current', 'en'):
                    self.assertIn('Play-off ties', self.draw(drawn))
                    self.assertEqual(active_stage(s), 'Play-off')
            while not s.champion:
                self.advance(s)
            self.assertEqual(completed(s), (total, total))
            self.assertEqual(stage_info(s)[0], '已完赛')
            board.focus_round()
            for tab in ('table', 'bracket', 'games'):
                board.change(('tab', tab))
                self.draw(board)
            board.change(('calendar', 0))
            labels = self.draw(board)
            self.assertIn(prelim, labels)
            self.assertIn('决赛', labels)
            self.assertEqual([key[1] for _, key in board.hits if key[0] == 'jump'],
                             list(range(len(s.days))))

    def test_swiss_pots_hover_and_idle_teams(self):
        for size in (3, 17, 35, 36):
            s = self.season('swiss', size, 2)
            page = Draw(s)
            state = s._rng.getstate()
            all_teams = []
            for _ in range(page.pages):
                with patch.object(page, '_team', wraps=page._team) as cards:
                    page.started -= 1500
                    self.draw(page)
                all_teams.extend(call.args[0] for call in cards.call_args_list)
                page.change(('page', 1))
            self.assertEqual(all_teams, [team for pot in s.pots for team in pot])
            if size == 36:
                self.assertEqual(page.pages, 2)
            team = s.pots[0][0]
            with patch.object(page, 'avatar') as avatars, patch.object(page, 'text') as text:
                page._opponents(team, pg.Rect(40, 200, 218, 80))
            opponents = [m.b if team == m.a else m.a for day in s.rounds for m in day
                         if team in (m.a, m.b)]
            self.assertEqual([c.args[0] for c in avatars.call_args_list], opponents)
            self.assertEqual([c.args[0] for c in text.call_args_list].count('轮空'),
                             len(s.rounds)-len(opponents))
            self.assertEqual(s._rng.getstate(), state)
            board = Board(s)
            board.change(('tab', 'games'))
            for i, games in enumerate(s.rounds):
                board.change(('jump', i))
                self.draw(board)
                active = {t for m in games for t in (m.a, m.b)}
                idle = {item for item, _ in board.fixture_rows()[len(games):]}
                self.assertEqual(idle, set(s.teams)-active)
                self.assertEqual(board.fixture_rows()[:len(games)], [(m,None) for m in games])
