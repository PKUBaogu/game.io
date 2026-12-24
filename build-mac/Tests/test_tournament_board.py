"""赛程、分组与赛后回顾的界面测试，使用内存画布和独立赛事。"""
import unittest
from unittest.mock import patch

import pygame as pg

from Functions import Character as ch, Config, Display, Language, TournamentSave, TournamentUI
from Functions.TournamentBoard import Board, WIN_FILL, active_stage, knockout_title, strength
from Functions.TournamentEngine import Season
from Functions.TournamentFaces import reserves


class BoardTests(unittest.TestCase):
    def setUp(self):
        pg.font.init()
        self.enterContext(patch.object(ch, 'characterlist', ch.characterlist[:]))
        self.enterContext(patch.object(Language, 'current', 'zh'))
        self.enterContext(patch.object(Config, 'shirt_names', False))
        self.enterContext(patch.object(Display, 'open_page', side_effect=pg.Surface))
        self.enterContext(patch.object(Display, 'mouse_pos', return_value=(0, 0)))
        self.enterContext(patch.object(Display, 'canvas_pos', side_effect=lambda p: p))
        self.enterContext(patch.object(TournamentUI, 'backdrop', return_value=pg.Surface((1050, 750))))
        self.faces = TournamentSave.prepare()
        # 只为大签表测试在内存中构造足额的名单，不改变正常抽签的人数检查。
        offset = len(ch.characterlist)
        ch.characterlist.extend(reserves(ch.characterlist, max(0,36-len(self.faces))))
        self.faces.extend(range(offset,len(ch.characterlist)))

    def season(self, mode, n, **kwargs):
        kwargs.setdefault('tour_rules', 2)  # 单件球衣的旧档，验证原有赛果仍可展示
        return Season(mode, n, [(self.faces[0], 0)], self.faces, [0], home_away=True,
                      final_two=True, seed=19, **kwargs)

    def draw(self, board):
        with patch.object(board, 'text') as text:
            board.draw()
        for i, (rect, key) in enumerate(board.hits):
            for other, action in board.hits[i+1:]:
                self.assertFalse(rect.colliderect(other), (key, action))
        return [call.args[0] for call in text.call_args_list]

    def click(self, board, key):
        box = next(r for r, action in board.hits if action == key)
        event = pg.event.Event(pg.MOUSEBUTTONDOWN, pos=box.center, button=1)
        with patch.object(Display, 'events', return_value=[event]):
            self.assertEqual(board.get_action(), key)
        board.change(key)

    def test_next_match_shirts_and_bracket_badges_follow_the_draw(self):
        season = Season('cup', 2, list(zip(self.faces, (0, 1))), self.faces,
                        range(len(ch.shirts)), seed=37, final_two=True)
        board = Board(season)
        board.begin()
        teams = [season.next_match.a, season.next_match.b]
        badges = [team.human for team in teams]
        art = TournamentUI.art
        with patch.object(board, 'kit', wraps=board.kit) as kit, \
                patch.object(art, 'player_tag', wraps=art.player_tag) as tag:
            board.footer()
            self.assertEqual([c.args[0] for c in kit.call_args_list], teams)
            self.assertEqual([c.args[1] for c in tag.call_args_list], badges)
            for width, height in ((212,51), (271,109), (178,48), (178,100)):
                tag.reset_mock()
                board.tie(season.next_match, 525, 380, width, height, (None,None))
                self.assertEqual([c.args[1] for c in tag.call_args_list], badges)
                for call in tag.call_args_list:
                    _, human, (x,y), _, w = call.args
                    self.assertEqual(board.scene.get_at((x-w//2+1,y))[:3], art.PLAYER_COLORS[human])

    def test_league_rounds_and_results(self):
        s = self.season('league', 36)
        s.record([(2, 0)])
        b = Board(s)
        b.slot = 3
        self.assertIn('存档 3', self.draw(b))
        self.click(b, ('tab', 'games'))
        self.draw(b)
        self.click(b, ('calendar', 0))
        self.draw(b)
        self.assertEqual([a[1] for _, a in b.hits if a[0] == 'jump'], list(range(70)))
        self.click(b, ('jump', 69))
        self.assertEqual(self.draw(b).count('VS'), 10)  # 九场赛程及下方玩家比赛。
        self.click(b, ('sheet', 1))
        self.assertEqual(self.draw(b).count('VS'), 10)
        self.click(b, ('today', 0))
        self.assertEqual((b.day, b.sheet), (1, 0))
        self.draw(b)
        self.click(b, ('day', -1))
        self.assertEqual(self.draw(b).count('VS'), 1)
        self.assertEqual(b.fixture_rows(), [(m, None) for m in s.rounds[0]])
        self.assertEqual(s.round_index, 1)

    def test_odd_league_idle_team_reachable_on_second_sheet(self):
        b = Board(self.season('league', 19))
        b.change(('tab', 'games'))
        self.draw(b)
        self.click(b, ('sheet', 1))
        self.assertIn('轮空', self.draw(b))
        for i, matches in enumerate(b.s.rounds):
            b.change(('jump', i))
            active = {p for m in matches for p in (m.a, m.b)}
            self.assertEqual({b.fixture_rows()[-1][0]}, set(b.s.teams)-active)

    def test_clinching_does_not_open_overview_before_last_round(self):
        s = self.season('league', 8)
        b = Board(s)
        player = next(team for team in s.teams if team.human)
        marked = 0
        while not s.champion:
            m = s.next_match
            for game in s.current:
                if game is not m:
                    game.finish([(0, 0)])
            # 锁冠后改为输球，验证后续积分仍然更新。
            wins = s.clinched is None
            s.record([(1, 0) if (m.a == player) == wins else (0, 1)])
            b.focus_round()
            if s.clinched and not s.champion:
                marked += 1
                self.assertEqual(b.tab, 'table')
                self.assertIn('提前夺冠  '+TournamentUI.name(player), self.draw(b))
                self.assertIn('play', [key for _, key in b.hits])
        self.assertGreater(marked, 1)
        self.assertEqual(b.tab, 'summary')
        self.assertEqual(s.champion, player)
        self.assertEqual(b.summary, s.table())
        self.assertEqual(b.summary[0].lost, marked)
        self.assertIn('积分', self.draw(b))

    def test_each_match_and_bye_has_its_group(self):
        for size in (4, 6, 8, 12, 16):
            b = Board(self.season('groups', size))
            b.change(('tab', 'games'))
            for i, day in enumerate(b.s.rounds):
                b.change(('jump', i))
                labels = self.draw(b)
                for j, group in enumerate(b.s.groups):
                    self.assertEqual(labels.count(chr(65+j)+' 组'), 2)
                    for m in day:
                        if m.a in group:
                            self.assertIn((m, j), b.fixture_rows())
                            self.assertIn(m.b, group)
                self.assertEqual(labels.count('轮空'), len(b.s.groups) if size in (6, 12) else 0)

    def test_wildcards_live_table_and_cutoff(self):
        s = self.season('groups', 36, group_count=9, qualified_count=24, seeded=True, third_place=True)
        b = Board(s)
        self.assertEqual((s.qualified_count, s.wildcards), (24, 6))
        while True:
            self.assertIn('最佳第3名', self.draw(b))
            self.click(b, ('tab', 'wildcard'))
            labels = self.draw(b)
            self.assertIn('小组第 3 名 · 前 6 名出线', labels)
            expected = sorted((s.table(i)[2] for i in range(9)),
                              key=lambda row: (row.points, row.gd, row.gf), reverse=True)
            self.assertEqual(b.wild_rows, expected)
            self.assertEqual(b.advancing.intersection(r.team for r in expected), {r.team for r in expected[:6]})
            self.assertEqual({b.team_groups[r.team] for r in b.wild_rows}, set(range(9)))
            if s.bracket:
                break
            if s.next_match:
                s.forfeit(1)
            else:
                s.advance()
            b.focus_round()
        self.assertEqual(b.advancing, set(s.qualifiers()))
        self.assertEqual(sum(m.bye for m in s.bracket[0]), 8)
        self.assertEqual(active_stage(s), '资格赛')
        self.click(b, ('tab', 'games'))
        self.assertIn('资格赛', self.draw(b))
        self.click(b, ('sheet', 1))
        self.draw(b)

    def test_green_rows_follow_live_qualification_places(self):
        # 六组中只取两名组头，或五组中直接录取前三名、另取一名第四名。
        for groups, count, eligible in ((6, 2, 6), (5, 16, 3), (4, 8, 0)):
            s = self.season('groups', 18, group_count=groups, qualified_count=count)
            b = Board(s)
            while True:
                self.assertEqual(len(b.wild_rows), eligible)
                expected = set(s.qualifiers())
                self.assertEqual(len(expected), count)
                self.assertEqual(b.advancing, expected)
                for group in range(groups):
                    b.group = group
                    labels = self.draw(b)
                    self.assertNotIn('前 0 名', ' '.join(map(str, labels)))
                    rows = s.table(group)
                    step = min(76, 224//len(rows))
                    for i, row in enumerate(rows):
                        color = b.scene.get_at((52, 188+step//2+i*step))[:3]
                        self.assertEqual(color == WIN_FILL, row.team in expected)
                if eligible:
                    self.click(b, ('tab', 'wildcard'))
                    self.draw(b)
                    step = min(66, 432//eligible)
                    for i, row in enumerate(b.wild_rows):
                        color = b.scene.get_at((52, 188+step//2+i*step))[:3]
                        self.assertEqual(color == WIN_FILL, i < s.wildcards)
                if s.bracket:
                    break
                if s.next_match:
                    s.forfeit(1)
                else:
                    s.advance()
                b.focus_round()
                b.change(('tab', 'table'))

    def test_unequal_groups_with_idle_days(self):
        s = self.season('groups', 17, group_count=4, qualified_count=8)
        b = Board(s)
        self.draw(b)
        self.assertNotIn(('tab', 'wildcard'), [a for _, a in b.hits])
        b.change(('tab', 'games'))
        b.change(('jump', len(s.rounds)-1))
        labels = self.draw(b)
        self.assertEqual(labels.count('该组本轮无比赛'), 3)
        self.assertEqual(labels.count('轮空'), 1)
        self.assertEqual(labels.count('A 组'), 3)
        for i in range(1, 4):
            self.assertIn((None, i), b.fixture_rows())
        while not s.bracket:
            if s.next_match:
                s.forfeit(1)
            else:
                s.advance()
        b.focus_round()
        b.change(('tab', 'table'))
        b.group = 1
        self.assertIn('该组本轮无比赛', self.draw(b))

    def test_table_and_match_pagers_are_independent(self):
        s = self.season('groups', 36, group_count=1, qualified_count=32)
        b = Board(s)
        initial = b.page
        for i in range(6):
            self.draw(b)
            self.click(b, ('page', 1))
            self.assertEqual(b.page, (initial+i+1)%6)
        self.assertEqual(len(b.group_games()), 18)
        sheets = set()
        for _ in range(9):
            sheets.add(b.group_sheet)
            self.draw(b)
            self.click(b, ('group_sheet', 1))
            self.assertEqual(b.page, initial)
        self.assertEqual(sheets, set(range(9)))

    def test_bracket_reaches_every_match_and_qualifier(self):
        for mode, n, options in (('cup', 2, {}), ('groups', 2, {}), ('cup', 3, {}),
                                 ('cup', 17, {}), ('cup', 32, {}), ('cup', 36, {}),
                                 ('groups', 36, {'group_count': 9, 'qualified_count': 24}),
                                 ('groups', 36, {'group_count': 1, 'qualified_count': 32})):
            s = self.season(mode, n, third_place=True, seeded=True, **options)
            while not s.champion:
                if s.next_match:
                    s.forfeit(1)
                else:
                    s.advance()
            b = Board(s)
            self.assertIn('积分', self.draw(b))
            self.click(b, ('tab', 'bracket'))
            self.draw(b)
            self.assertEqual(bool(b.tree_limit), s.qualified_count>16)
            self.assertEqual(b.tree_scroll, b.tree_limit//2)
            ties, labels = set(), []
            for offset in (0,b.tree_limit//2,b.tree_limit) if b.tree_limit else (0,):
                if b.tree_limit:
                    self.click(b, ('tree_scroll',offset))
                with patch.object(b, 'tie', wraps=b.tie) as tie:
                    labels.extend(self.draw(b))
                    for call in tie.call_args_list:
                        m,x,y,w,h,_ = call.args
                        if b.tree_limit:
                            self.assertLessEqual(30, x-w//2)
                            self.assertLessEqual(x+w//2, 1020)
                            self.assertLessEqual(y+h//2, 590)
                        ties.add(id(m))
            expected = [m for day in s.bracket for m in day] + ([s.bronze] if s.bronze else [])
            self.assertEqual(ties,set(map(id, expected)))
            self.assertEqual('资格赛' in labels, s.qualifying)
            if n == 2:
                self.assertEqual(len(ties), 1)
            if options.get('qualified_count') == 32:
                self.assertTrue(any('A32' in str(s) for s in labels))

    def test_wide_bracket_drag_wheel_hover_and_mirrored_paths(self):
        s = self.season('cup', 24, third_place=True, seeded=True)
        while not s.champion:
            if s.next_match:
                s.forfeit(1)
            else:
                s.advance()
        b = Board(s)
        self.draw(b)
        self.click(b, ('tab','bracket'))
        def positions():
            with patch.object(b, 'tie', wraps=b.tie) as tie:
                self.draw(b)
            return {id(m):(x,y) for m,x,y,*_ in (c.args for c in tie.call_args_list)}
        center = positions()
        final = center[id(s.bracket[-1][0])]
        left,right = [center[id(m)] for m in s.bracket[-2]]
        self.assertEqual(final[0],525)
        self.assertLess(left[0],final[0])
        self.assertEqual(left[0]+right[0],2*final[0])
        self.assertEqual(left[1],right[1])
        track = b.sliders['tree_scroll'][0]
        def gesture(*events):
            with patch.object(Display, 'events',return_value=events):
                return b.get_action()
        self.assertIsNone(gesture(pg.event.Event(pg.MOUSEBUTTONDOWN,button=1,pos=track.center),
                                  pg.event.Event(pg.MOUSEMOTION,pos=track.midleft)))
        self.assertEqual(b.drag,'tree_scroll')
        leftmost = positions()
        self.assertIn(id(s.bracket[0][0]), leftmost)
        self.assertNotIn(id(s.bracket[0][-1]), leftmost)
        action = gesture(pg.event.Event(pg.MOUSEBUTTONUP,button=1,pos=track.midright))
        self.assertEqual(action,('tree_scroll',b.tree_limit))
        b.change(action)
        rightmost = positions()
        self.assertIn(id(s.bracket[0][-1]),rightmost)
        self.assertNotIn(id(s.bracket[0][0]),rightmost)
        with patch.object(Display,'mouse_pos',return_value=rightmost[id(s.bracket[0][-1])]):
            self.draw(b)
            self.assertIsNotNone(b.hover)
        b.change(gesture(pg.event.Event(pg.MOUSEWHEEL, y=1)))
        self.assertTrue(0<b.tree_scroll<b.tree_limit)
        self.draw(b)
        self.click(b, ('tree_scroll', b.tree_limit//2))
        self.assertEqual(positions(),center)

    def test_old_byes_are_still_first_round(self):
        s = self.season('cup', 6, tour_rules=1)
        self.assertEqual(knockout_title(s.current, s), '首轮')
        self.assertEqual(active_stage(s), '杯赛 · 首轮')
        self.assertIn('轮空晋级', self.draw(Board(s)))

    def test_group_labels_precede_teams_on_played_and_bye_rows(self):
        for lang, label in (('zh', 'A 组'), ('en', 'Group A')):
            Language.current = lang
            s = self.season('groups', 12, seeded=True)
            for m in s.current:
                m.finish([(1, 0)])
            s.advance()
            b = Board(s)
            b.change(('tab', 'games'))
            b.change(('jump', 0))
            with patch.object(b, 'text') as text:
                b.draw()
            calls = [c.args[:3] for c in text.call_args_list]
            rows = [(x, y) for value, x, y in calls if value == label]
            self.assertEqual(len(rows), 2)
            for left, y in rows:
                self.assertTrue(all(x > left for value, x, cy in calls if cy == y and value != label))

    def test_seed_stars_follow_stage_and_retain_group_draw(self):
        s = self.season('groups', 12, seeded=True)
        b = Board(s)
        first = s.group_seeds

        def stars(low=144, high=635):
            with patch('Functions.TournamentBoard.seed_star') as star:
                labels = self.draw(b)
            self.assertIn('种子队', labels)
            return sum(low <= c.args[2] <= high for c in star.call_args_list)

        self.assertEqual(stars(high=412), len(first.intersection(s.groups[b.group])))
        b.change(('tab', 'games'))
        self.assertEqual(stars(), len(first))
        while not s.bracket:
            if s.next_match:
                s.forfeit(1)
            else:
                s.advance()
        b.focus_round()
        self.assertEqual(b.visible_seeds, s.knockout_seeds)
        self.assertEqual(stars(), len(s.knockout_seeds))
        b.change(('tab', 'games'))
        self.assertEqual(stars(), len(s.knockout_seeds))
        b.change(('jump', 0))
        self.assertEqual(b.visible_seeds, first)
        self.assertEqual(stars(), len(first))
        while not s.champion:
            if s.next_match:
                s.forfeit(1)
            else:
                s.advance()
        b.focus_round()
        self.assertEqual(stars(), len(first))

    def test_disabled_seeding_and_neutral_tooltip(self):
        for enabled in (False, True):
            s = Season('cup', 8, [(self.faces[0], 0)], self.faces, [0],
                       seed=19, seeded=enabled, neutral_layout=3, tour_rules=2)
            b = Board(s)
            with patch('Functions.TournamentBoard.seed_star') as star:
                labels = self.draw(b)
            self.assertEqual('种子队' in labels, enabled)
            self.assertEqual(star.called, enabled)
            m = s.next_match
            with patch.object(b, 'text') as text:
                b.tooltip(pg.Rect(25, 150, 190, 110), m)
            tooltip = [call.args[0] for call in text.call_args_list]
            self.assertIn('中立场 · 03', tooltip[-1])
            self.assertEqual('种子队' in ''.join(tooltip), enabled)

    def test_qualifying_pot_does_not_mark_a_seed(self):
        s = self.season('groups', 12, group_count=4, qualified_count=6, seeded=False)
        while not s.bracket:
            if s.next_match:
                s.forfeit(1)
            else:
                s.advance()
        b = Board(s)
        b.mouse = 100, 240
        m = next(game for game in s.current if not game.bye)
        for lang, pot, seed in [('zh', '资格赛上档', '种子'), ('en', 'Qualifying pot 1', 'Seed')]:
            Language.current = lang
            with patch.object(b, 'text') as text:
                b.tooltip(pg.Rect(25, 150, 190, 110), m)
            labels = ' '.join(call.args[0] for call in text.call_args_list)
            self.assertEqual(labels.count(pot), 1)
            self.assertNotIn(seed, labels)
            self.assertIn(b.group_places[m.a], labels)

    def test_all_finalists_and_eliminated_teams(self):
        for mode, size in (('league', 36), ('groups', 4), ('groups', 12), ('cup', 16)):
            s = self.season(mode, size, third_place=True, difficulty=6)
            while not s.champion:
                if s.next_match:
                    s.forfeit(1)
                else:
                    s.advance()
            b = Board(s)
            self.assertEqual(b.tab, 'summary')
            self.assertEqual(b.summary[0].team, s.champion)
            self.assertEqual({r.team for r in b.summary}, set(s.teams))
            legs = [pair for day in s.days for m in day for pair in m.scores]
            self.assertEqual(sum(r.played for r in b.summary), 2*len(legs))
            self.assertEqual(sum(r.gf for r in b.summary), sum(map(sum, legs)))
            labels = []
            for _ in range((size+11)//12):
                labels.extend(self.draw(b))
                b.change(('summary_page', 1))
            self.assertEqual(labels.count('非常强'), size-1)
            self.click(b, ('award', 1))
            self.assertIn(1, [r.team.human for r in b.summary[b.summary_page*12:b.summary_page*12+12]])
            if s.bracket:
                self.click(b, ('tab', 'bracket'))
                tree = self.draw(b)
                self.assertEqual(b.places[s.bronze.winner], (3, False))
                if mode == 'groups' and size == 4:
                    self.assertTrue({'A1', 'A2', 'A3', 'A4'}.issubset(tree))

    def test_bracket_tooltip_has_venues_but_no_tactics(self):
        s = self.season('cup', 4, custom_fields=True, venues=[(1, 1)])
        b = Board(s)
        m = next(m for m in s.current if not m.a.human and not m.b.human)
        # 旧档已踢完的半决赛仍显示当时的定制主场，不能事后更换为新版专用球场。
        m.finish([(1, 0), (1, 0)])
        b.mouse = 100, 200
        with patch.object(s, 'venue', side_effect=[(1, 1), (8, 0)]) as venue, patch.object(b, 'text') as text:
            b.tooltip(pg.Rect(25, 150, 190, 110), m)
        teams = [call.args[0] for call in venue.call_args_list]
        self.assertEqual(teams, [m.a, m.b] if m.host == 1 else [m.b, m.a])
        labels = [call.args[0] for call in text.call_args_list]
        self.assertIn(Language.tr('Day {}', 1), labels[-2])
        self.assertIn(Language.tr('Night {}', 4), labels[-1])
        self.assertNotIn('CPU ·', str(labels))
        self.assertNotIn('强度', str(labels))

    def test_bracket_tooltip_lists_shirt_name_only_once(self):
        s = self.season('cup', 24)
        b = Board(s)
        m = next(game for game in s.current if not game.bye)
        b.mouse = 105, 290
        shirt = ch.shirts[m.a.kit].display_name
        with patch.object(Config, 'shirt_names', True), patch.object(b, 'text') as text:
            b.tooltip(pg.Rect(25, 150, 178, 48), m)
        self.assertEqual(text.call_args_list[0].args[0].count(shirt), 1)

    def test_legacy_strength(self):
        s = self.season('league', 6, difficulty=None)
        Language.current = 'en'
        self.assertEqual(strength(next(p for p in s.teams if not p.human), s), 'Classic')
