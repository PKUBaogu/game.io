"""欧冠存档根据赛事本身着色。同样使用欧冠杯的普通存档保持原样。"""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import pygame as pg
from Functions import Display, Language, TournamentSave as saves, TournamentSlots as slots, TournamentUI
from Functions.ChampionsSetup import ChampionsSetup


class EuropeSlotTests(unittest.TestCase):
    def setUp(self):
        pg.font.init()
        folder = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(saves, 'SAVE', folder/'tournament.json'))
        self.enterContext(patch.object(Display, 'open_page', side_effect=pg.Surface))
        self.mouse = self.enterContext(patch.object(Display, 'mouse_pos', return_value=(0, 0)))
        self.enterContext(patch.object(TournamentUI, 'backdrop', return_value=pg.Surface((1050, 750))))
        self.enterContext(patch.object(Language, 'current', 'zh'))
        faces = saves.prepare()
        setup = ChampionsSetup(faces)
        setup.change(('players', 2))
        self.ucl = saves.Progress(*setup.entries(), slot=2, seed=42)
        custom = saves.Progress(dict(mode='cup', size=8, seconds=60, trophy=1),
                                [(faces[0], 0)], faces, list(range(8)), slot=1, seed=42)
        self.assertTrue(custom.save())
        self.assertTrue(self.ucl.save())
        self.entries = slots.previews(faces)

    def test_mixed_themes_and_hit_targets(self):
        for saving in (False, True):
            for lang in ('en', 'zh'):
                Language.current = lang
                page = slots.Slots(self.entries, saving)
                self.mouse.return_value = (0, 0)
                with patch.object(page, 'avatar', wraps=page.avatar) as avatars:
                    page.draw()
                self.assertEqual([call.args[-1] for call in avatars.call_args_list][-2:], [0, 1])
                hits = {k: box for box, k in page.hits}
                self.assertEqual(len(hits), len(page.hits))
                self.assertIn(('export', 2), hits)
                self.assertEqual(('delete', 2) in hits, not saving)
                self.assertEqual(('import', 2) in hits, not saving)
                ordinary = (32, hits[1].centery)
                european = (32, hits[2].centery)
                self.assertEqual(page.scene.get_at(ordinary)[:3], slots.LINE)
                self.assertEqual(page.scene.get_at(european)[:3], slots.blue.RIM)
                self.mouse.return_value = hits[2].center
                page.draw()
                self.assertEqual(page.scene.get_at(european)[:3], slots.WHITE)
                self.assertEqual(page.scene.get_at(ordinary)[:3], slots.LINE)
                self.assertFalse(page.blue)

    def test_import_and_delete_refresh_the_same_row(self):
        page = slots.Slots({1: self.entries[1]}, False)
        page.draw()
        self.assertNotIn(('export', 2), [k for box, k in page.hits])
        page.import_game(self.ucl)
        page.draw()
        center = next(box.centery for box, k in page.hits if k == 2)
        self.assertEqual(page.scene.get_at((32, center))[:3], slots.blue.RIM)
        page.delete(2)
        page.draw()
        self.assertEqual(page.scene.get_at((32, center))[:3], slots.LINE)
        self.assertNotIn(('export', 2), [k for box, k in page.hits])
