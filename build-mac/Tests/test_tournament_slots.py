"""三十个存档及 TXT 的读写、翻页、删除、覆盖确认与损坏隔离。测试只写临时目录。"""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import pygame as pg

from Functions import Character as ch, Display, Language, Tournament, TournamentSave as saves
from Functions import TournamentSlots as slots, TournamentUI


class SlotTests(unittest.TestCase):
    def setUp(self):
        pg.font.init()
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(saves, 'SAVE', self.folder/'tournament.json'))
        self.enterContext(patch.object(ch, 'characterlist', ch.characterlist[:]))
        self.faces = saves.prepare()
        self.kits = list(range(len(ch.shirts)))
        self.enterContext(patch.object(Display, 'open_page', side_effect=pg.Surface))
        self.enterContext(patch.object(Display, 'mouse_pos', return_value=(0,0)))
        self.enterContext(patch.object(Display, 'canvas_pos', side_effect=lambda xy:xy))
        self.enterContext(patch.object(Display, 'present'))
        self.enterContext(patch.object(TournamentUI, 'backdrop', return_value=pg.Surface((1050,750))))
        self.enterContext(patch.object(Language, 'current', 'zh'))

    def game(self, slot=1, mode='league'):
        settings = dict(mode=mode, size=8, seconds=60, home_away=True, seeded=True,
                        third_place=True, difficulty=4, trophy=2, random_neutral=True)
        g = saves.Progress(settings, [(self.faces[0],0),(self.faces[1],1)], self.faces,self.kits,
                           seed=slot*876,slot=slot)
        self.assertTrue(g.save())
        return g

    def test_stage_tracks_saved_rounds_knockout_bronze_and_finish(self):
        for mode in ('groups', 'league', 'cup'):
            game = self.game(1, mode)
            stages = []
            while True:
                self.assertTrue(game.save())
                s = saves.Progress.load(self.faces).season
                phase, detail = slots.stage_info(s)
                self.assertEqual((phase, detail), slots.stage_info(game.season))
                stages.append((phase, detail))
                if s.champion:
                    self.assertEqual(phase, '已完赛')
                    self.assertEqual(detail, '冠军  '+TournamentUI.name(s.champion))
                    break
                if not s.bracket:
                    self.assertEqual(detail, f'第 {s.round_index+1} / {len(s.rounds)} 轮')
                    if not s.clinched:
                        self.assertEqual(phase, '小组赛' if mode=='groups' else '联赛')
                m = s.next_match
                game.update(([(1, 0)]*(1+m.two_legs), None) if m else None)
            if mode != 'league':
                for label in ('半决赛', '三四名决赛', '决赛'):
                    self.assertIn(('淘汰赛', label), stages)
            if mode == 'cup':
                self.assertEqual(stages[0], ('淘汰赛', '1/4 决赛'))

    def test_qualifying_and_title_clinched_have_distinct_labels(self):
        g = saves.Progress(dict(mode='cup',size=6,seconds=60), [(self.faces[0],0)], self.faces,self.kits)
        self.assertEqual(slots.stage_info(g.season), ('淘汰赛','资格赛'))
        s = self.game().season
        s.clinched = s.teams[0]
        self.assertEqual(slots.stage_info(s), ('提前夺冠', '第 1 / 14 轮'))
        with patch.object(Language, 'current', 'en'):
            self.assertEqual(slots.stage_info(s), ('Clinched', 'Round 1 / 14'))

    def test_thirty_distinct_slot_files(self):
        self.assertEqual(saves.SLOTS, tuple(range(1,31)))
        for slot in saves.SLOTS:
            self.game(slot)
        self.assertEqual(len(list(self.folder.glob('*.json'))),30)
        for slot in saves.SLOTS:
            loaded = saves.Progress.load(self.faces,slot)
            self.assertEqual(loaded.season.seed,slot*876)
            self.assertEqual(loaded.path.name,'tournament.json' if slot==1 else f'tournament-{slot}.json')
        for slot in (True, 0, 31, '4'):
            with self.assertRaises(ValueError):
                saves.slot_path(slot)

    def test_txt_round_trip_and_original_unchanged(self):
        g = self.game(4, 'groups')
        path = self.folder/'决赛 赛事.TXT'
        while not g.season.champion:
            m = g.season.next_match
            g.update(([(1,2)]*(1+m.two_legs),None) if m else None)
        self.assertTrue(g.save())
        old = g.path.read_bytes()
        g.export_txt(path)
        exported = json.loads(path.read_text('utf-8'))
        self.assertEqual(exported['seed'], g.season.seed)
        self.assertEqual(exported['version'], 9)
        self.assertEqual(exported['options']['tour_rules'], 5)
        copy = saves.Progress.import_txt(self.faces,path,5)
        self.assertFalse(saves.slot_path(5).exists())
        self.assertTrue(copy.save())
        restored = saves.Progress.load(self.faces,5)
        self.assertEqual(restored.season.days,g.season.days)
        self.assertEqual(restored.season.champion,g.season.champion)
        self.assertEqual(restored.season.trophy,2)
        self.assertEqual(restored.season.group_seeds,g.season.group_seeds)
        self.assertEqual(restored.season.knockout_seeds,g.season.knockout_seeds)
        self.assertLessEqual(restored.season.knockout_seeds, restored.season.group_seeds)
        self.assertEqual({p.style for p in restored.season.teams if not p.human}, {1,2,3,4,5})
        self.assertEqual(len({p.kit for p in restored.season.teams}), g.season.size)
        self.assertEqual(g.path.read_bytes(),old)

    def test_legacy_txt_with_shared_shirts_survives_resume(self):
        # 旧版球衣可以重复，新档规则不得使旧赛事停止或重新抽签。
        g = saves.Progress(dict(mode='league',size=8,seconds=60,tour_rules=2),
                           [(self.faces[0],0)], self.faces,[0],seed=23)
        g.update(([(3, 2)], None))
        g.data['version'] = 6
        del g.data['options']['tour_rules']
        path = self.folder/'legacy.txt'
        path.write_text(json.dumps(g.data), encoding='utf-8-sig')
        loaded = saves.Progress.import_txt(self.faces,path,5)
        self.assertEqual(loaded.season.days, g.season.days)
        self.assertEqual(loaded.season.tour_rules, 2)
        loaded.update(([(0, 0)], None))
        self.assertTrue(loaded.save())
        self.assertEqual(saves.Progress.load(self.faces,5).season.days, loaded.season.days)
        loaded.export_txt(path)
        self.assertEqual(saves.Progress.import_txt(self.faces,path).season.days, loaded.season.days)

    def test_version_seven_draw_retains_original_rules(self):
        old = saves.Progress(dict(mode='cup',size=12,seconds=60,tour_rules=3,seeded=True,difficulty=6),
                             [(self.faces[0],0)], self.faces,self.kits,seed=23)
        while not old.season.champion:
            old.update(([(2,1)],None) if old.season.next_match else None)
        old.data['version'] = 7
        txt = self.folder/'previous.txt'
        old.export_txt(txt)
        imported = saves.Progress.import_txt(self.faces,txt,30)
        self.assertEqual(imported.season.tour_rules,3)
        self.assertEqual(imported.season.days,old.season.days)
        del old.data['options']['tour_rules']
        self.assertTrue(old.save())
        reopened = saves.Progress.load(self.faces)
        self.assertEqual(reopened.season.tour_rules,3)
        self.assertEqual(reopened.season.days,old.season.days)
        self.assertTrue(reopened.save())
        self.assertEqual(reopened.data['version'],9)
        reopened.export_txt(txt)
        self.assertEqual(saves.Progress.import_txt(self.faces,txt,7).season.days,old.season.days)

    def test_txt_checks_rules_before_replay_and_accepts_upgraded_legacy(self):
        g = self.game(2, 'groups')
        before = g.path.read_bytes()
        path = self.folder/'rules.txt'
        bad = []
        for version, rules in ((7, True), (7, 3.0), (7, '3'), (7, None), (7, 0), (7, 4),
                               (7, []), (6, 3), (5, 2), (5, 999), (8,5), (8,True)):
            options = dict(g.data['options'], tour_rules=rules)
            bad.append(dict(g.data, version=version, options=options))
        no_rule = g.data['options'].copy()
        del no_rule['tour_rules']
        bad.append(dict(g.data, options=no_rule))
        bad.append(dict(g.data, options=dict(g.data['options'], legacy=True)))
        for key in ('faces', 'kits'):
            bad.append(dict(g.data, **{key:[g.data[key][0], *g.data[key]]}))
        bad.append(dict(g.data, faces=['reserve-01', *g.data['faces'][1:]]))
        with patch.object(saves.Progress, '_restore') as replay:
            for data in bad:
                path.write_text(json.dumps(data), 'utf-8')
                with self.assertRaises(ValueError):
                    saves.Progress.import_txt(self.faces,path,2)
            replay.assert_not_called()
        self.assertEqual(g.path.read_bytes(),before)
        old = saves.Progress(dict(mode='groups',size=8,seconds=60,tour_rules=1),
                             [(self.faces[0],0)],self.faces,[0],seed=24)
        old.export_txt(path)
        self.assertEqual(saves.Progress.import_txt(self.faces,path).season.days,old.season.days)
        old.data['options']['qualified_count'] = 8
        old.export_txt(path)
        with self.assertRaises(ValueError):
            saves.Progress.import_txt(self.faces,path)

    def test_old_incomplete_events_upgrade_only_after_replay(self):
        for mode, level in (('league',0), ('cup',6), ('groups',3)):
            old = saves.Progress(dict(mode=mode,size=12,seconds=60,tour_rules=3,difficulty=level),
                                 [(self.faces[0],0)],self.faces,self.kits,seed=612)
            old.data['version'] = 7
            self.assertFalse(old.season.modern_play)
            old.update(([(2,1)],None) if old.season.next_match else None)
            self.assertTrue(old.save())
            loaded = saves.Progress.load(self.faces)
            self.assertTrue(loaded.season.modern_play)
            self.assertEqual(loaded.season.days,old.season.days)
            self.assertEqual(loaded.events[-1],{'modern_play':True})
            while not loaded.season.champion:
                loaded.update(([(2,1)],None) if loaded.season.next_match else None)
            self.assertTrue(loaded.save())
            reloaded = saves.Progress.load(self.faces)
            self.assertEqual(reloaded.events.count({'modern_play':True}),1)
            self.assertEqual(loaded.season.days,reloaded.season.days)
            self.assertEqual(loaded.season.champion,reloaded.season.champion)
            txt = self.folder/'resume.txt'
            reloaded.export_txt(txt)
            imported = saves.Progress.import_txt(self.faces,txt,30)
            self.assertEqual(imported.season.days, loaded.season.days)

    def test_missing_assets_or_failed_write_preserves_existing_save(self):
        old = self.game(2)
        before = old.path.read_bytes()
        g = self.game(1,'cup')
        page = slots.Slots(slots.previews(self.faces),False)
        path = self.folder/'copy.txt'
        g.export_txt(path)
        with patch.object(slots,'text_dialog',return_value=str(path)):
            for faces, shirts in ((self.faces[1:], ch.shirts), (self.faces, ch.shirts[1:])):
                with patch.object(ch,'shirts',shirts):
                    self.assertIsNone(page.transfer(faces,('import',2)))
                    self.assertTrue(page.error)
                    self.assertEqual(old.path.read_bytes(),before)
            incoming = page.transfer(self.faces,('import',2))
            with patch.object(incoming,'save',return_value=False):
                page.import_game(incoming)
            self.assertTrue(page.error)
            self.assertEqual(old.path.read_bytes(),before)
            self.assertEqual(page.entries[2][0].season.seed,old.season.seed)

    def test_cancel_and_export_failure_preserve_backup_and_slot(self):
        game = self.game(1)
        old = game.path.read_bytes()
        backup = self.folder/'prior.txt'
        backup.write_bytes(b'previous export')
        page = slots.Slots(slots.previews(self.faces),False)
        with patch.object(slots,'text_dialog',return_value=''):
            for action in ('import', 'export'):
                self.assertIsNone(page.transfer(self.faces,(action,1)))
                self.assertFalse(page.error)
        with patch.object(slots,'text_dialog',return_value=str(backup)), \
                patch.object(Path,'replace',side_effect=PermissionError):
            self.assertIsNone(page.transfer(self.faces,('export',1)))
            self.assertTrue(page.error)
        self.assertEqual(backup.read_bytes(),b'previous export')
        self.assertEqual(game.path.read_bytes(),old)
        self.assertCountEqual(self.folder.iterdir(), [game.path,backup])

    def test_bad_file_never_replaces_a_slot(self):
        g = self.game(3)
        old = g.path.read_bytes()
        path = self.folder/'invalid.txt'
        page = slots.Slots(slots.previews(self.faces),False)
        bad = [b'{',b'[]',b'{}',b'x'*(2*1024*1024+1),b'\xff\x80']
        for changes in (dict(seed=None),dict(version=999),dict(faces=[]),dict(humans=[[-1,0]]),
                        dict(events=[None]*5000),dict(events=[{'forfeit':3}]),dict(events=['not a result'])):
            bad.append(json.dumps(dict(g.data,**changes)).encode())
        with patch.object(slots,'text_dialog',return_value=str(path)):
            for sample in bad:
                path.write_bytes(sample)
                self.assertIsNone(page.transfer(self.faces,('import',3)))
                self.assertTrue(page.error)
                self.assertEqual(g.path.read_bytes(),old)
        with self.assertRaises(ValueError):
            g.export_txt(g.path)
        self.assertEqual(g.path.read_bytes(),old)

    def test_clicks_export_then_import_with_cancel_and_confirm(self):
        first = self.game(1)
        other = self.game(4,'cup')
        old = other.path.read_bytes()
        backup = self.folder/'my save.txt'

        def choose(steps):
            with patch.object(slots,'text_dialog',return_value=str(backup)), \
                 patch.object(slots.Slots,'get_action',side_effect=steps):
                return Tournament._choose_slot(self.faces,Mock(),False)

        self.assertEqual(choose([('export',1), ('import',4), 'back','back']), (None,None))
        self.assertTrue(backup.is_file())
        self.assertEqual(other.path.read_bytes(),old)
        slot, game = choose([('import',4), 'accept',4])
        self.assertEqual(slot,4)
        self.assertEqual(game.season.seed,first.season.seed)
        self.assertEqual(saves.Progress.load(self.faces,4).season.seed,first.season.seed)
        slot, game = choose([('import',5),5])
        self.assertEqual(slot,5)
        self.assertEqual(game.season.seed,first.season.seed)

    def test_layout_and_independent_action_targets(self):
        for slot in (1,2,3):
            self.game(slot)
        saves.slot_path(4).write_text('!', 'utf-8')
        for lang in ('zh','en'):
            Language.current=lang
            for saving in (True,False):
                page = slots.Slots(slots.previews(self.faces),saving)
                visible = []
                for index in range(page.PAGES):
                    page.draw()
                    keys = set()
                    for i,(rect,key) in enumerate(page.hits):
                        self.assertNotIn(key,keys)
                        keys.add(key)
                        self.assertTrue(page.scene.get_rect().contains(rect))
                        self.assertFalse(any(rect.colliderect(other) for other, _ in page.hits[i+1:]))
                    self.assertEqual(page.default, None if saving else 'new')
                    self.assertEqual('new' in keys, not saving)
                    for slot in saves.SLOTS:
                        shown = (slot-1)//5 == index
                        self.assertEqual(('import',slot) in keys,shown and not saving)
                        self.assertEqual(('export',slot) in keys,shown and slot<=3)
                        self.assertEqual(('delete',slot) in keys,shown and not saving and slot<=4)
                        self.assertEqual(slot in keys, shown and (slot!=4 or saving))
                        if slot in keys:
                            visible.append(slot)
                    page.turn(1)
                self.assertEqual(page.page,0)
                self.assertEqual(visible,[n for n in saves.SLOTS if n!=4 or saving])

    def test_visible_default_start_and_paging_inputs(self):
        page = slots.Slots({},False)
        with patch.object(page,'text') as text:
            page.draw()
        self.assertIn('开始新的锦标赛或读取已有存档', [c.args[0] for c in text.call_args_list])
        self.assertEqual(page.hits[0][1], 'new')
        with patch.object(Display,'events',return_value=[pg.event.Event(pg.KEYDOWN,key=pg.K_RETURN)]):
            self.assertEqual(page.get_action(), 'new')
        for key,delta in ((pg.K_LEFT,-1), (pg.K_RIGHT,1)):
            rect = next(rect for rect,action in page.hits if action==('slot_page',delta))
            for event in (pg.event.Event(pg.KEYDOWN,key=key), pg.event.Event(pg.MOUSEWHEEL,y=-delta),
                          pg.event.Event(pg.MOUSEBUTTONDOWN,button=1,pos=rect.center)):
                with patch.object(Display,'events',return_value=[event]):
                    self.assertEqual(page.get_action(), ('slot_page',delta))
        page.turn(-1)
        page.draw()
        self.assertEqual(page.page, 5)
        self.assertIn(30, [action for _,action in page.hits])

    def test_confirmed_delete_only_removes_the_selected_file(self):
        first = self.game(1)
        last = self.game(30)
        backup = self.folder/'backup.txt'
        last.export_txt(backup)
        old = {p:p.read_bytes() for p in (first.path,last.path,backup)}
        def choose(*actions):
            with patch.object(slots.Slots,'get_action',side_effect=actions):
                return Tournament._choose_slot(self.faces,Mock(),False)
        self.assertEqual(choose(('slot_page',-1),('delete',30),'back','back'), (None,None))
        for path,payload in old.items():
            self.assertEqual(path.read_bytes(),payload)
        with patch.object(Path, 'unlink',side_effect=PermissionError):
            self.assertEqual(choose(('slot_page',-1),('delete',30),'accept','back'), (None,None))
            self.assertTrue(last.path.exists())
        self.assertEqual(choose(('slot_page',-1),('delete',30),'accept',30),(30,None))
        self.assertFalse(last.path.exists())
        for path in (first.path,backup):
            self.assertEqual(path.read_bytes(),old[path])
        last.path.write_text('!', 'utf8')
        self.assertEqual(choose(('slot_page',-1),('delete',30),'accept','back'),(None,None))
        self.assertFalse(last.path.exists())

    def test_open_slots_first_and_return_without_writing(self):
        g = self.game()
        original = g.path.read_bytes()
        with patch.object(Tournament,'Setup') as setup, \
                patch.object(slots.Slots,'get_action',return_value=1), \
                patch.object(Tournament,'_hub',return_value='back') as hub:
            self.assertEqual(Tournament._setup(self.faces),'Menu')
            self.assertEqual(hub.call_args.args[0].season.seed,g.season.seed)
            setup.assert_not_called()
        with patch.object(slots.Slots,'get_action',side_effect=['new','back']) as entrance, \
                patch.object(Tournament.Setup,'get_action',return_value='back'):
            self.assertEqual(Tournament._setup(self.faces),'Menu')
            self.assertEqual(entrance.call_count,2)
        self.assertEqual(list(self.folder.glob('*.json')), [g.path])
        self.assertEqual(g.path.read_bytes(),original)

    def test_league_skips_initial_draw_only(self):
        for slot,mode in enumerate(('league','league_ko','cup','groups','swiss'),1):
            with patch.object(slots.Slots,'get_action',return_value=slot), \
                    patch.object(Tournament.Setup,'get_action',side_effect=[('mode',mode),'players','draw']), \
                    patch.object(Tournament,'_show_draw') as draw, \
                    patch.object(Tournament,'_hub',return_value='back') as hub:
                self.assertEqual(Tournament._setup(self.faces),'Menu')
                self.assertEqual(draw.call_count,int(mode not in ('league','league_ko')))
                self.assertEqual(hub.call_args.args[0].season.mode,mode)

    def test_new_uses_next_free_slot_or_selected_empty_slot(self):
        g = self.game()
        old = g.path.read_bytes()
        saves.slot_path(2).write_text('!', 'utf8')
        for selected, target in ((['new'],3), ([('slot_page',-1),30],30)):
            with patch.object(slots.Slots,'get_action',side_effect=selected), \
                    patch.object(Tournament.Setup,'get_action',side_effect=['players','draw']), \
                    patch.object(Tournament,'_show_draw') as draw, \
                    patch.object(Tournament,'_hub',return_value='back') as hub:
                self.assertEqual(Tournament._setup(self.faces),'Menu')
                draw.assert_called_once()
                self.assertEqual(hub.call_args.args[0].slot,target)
                self.assertEqual(saves.Progress.load(self.faces,target).season.size,16)
        self.assertEqual(g.path.read_bytes(),old)
        self.assertEqual(saves.slot_path(2).read_text('utf8'),'!')

    def test_full_slot_list_does_not_overwrite_until_confirmed(self):
        for slot in saves.SLOTS:
            self.game(slot)
        original = {n:saves.slot_path(n).read_bytes() for n in saves.SLOTS}
        with patch.object(slots.Slots,'get_action',side_effect=['new',1,'back',('slot_page',-1),30,'accept']), \
                patch.object(Tournament.Setup,'get_action',side_effect=['players','draw']), \
                patch.object(Tournament,'_show_draw'), patch.object(Tournament,'_hub',return_value='back'):
            self.assertEqual(Tournament._setup(self.faces),'Menu')
        self.assertEqual([n for n,b in original.items() if saves.slot_path(n).read_bytes()!=b],[30])
