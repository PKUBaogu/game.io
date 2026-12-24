"""用虚拟事件检查比赛设置、签表和站位选项，不读写实际赛事进度。"""
import unittest
from dataclasses import replace
from unittest.mock import patch

import pygame as pg

from Functions import Character as ch, Config, Display, Environment, Language, Obstacles
from Functions import Tournament, TournamentFormat, TournamentSave, TournamentUI, TournamentVenue
from Functions.TournamentBoard import Board
from Functions.TournamentSetup import Setup
from Tests.test_tournament_save import full_roster


class InterfaceTests(unittest.TestCase):
    def setUp(self):
        pg.font.init()
        self.enterContext(patch.object(ch, 'characterlist', ch.characterlist[:]))
        self.enterContext(patch.object(Language, 'current', 'zh'))
        self.enterContext(patch.object(Display, 'open_page', side_effect=pg.Surface))
        self.enterContext(patch.object(Display, 'mouse_pos', return_value=(0, 0)))
        self.enterContext(patch.object(Display, 'canvas_pos', side_effect=lambda p: p))
        self.enterContext(patch.object(TournamentUI, 'backdrop', return_value=pg.Surface((1050,750))))
        self.setup = Setup(TournamentSave.prepare())

    def act(self, page, *events):
        with patch.object(Display, 'events', return_value=events):
            return page.get_action()

    def click(self, page, action):
        rect = next(rect for rect, key in page.hits if key == action)
        event = pg.event.Event(pg.MOUSEBUTTONDOWN, pos=rect.center, button=1)
        result = self.act(page, event)
        self.assertEqual(result, action)
        return result

    def slide(self, key, value, drag=True):
        page = self.setup
        page.draw(True, False)
        rect, choices, _ = page.sliders[key]
        x = rect.left+round(rect.width*choices.index(value)/(len(choices)-1))
        pos = x, rect.centery+12
        down = pg.event.Event(pg.MOUSEBUTTONDOWN, pos=rect.center if drag else pos, button=1)
        up = pg.event.Event(pg.MOUSEBUTTONUP, pos=pos, button=1)
        if drag:
            motion = pg.event.Event(pg.MOUSEMOTION, pos=pos)
            self.assertIsNone(self.act(page, down, motion))
            page.draw(True, False)
            self.assertEqual(page.drag, key)
            result = self.act(page, up)
        else:
            result = self.act(page, down, up)
        self.assertEqual(result, (key, value))
        page.change(result)

    def test_rules_before_players_and_filtered_faces(self):
        q = self.setup
        self.assertEqual(q.sizes, dict(cup=16, groups=16, league=8, league_ko=8, swiss=16))
        self.assertEqual((q.group_count, q.qualified_count), (4, 8))
        q.draw(True, False)
        self.assertEqual(self.click(q, 'resume'), 'resume')
        q.draw(True, True)
        self.assertEqual(q.default, 'players')
        self.assertEqual(self.click(q, 'players'), 'players')
        self.assertEqual(self.click(q, 'resume'), 'resume')
        q.draw(False, True)
        self.assertEqual(q.default, 'draw')
        self.assertNotIn('resume', [a for _, a in q.hits])
        self.assertEqual(self.click(q, 'draw'), 'draw')
        self.assertFalse(any(ch.characterlist[i].key.startswith(('reserve-', 'club-')) for i in q.faces))
        self.assertEqual(q.faces, TournamentSave.prepare())
        self.assertFalse(hasattr(q, 'spares'))
        self.assertEqual(q.resource_error(), '')
        options, players, pool, kits = q.entries()
        self.assertEqual(pool, q.faces)
        self.assertTrue(all(i in q.faces for i, _ in players))

    def test_shortages_block_draw_without_new_faces_or_repeat_kits(self):
        base = ch.characterlist[:]
        for mode in ('cup', 'league', 'groups'):
            for faces, kits, warning in ((3, 4, '没有足够的人物形象'), (4, 3, '没有足够的球衣')):
                with patch.object(ch, 'shirts', ch.shirts[:kits]):
                    q = Setup(self.setup.faces[:faces])
                    q.change(('mode', mode))
                    q.change(('size', 4))
                    self.assertEqual(q.resource_error(), warning)
                    with self.assertRaises(ValueError):
                        q.entries()
                    with patch.object(Language, 'current', 'en'):
                        self.assertTrue(q.resource_error())
                        self.assertNotEqual(q.resource_error(), warning)
                    q.change(('size', 3))
                    self.assertEqual(q.resource_error(), '')
                    season = TournamentSave.Progress(*q.entries(), seed=82).season
                    self.assertEqual(len({p.face for p in season.teams}), 3)
                    self.assertEqual(len({p.kit for p in season.teams}), 3)
        self.assertEqual(ch.characterlist, base)

    def test_two_humans_swap_shirts_and_distinct_cpu_kits(self):
        q = self.setup
        q.change(('players', 2))
        original = q.outfits[:]
        for side in (1, 0):
            q.change(('side', side))
            other = q.outfits[1-side]
            q.kit_page = q.kits.index(other)//12
            q.draw(False)
            q.change(self.click(q, ('kit', other)))
            self.assertEqual(q.outfits, original[::-1] if side == 1 else original)
            game = TournamentSave.Progress(*q.entries(), seed=190)
            self.assertEqual(game.season.tour_rules, 5)
            self.assertEqual(len({t.kit for t in game.season.teams}), game.season.size)
            humans = {t.human:t.kit for t in game.season.teams if t.human}
            self.assertEqual(humans, {1:q.outfits[0], 2:q.outfits[1]})

    def test_custom_fields_per_player(self):
        q = self.setup
        before = (Config.home_backgrounds[:], Config.home_layouts[:])
        q.draw(True, False)
        self.assertFalse(q.has_home)
        self.assertTrue(q.home_advantage)
        self.assertFalse(q.custom_fields)
        q.change(self.click(q, ('final', True)))
        q.draw(True, False)
        self.assertTrue(q.has_home)
        q.change(self.click(q, 'home_advantage'))
        q.change(self.click(q, 'custom_fields'))
        q.venues = [[1, 0], [1, 0]]
        with patch.object(TournamentVenue, '_preview', return_value=pg.Surface((270, 177))):
            q.draw(False, False)
            q.change(self.click(q, ('stadium', -1)))
            q.change(self.click(q, ('layout', 1)))
            q.change(self.click(q, ('players', 2)))
            q.draw(False, False)
            q.change(self.click(q, ('stadium', 1)))
            q.change(self.click(q, ('layout', -1)))
            q.change(self.click(q, ('side', 0)))
            q.draw(False, False)
            self.assertEqual(q.venues[0], [Environment.bgtotal, 1])
        options = q.entries()[0]
        self.assertEqual(options['venues'], [[Environment.bgtotal, 1], [2, len(Obstacles.NAMES)-1]])
        self.assertTrue(options['custom_fields'])
        self.assertFalse(options['home_advantage'])
        self.assertEqual(before, (Config.home_backgrounds, Config.home_layouts))
        q.change(('mode', 'league'))
        self.assertFalse(q.entries()[0]['custom_fields'])
        q.change(('home', True))
        self.assertTrue(q.entries()[0]['custom_fields'])
        q.change(('players', 1))
        self.assertEqual(q.entries()[0]['venues'], [[Environment.bgtotal, 1]])

    def test_difficulty_slider(self):
        q = self.setup
        self.assertEqual(q.entries()[0]['difficulty'], 3)
        for mode in ('cup', 'groups', 'league'):
            q.change(('mode', mode))
            for value in range(7):
                self.slide('difficulty', value)
                self.assertEqual(q.entries()[0]['difficulty'], value)

    def test_neutral_picker_and_random_layout(self):
        before = Config.obstacle_layout
        with patch.object(Config, 'obstacle_layout', 3):
            q = Setup(self.setup.faces)
        self.assertEqual(q.entries()[0]['neutral_layout'], 3)
        self.assertFalse(q.entries()[0]['random_neutral'])
        with patch.object(TournamentVenue, '_preview', return_value=pg.Surface((162, 106))):
            for language in ('zh', 'en'):
                Language.current = language
                q.draw(True)
                q.change(self.click(q, 'random_neutral'))
                self.assertTrue(q.entries()[0]['random_neutral'])
                q.draw(True)
                q.change(self.click(q, 'neutral_picker'))
                q.draw(True)
                choices = [('neutral_layout', i) for i in range(len(Obstacles.NAMES))]
                self.assertEqual([a for _, a in q.hits if isinstance(a, tuple)], choices)
                self.assertNotIn('players', [a for _, a in q.hits])
                q.change(self.act(q, pg.event.Event(pg.KEYDOWN, key=pg.K_ESCAPE)))
                self.assertFalse(q.choosing_neutral)
                self.assertTrue(q.random_neutral)
                for choice in choices:
                    q.draw(True)
                    q.change(self.click(q, 'neutral_picker'))
                    q.draw(True)
                    q.change(self.click(q, choice))
                    self.assertFalse(q.choosing_neutral)
                    options = q.entries()[0]
                    self.assertEqual(options['neutral_layout'], choice[1])
                    self.assertFalse(options['random_neutral'])
        self.assertEqual(before, Config.obstacle_layout)

    def test_neutral_controls_for_all_formats(self):
        q = self.setup
        q.random_neutral = True
        for mode in ('cup', 'groups', 'league'):
            q.change(('mode', mode))
            for home in (True, False):
                for final in (True, False):
                    for third in (True, False):
                        q.home_away, q.final_two, q.third_place = home, final, third
                        q.draw(True)
                        actions = [a for _, a in q.hits]
                        expected = not home or (mode != 'league' and (not final or third))
                        for control in ('neutral_picker', 'random_neutral'):
                            self.assertEqual(control in actions, expected)
                        self.assertEqual(q.entries()[0]['random_neutral'], expected)
                        self.assertEqual('custom_fields' in actions, home or (mode != 'league' and final))
                        self.assertTrue(q.random_neutral)
                        self.assertEqual(q.default, 'players')

    def test_difficulty_endpoints_follow_language(self):
        for lang, low, high in (('zh', '傻瓜', '专家'), ('en', 'Idiot', 'Expert')):
            with patch.object(Language, 'current', lang):
                self.assertEqual(TournamentUI.difficulty_name(0), low)
                self.assertEqual(TournamentUI.difficulty_name(6), high)

    def test_team_count_and_time_sliders(self):
        q = self.setup = Setup(full_roster(self))
        for mode in ('cup', 'groups', 'league'):
            q.change(('mode', mode))
            for count in range(3 if mode == 'league' else 2, 37):
                self.slide('size', count, drag=count % 3 != 0)
                self.assertEqual(q.entries()[0]['size'], count)
            for seconds in Config.MATCH_LENGTHS:
                self.slide('time', seconds, drag=mode != 'league')
                self.assertEqual(q.entries()[0]['seconds'], seconds)

    def test_slider_steps_and_cancel(self):
        q = self.setup
        self.slide('size', 6)
        Display.mouse_pos.return_value = q.sliders['size'][0].center
        q.draw(True, False)
        q.change(self.act(q, pg.event.Event(pg.MOUSEWHEEL, y=1)))
        self.assertEqual(q.sizes['cup'], 7)
        q.draw(True, False)
        q.change(self.click(q, ('size', 8)))
        q.draw(True, False)
        down = pg.event.Event(pg.MOUSEBUTTONDOWN, pos=q.sliders['size'][0].midleft, button=1)
        escape = pg.event.Event(pg.KEYDOWN, key=pg.K_ESCAPE)
        self.assertIsNone(self.act(q, down, escape))
        self.assertIsNone(q.drag)
        self.assertEqual(q.sizes['cup'], 8)
        self.slide('time', Config.MATCH_LENGTHS[-1])
        Display.mouse_pos.return_value = q.sliders['time'][0].center
        q.draw(True, False)
        self.assertIsNone(self.act(q, pg.event.Event(pg.MOUSEWHEEL, y=1)))
        q.change(self.act(q, pg.event.Event(pg.MOUSEWHEEL, y=-1)))
        self.assertEqual(q.seconds, Config.MATCH_LENGTHS[-2])

    def test_arrow_switches(self):
        q = self.setup
        for mode in ('cup', 'groups', 'league'):
            q.change(('mode', mode))
            q.draw(True, False)
            self.assertEqual(set(q.sliders), {'size', 'time', 'difficulty'})
            for key in ('home',) if mode == 'league' else ('home', 'final'):
                for index, value in enumerate((True, False)):
                    q.draw(True, False)
                    arrows = [r for r, action in q.hits if action == (key, value)]
                    self.assertEqual(len(arrows), 2)
                    event = pg.event.Event(pg.MOUSEBUTTONDOWN, pos=arrows[index].center, button=1)
                    q.change(self.act(q, event))
                    self.assertEqual(q.home_away if key == 'home' else q.final_two, value)

    def test_seeding_and_third_place(self):
        q = self.setup
        for mode in ('cup', 'groups'):
            q.change(('mode', mode))
            for size in (4, 6, 8, 12, 16):
                q.change(('size', size))
                self.assertTrue(q.entries()[0]['seeded'])
                self.assertFalse(q.entries()[0]['third_place'])
                for action in ('third_place', 'seeded', 'third_place', 'seeded'):
                    q.draw(True, False)
                    q.change(self.click(q, action))
                    options = q.entries()[0]
                    self.assertEqual(options[action], getattr(q, action))
                    season = TournamentSave.Progress(*q.entries(), seed=1).season
                    self.assertEqual(season.third_place, options['third_place'])
                    self.assertEqual(season.seeded, options['seeded'])
        q.change(('mode', 'league'))
        q.draw(True, True)
        for key in ('seeded', 'third_place'):
            self.assertNotIn(key, [action for _, action in q.hits])
            self.assertNotIn(key, q.entries()[0])

    def test_groups_controls_do_not_overlap(self):
        q = self.setup
        q.change(('mode', 'groups'))
        q.change(('home', True))
        q.draw(True, True)
        for i, (rect, key) in enumerate(q.hits):
            for other, action in q.hits[i+1:]:
                self.assertFalse(rect.colliderect(other), (key, action))
        for action in ('seeded', 'third_place', 'home_advantage', 'custom_fields', ('rank', True)):
            q.change(self.click(q, action))
        options = q.entries()[0]
        self.assertFalse(options['seeded'])
        self.assertTrue(options['third_place'])
        self.assertTrue(options['head_to_head'])
        self.assertFalse(options['home_advantage'])
        self.assertTrue(options['custom_fields'])

    def test_two_team_final_and_three_team_entry(self):
        q = self.setup
        q.third_place = q.home_away = q.h2h = True
        for mode in ('cup', 'groups'):
            q.change(('mode', mode))
            self.slide('size', 2)
            q.draw(True)
            options = q.entries()[0]
            self.assertEqual(q.default, 'players')
            self.assertFalse(q.has_home)
            self.assertTrue(q.has_neutral)
            self.assertFalse(options['third_place'] or options['home_away'] or options['seeded'])
            if mode == 'groups':
                self.assertEqual((options['group_count'], options['qualified_count']), (0, 2))
            for key in ('third_place', 'group_rules', ('home', False), 'seeded'):
                self.assertNotIn(key, [a for _, a in q.hits])
            q.change(self.click(q, ('final', True)))
            self.assertTrue(q.has_home)
            self.assertFalse(q.has_neutral)
            for players in (1, 2):
                q.change(('players', players))
                season = TournamentSave.Progress(*q.entries(), seed=5).season
                self.assertTrue(season.in_final and season.next_match.two_legs)
                self.assertFalse(season.groups)
            self.slide('size', 3)
            q.draw(True)
            self.assertNotIn('third_place', [a for _, a in q.hits])
            self.assertFalse(q.entries()[0]['third_place'])
            self.assertTrue(q.entries()[0]['seeded'])
            self.assertFalse(q.has_neutral)
            q.change(self.click(q, ('final', False)))

    def test_group_rules_choices_cancel_and_apply(self):
        q = self.setup = Setup(full_roster(self))
        q.change(('mode', 'groups'))
        self.slide('size', 36)
        q.draw(True)
        q.change(self.click(q, 'group_rules'))
        q.draw(True)
        self.assertNotIn('players', [a for _, a in q.hits])
        self.assertEqual(q.default, 'group_apply')
        self.slide('group_count', 3)
        self.slide('qualified_count', 8)
        q.draw(True)
        q.change(self.act(q, pg.event.Event(pg.KEYDOWN, key=pg.K_ESCAPE)))
        self.assertEqual((q.group_count, q.qualified_count), (9, 24))
        q.draw(True)
        q.change(self.click(q, 'group_rules'))
        with patch.object(q, 'text') as text:
            q.draw(True)
        labels = [call.args[0] for call in text.call_args_list]
        self.assertIn('成绩最好的小组第 3 名', labels)
        self.assertIn('6 队', labels)
        self.assertIn('24 队', labels)
        self.slide('group_count', 2)
        self.slide('qualified_count', 8)
        q.draw(True)
        q.change(self.click(q, 'group_reset'))
        self.assertEqual((q.group_count, q.qualified_count), (9, 24))
        self.slide('qualified_count', 16)
        self.slide('group_count', 5)
        self.assertEqual(q.qualified_count, 16)
        q.draw(True)
        q.change(self.click(q, 'group_apply'))
        q.draw(True)
        self.assertEqual(q.default, 'players')
        season = TournamentSave.Progress(*q.entries(), seed=12).season
        self.assertEqual((season.group_count, season.direct, season.wildcards), (5, 3, 1))
        self.assertEqual(sorted(map(len, season.groups)), [7, 7, 7, 7, 8])
        self.assertEqual(season.qualified_count, 16)
        self.assertFalse(season.qualifying)

    def test_group_rules_every_size(self):
        q = self.setup = Setup(full_roster(self))
        q.change(('mode', 'groups'))
        for size in range(3, 37):
            self.slide('size', size)
            q.draw(True)
            q.change(self.click(q, 'group_rules'))
            for count in TournamentFormat.group_counts(size):
                q.change(('group_count', count))
                q.draw(True)
                allowed = tuple(n for n in (2, 3, 4, 6, 8, 12, 16, 24, 32) if n <= size)
                self.assertIn(q.qualified_count, allowed)
                self.assertEqual(q.sliders['qualified_count'][1], allowed)
                for value in allowed:
                    q.change(('qualified_count', value))
                    options = q.entries()[0]
                    self.assertEqual((options['group_count'], options['qualified_count']), (count, value))
                    self.assertNotIn('direct', options)
            q.change(self.click(q, 'group_apply'))

    def test_group_qualification_totals_and_cutoffs(self):
        q = self.setup = Setup(full_roster(self))
        q.change(('mode', 'groups'))
        for size, groups in ((18, 5), (17, 5), (36, 12), (6, 1)):
            self.slide('size', size)
            q.draw(True)
            q.change(self.click(q, 'group_rules'))
            self.slide('group_count', groups)
            q.draw(True)
            choices = q.sliders['qualified_count'][1]
            if size == 18:
                self.assertEqual(choices, (2, 3, 4, 6, 8, 12, 16))
            for total in choices:
                self.slide('qualified_count', total)
                season = TournamentSave.Progress(*q.entries(), seed=3).season
                direct, extra = divmod(total, groups)
                self.assertEqual((season.direct, season.wildcards), (direct, extra))
                rows = season.wildcard_table()
                eligible = sum(len(g) > direct for g in season.groups)
                self.assertEqual(len(rows), eligible if extra else 0)
                self.assertEqual(len(season.qualifiers()), total)
                with patch.object(q, 'text') as text:
                    q.draw(True)
                labels = [c.args[0] for c in text.call_args_list]
                self.assertNotIn('各组前 0 名', labels)
                if size == 17 and total == 16:
                    self.assertTrue(any('小组第 4 名共 2 队' in str(v) for v in labels))
            q.change(self.click(q, 'group_apply'))

    def test_default_kits_and_deleted_kits(self):
        pairs = (('Spain', 'Brazil', 'Argentina'), ('Spain', 'Brazil'), ('Argentina',), ('Brazil',))
        by_key = {shirt.key:shirt for shirt in ch.shirts}
        for names in pairs:
            with patch.object(ch, 'shirts', [by_key[name] for name in names]):
                q = Setup(self.setup.faces)
                q.change(('players', 2))
                for i, key in enumerate(('Argentina', 'Spain')):
                    self.assertIn(q.outfits[i], q.kits)
                    if key in names:
                        self.assertEqual(names[q.outfits[i]], key)
                if len(names) > 1:
                    self.assertNotEqual(*q.outfits)

    def test_duplicate_shirt_image_is_not_a_new_draw_slot(self):
        shirts = [ch.shirts[i] for i in self.setup.kits[:3]]
        copy = replace(shirts[0], key='qa-copy', image=shirts[0].image.copy())
        with patch.object(ch, 'shirts', [shirts[0], copy, *shirts[1:]]):
            q = Setup(self.setup.faces)
            self.assertEqual(q.kits, [0, 2, 3])
            q.change(('size', 4))
            self.assertEqual(q.resource_error(), '没有足够的球衣')
            q.change(('size', 3))
            q.change(('players', 2))
            season = TournamentSave.Progress(*q.entries(), seed=21).season
            self.assertEqual({t.kit for t in season.teams}, set(q.kits))

    def test_key_hints_follow_settings(self):
        for lang in ('zh', 'en'):
            Language.current = lang
            for compact in (True, False):
                for wad, shoot in ((False,False),(False,True),(True,False),(True,True)):
                    with patch.multiple(Config, single_player_keys=True, solo_wad=wad, solo_p=shoot):
                        for player in (1, 2):
                            hint = TournamentUI.keys(player, True, compact)
                            self.assertIn('W' if wad else '↑', hint)
                            self.assertIn('A D' if wad else '← →', hint)
                            self.assertIn('P' if shoot else '空格' if lang == 'zh' else 'Space', hint)
                with patch.object(Config, 'single_player_keys', False):
                    for player in (1, 2):
                        self.assertEqual(TournamentUI.keys(player, True, compact),
                                         TournamentUI.keys(player, False, compact))

    def test_league_lock_and_badges(self):
        q = self.setup
        q.change(('mode', 'league'))
        self.assertTrue(q.home_left)
        q.draw(True, False)
        q.change(self.click(q, ('home', True)))
        q.change(self.click(q, 'home_left'))
        self.assertFalse(q.home_left)
        game = TournamentSave.Progress(*q.entries(), seed=143)
        page = Board(game.season)
        for lock in (False, True):
            page.draw()
            self.assertEqual(self.click(page, 'home_left'), 'home_left')
            page.tab = 'games'
            with patch.object(page, 'text') as text:
                page.draw()
            labels = [c.args[0] for c in text.call_args_list]
            self.assertEqual('主' in labels, not lock)
            with patch.object(Tournament.TournamentMatch, 'play', return_value=None) as play, \
                    patch.object(Tournament, '_caption'):
                Tournament._play(game)
            self.assertEqual(play.call_args.kwargs['hide_home'], lock)
            self.assertEqual(play.call_args.kwargs['difficulty'], game.season.difficulty)
            page.tab = 'table'
            game.set_home_left(not lock)

    def test_byes_and_neutral_matches(self):
        for mode in ('cup', 'groups'):
            self.setup.change(('mode', mode))
            for size in (6,12):
                self.setup.change(('size', size))
                s = TournamentSave.Progress(*self.setup.entries(), seed=7).season
                page = Board(s)
                with patch.object(page, 'text') as text:
                    page.draw()
                    page.tab = 'games'
                    page.draw()
                labels = [c.args[0] for c in text.call_args_list]
                self.assertIn('轮空', labels)
                self.assertNotIn('主', labels)
                if mode == 'cup':
                    self.assertEqual(labels.count('轮空晋级'), size//3)
                else:
                    self.assertEqual(len(s.groups), size//3)
                self.assertIn('难度  中等', labels)
                self.assertFalse(any(tag in str(labels) for tag in ('非常强', '强度')))
