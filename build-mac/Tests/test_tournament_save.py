"""使用临时目录读写抽签和赛果，测试不接触玩家存档。"""
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from Functions import Character as ch, TournamentSave as saves
from Functions.TournamentFaces import reserves
from Functions.TournamentSlots import completed, previews


def full_roster(case):
    """在内存中模拟玩家自己添加了足够的头像与球衣，供 36 队大签表测试。"""
    faces = saves.prepare()
    extra = reserves(ch.characterlist, max(0, 36-len(faces)))
    players = [replace(p, key=f'qa-player-{i}') for i, p in enumerate(extra)]
    case.enterContext(patch.object(ch, 'characterlist', ch.characterlist+players))
    kits = ch.shirts[:]
    while len(kits) < 36:
        i = len(kits)
        image = kits[0].image.copy()
        image.set_at((0, 0), (i, 0, 0))
        kits.append(replace(kits[0], key=f'qa-kit-{i}', image=image))
    case.enterContext(patch.object(ch, 'shirts', kits))
    return saves.prepare()


def result(season):
    m = season.next_match
    if not m:
        return None
    # 每场都保留平局，淘汰赛用点球决定胜者。
    return ([(1, 1)]*(1+m.two_legs), (4, 5) if m.knockout else None)


def history(season):
    def identity(team):
        if team is None:
            return None
        return (ch.characterlist[team.face].key, ch.shirts[team.kit].key,
                team.human, team.level, team.style)
    return [(identity(m.a), identity(m.b), m.host, m.scores, m.penalties, m.extra_time, m.forfeited_by)
            for day in season.days for m in day]


class SaveTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.enterContext(patch.object(saves, 'SAVE', Path(folder.name)/'tournament.json'))
        self.roster = ch.characterlist[:]
        self.enterContext(patch.object(ch, 'characterlist', self.roster[:]))
        self.enterContext(patch.object(ch, 'shirts', ch.shirts[:]))
        self.faces = saves.prepare()
        self.kits = list(range(len(ch.shirts)))

    def event(self, mode, size, **options):
        return saves.Progress(dict(mode=mode, size=size, home_away=True, final_two=True,
                                    head_to_head=True, seconds=60, **options),
                              [(self.faces[0], 0), (self.faces[-1], self.kits[-1])],
                              self.faces, self.kits, seed=106)

    def test_version_five_keeps_preliminary_round_and_seed_order(self):
        for mode in ('cup', 'groups'):
            options = dict(mode=mode,size=12,seconds=60,seeded=True,third_place=True,tour_rules=1)
            game = saves.Progress(options, [(self.faces[0],0)], self.faces,self.kits,seed=314)
            while not game.season.champion:
                game.update(result(game.season))
            game.data['version'] = 5
            del game.data['options']['tour_rules']
            del game.data['options']['trophy']
            self.assertTrue(game.save())
            restored = saves.Progress.load(self.faces)
            self.assertEqual(history(game.season),history(restored.season))
            self.assertTrue(restored.save())
            self.assertEqual(history(game.season),history(saves.Progress.load(self.faces).season))

    def test_advanced_draw_neutral_fields_and_trophy_restored(self):
        self.faces = full_roster(self)
        self.kits = list(range(len(ch.shirts)))
        options = dict(mode='groups',size=35,group_count=9,qualified_count=24,seconds=60,
                       seeded=True,third_place=True,random_neutral=True,neutral_layout=7,trophy=2)
        game = saves.Progress(options,[(self.faces[0],0)], self.faces,self.kits,seed=38,slot=2)
        while not game.season.champion:
            game.update(result(game.season))
            self.assertTrue(game.save())
            loaded = saves.Progress.load(self.faces,2)
            self.assertEqual(history(loaded.season),history(game.season))
            self.assertEqual(loaded.season.trophy,2)
            self.assertEqual(loaded.season.group_seeds,game.season.group_seeds)
            self.assertEqual(loaded.season.playoff_seeds,game.season.playoff_seeds)
            self.assertEqual(loaded.season.knockout_seeds,game.season.knockout_seeds)
            fields = lambda s: [m.neutral_layout for d in s.days for m in d if not m.bye]
            self.assertEqual(fields(loaded.season),fields(game.season))
            self.assertTrue(all(0 < x < len(saves.Obstacles.NAMES) for x in fields(loaded.season)))
        self.assertGreater(len(set(fields(game.season))), 1)

    def test_save_resume_and_full_replay(self):
        self.faces = full_roster(self)
        self.kits = list(range(len(ch.shirts)))
        for mode, n in (('cup', 16), ('cup', 6), ('cup', 12), ('groups', 6),
                        ('groups', 12), ('groups', 16), ('league', 36)):
            game = self.event(mode, n)
            self.assertEqual(game.season.tour_rules, 5)
            self.assertEqual(len({p.face for p in game.season.teams}), n)
            self.assertEqual(len({p.kit for p in game.season.teams}), n)
            if n >= 7:
                self.assertEqual({p.style for p in game.season.teams if not p.human}, {1, 2, 3, 4, 5})
            game.update(result(game.season))
            self.assertTrue(game.save())
            loaded = saves.Progress.load(self.faces)
            self.assertEqual(history(game.season), history(loaded.season))
            while not loaded.season.champion:
                loaded.update(result(loaded.season))
            self.assertTrue(loaded.save())
            final = saves.Progress.load(self.faces).season
            self.assertEqual(history(loaded.season), history(final))
            self.assertEqual(loaded.season.champion, final.champion)
            if mode == 'league':
                self.assertEqual(len(history(final)), 1260)
                self.assertTrue(all(r.played == 70 for r in final.table()))

    def test_slots_are_independent_and_read_legacy_slot_one(self):
        self.assertEqual(saves.slot_path(1), saves.SAVE)
        for bad in (0, 31, True, '2'):
            with self.assertRaises(ValueError):
                saves.slot_path(bad)
        original = self.event('league', 4, tour_rules=1)
        original.data['version'] = 4
        original.update(result(original.season))
        self.assertTrue(original.save())
        untouched = saves.SAVE.read_bytes()
        self.assertEqual(list(previews(self.faces)), [1])
        for slot, mode in ((2,'cup'), (3,'groups')):
            game = saves.Progress(dict(mode=mode, size=12, seconds=60, seeded=True, third_place=True,
                                       home_away=True, custom_fields=True, venues=[[3, 1]]),
                                  [(self.faces[0], 0)], self.faces, self.kits, seed=56, slot=slot)
            while not game.season.champion:
                game.update(result(game.season))
                self.assertTrue(game.save())
                resumed = saves.Progress.load(self.faces, slot)
                self.assertEqual(resumed.slot, slot)
                self.assertEqual(history(game.season), history(resumed.season))
                self.assertEqual(game.season.cpu_venues, resumed.season.cpu_venues)
                self.assertEqual(game.season.in_bronze, resumed.season.in_bronze)
            played, total = completed(game.season)
            self.assertEqual(played, total)
            self.assertIsNotNone(game.season.bronze.winner)
        entries = previews(self.faces)
        self.assertEqual([p.season.mode for p, _ in entries.values()], ['league','cup','groups'])
        self.assertEqual(history(entries[1][0].season), history(original.season))
        saves.slot_path(2).write_text('{', 'utf8')
        entries = previews(self.faces)
        self.assertIsNone(entries[2][0])
        self.assertTrue(entries[3][0].season.champion)
        self.assertTrue(entries[3][0].save())
        self.assertEqual(saves.slot_path(2).read_text('utf8'), '{')
        self.assertEqual(saves.SAVE.read_bytes(), untouched)

    def test_reload_clinched_league_plays_remaining_fixtures(self):
        game = saves.Progress(dict(mode='league', size=10, seconds=60, home_away=True),
                              [(self.faces[0], 0)], self.faces, self.kits, seed=86, slot=3)
        while not game.season.clinched and not game.season.champion:
            m = game.season.next_match
            game.update(([(2, 0) if m.a.human else (0, 2)], None))
        self.assertIsNone(game.season.champion)
        self.assertEqual(game.season.clinched.human, 1)
        self.assertTrue(game.save())
        loaded = saves.Progress.load(self.faces, 3)
        self.assertEqual(game.season.clinched, loaded.season.clinched)
        self.assertIsNotNone(loaded.season.next_match)
        while not loaded.season.champion:
            loaded.update({'forfeit': 1})
        self.assertEqual(loaded.season.champion, game.season.clinched)
        self.assertEqual(completed(loaded.season), (90, 90))
        self.assertTrue(loaded.save())
        self.assertEqual(history(loaded.season), history(saves.Progress.load(self.faces, 3).season))
        self.assertFalse(saves.SAVE.exists())

    def test_difficulty_venues_and_forfeits_survive_replay(self):
        for d in range(7):
            options = dict(mode='league', size=12, home_away=True, seconds=60, difficulty=d,
                           custom_fields=True, venues=[[3,1],[5,2]], home_advantage=False)
            game = saves.Progress(options,[(self.faces[0],0),(self.faces[1],1)],
                                  self.faces,self.kits,seed=47)
            for j in range(8):
                if j == 3:
                    game.set_home_left(False)
                m = game.season.next_match
                game.update({'forfeit':m.a.human or m.b.human})
            self.assertTrue(game.save())
            s = saves.Progress.load(self.faces).season
            self.assertEqual(history(s), history(game.season))
            self.assertEqual(s.table(),game.season.table())
            self.assertEqual(s.difficulty,d)
            self.assertFalse(s.home_advantage)
            self.assertEqual(len({s.venue(t) for t in s.teams}), s.size)
            for team in s.teams:
                bg, layout = s.venue(team)
                self.assertIn(bg, range(1, saves.Environment.bgtotal+1))
                self.assertIn(layout, range(len(saves.Obstacles.NAMES)))
                self.assertEqual(s.venue(team), game.season.venue(team))
                if team.human:
                    self.assertEqual(s.venue(team),[(3,1),(5,2)][team.human-1])

    def test_old_completed_bracket_reordered_without_changing_results(self):
        game = saves.Progress(dict(mode='cup',size=16,seconds=60,home_away=True,
                                   third_place=True,difficulty=None,tour_rules=1),
                              [(self.faces[0],0)], self.faces,self.kits,seed=11)
        while not game.season.champion:
            game.update(result(game.season))
        game.data['version'] = 3
        del game.data['options']['difficulty']
        self.assertTrue(game.save())
        def results(season):
            return [(m.winner, {m.a:m.aggregate[0],m.b:m.aggregate[1]}, (None,m.a,m.b)[m.host])
                    for day in season.days for m in day]
        loaded = saves.Progress.load(self.faces)
        self.assertEqual(results(game.season),results(loaded.season))
        self.assertTrue(loaded.save())
        replay = saves.Progress.load(self.faces)
        self.assertEqual(history(loaded.season),history(replay.season))
        for prev,day in zip(replay.season.bracket,replay.season.bracket[1:]):
            self.assertEqual([p for m in day for p in (m.a,m.b)], [m.winner for m in prev])

    def test_resume_third_place_and_extra_time(self):
        for seed in range(6):
            game = saves.Progress(dict(mode='cup', size=4, third_place=True, seconds=60),
                                  [(self.faces[0], 0)], self.faces, self.kits, seed=seed)
            m = game.season.next_match
            game.update(([(1, 2) if m.a.human else (2, 1)], None, True))
            self.assertTrue(game.save())
            loaded = saves.Progress.load(self.faces)
            self.assertTrue(loaded.season.in_bronze)
            self.assertEqual(history(game.season), history(loaded.season))
            loaded.update(([(2, 2)], (5, 4), True))
            self.assertTrue(loaded.save())
            final = saves.Progress.load(self.faces)
            self.assertTrue(final.season.in_final)
            self.assertEqual(final.season.bronze.penalties, (5, 4))
            final.update(None)
            self.assertTrue(final.save())
            self.assertEqual(history(final.season), history(saves.Progress.load(self.faces).season))

    def test_version_two_preserves_existing_draw(self):
        game = saves.Progress(dict(mode='cup', size=8, seconds=60, difficulty=None, tour_rules=1),
                              [(self.faces[0], 0)], self.faces, self.kits, seed=106)
        del game.data['options']['difficulty']
        game.data['version'] = 2
        game.update(result(game.season))
        game.season.order_bracket()
        self.assertTrue(game.save())
        loaded = saves.Progress.load(self.faces)
        self.assertFalse(loaded.season.third_place)
        self.assertEqual(history(loaded.season), history(game.season))

    def test_switch_while_playing_and_resume(self):
        game = self.event('league', 12)
        for i in range(21):
            if i % 3 == 0:
                game.set_home_left(not game.season.home_left)
            game.update(([(i % 4, i % 3)], None))
        self.assertTrue(game.save())
        resumed = saves.Progress.load(self.faces)
        self.assertFalse(resumed.season.home_left)
        self.assertEqual(history(resumed.season), history(game.season))
        ranking = resumed.season.table()
        resumed.set_home_left(True)
        self.assertEqual(resumed.season.table(), ranking)
        self.assertTrue(resumed.save())
        restored = saves.Progress.load(self.faces)
        self.assertTrue(restored.season.home_left)
        self.assertEqual(restored.season.table(), ranking)
        self.assertEqual(history(restored.season), history(resumed.season))

    def test_original_save_migrates_once(self):
        game = saves.Progress(dict(mode='league', size=6, home_away=True, legacy=True, seconds=60, tour_rules=1),
                              [(self.faces[0], 0)], self.faces, self.kits, seed=1)
        for i in range(4):
            game.update(([(i+1, 0)], None))
        del game.data['version']
        del game.data['options']['legacy']
        self.assertTrue(game.save())
        snapshot = saves.SAVE.read_bytes()
        loaded = saves.Progress.load(self.faces)
        self.assertEqual(saves.SAVE.read_bytes(), snapshot)
        self.assertTrue(loaded.season.home_left)
        self.assertEqual(loaded.season.table(), game.season.table())
        loaded.update(([(0, 2)], None))
        loaded.set_home_left(False)
        self.assertTrue(loaded.save())
        restored = saves.Progress.load(self.faces)
        self.assertEqual(history(restored.season), history(loaded.season))
        self.assertFalse(restored.season.home_left)

    def test_version_six_reorder_new_player_and_legacy_reserves(self):
        # 原有存档允许同款球衣和候补。重排名单后仍应复原旧赛果和旧身份。
        offset = len(ch.characterlist)
        ch.characterlist.extend(reserves(ch.characterlist, max(0, 36-len(self.faces))))
        self.faces.extend(range(offset, len(ch.characterlist)))
        self.kits = [0, 1]
        game = self.event('league', 36, tour_rules=2)
        game.data['version'] = 6
        del game.data['options']['tour_rules']
        for _ in range(5):
            game.update(result(game.season))
        before = history(game.season)
        self.assertTrue(game.save())
        extra = replace(self.roster[0], key='test', sides=self.roster[0].sides[::-1])
        ch.characterlist[:] = [extra]+self.roster[::-1]
        ch.shirts.reverse()
        faces = saves.prepare()
        loaded = saves.Progress.load(faces)
        self.assertEqual(loaded.season.tour_rules, 2)
        self.assertTrue(all(p.style <= 3 for p in loaded.season.teams))
        self.assertEqual(history(loaded.season), before)
        self.assertTrue(loaded.save())
        self.assertEqual(history(saves.Progress.load(faces).season), before)
        self.assertEqual(saves.prepare(), faces)

    def test_duplicate_image_and_missing_unused_player(self):
        ch.characterlist[:] = self.roster+[replace(self.roster[0], key='copy')]
        faces = saves.prepare()
        self.assertNotIn(len(self.roster), faces)
        self.faces = faces
        game = self.event('cup', 4)
        before = history(game.season)
        self.assertTrue(game.save())
        used = {p.face for p in game.season.teams}
        ch.characterlist[:] = [p for i, p in enumerate(self.roster) if i in used]
        restored = saves.Progress.load(saves.prepare())
        self.assertEqual(history(restored.season), before)
