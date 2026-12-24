"""素材分辨率、选人预览和场上物理大小互相独立。"""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

import pygame as pg

from Functions import Character as ch, PlayerEditor, Language


class PortraitCanvas(unittest.TestCase):
    def test_both_sides_and_all_expressions(self):
        self.assertEqual(ch.PORTRAIT_SIZE,(320,360))
        for player in ch.characterlist:
            for side in player.sides:
                self.assertEqual(len(side),3)
                for head in side:
                    self.assertEqual(head.get_size(), (320,360))
                    self.assertTrue(head.get_bounding_rect(96).height > 50)
                    self.assertTrue(head.get_masks()[3])
        self.assertEqual(ch.skrimg.get_size(),(80,90))

    def test_on_field_scale_and_physics_are_unchanged(self):
        for side, sprites in ((1,ch.p1list),(2,ch.p2list)):
            for scale in (0.75,1,1.5):
                render = ch._match_heads(sprites, scale)
                for i in range(3):
                    self.assertEqual(render[3*i].get_size(),(round(76*scale),round(81*scale)))
                    self.assertEqual(render[3*i+1:3*i+3],[76*scale,81*scale])
                self.assertEqual(ch.pr1 if side==1 else ch.pr2,36)

    def test_editor_and_profile_keep_native_resolution(self):
        with TemporaryDirectory() as tmp, patch.object(ch,'CUSTOM',Path(tmp)):
            path = ch.ROOT / 'YuQirui' / 'Rui1.png'
            original = PlayerEditor.read_photo(path)
            self.assertEqual(original.size, (320,360))
            surface = pg.image.frombytes(original.tobytes(),original.size,'RGBA')
            photos = (surface,)*3
            ch._check_photos(photos)
            p = ch.custom_player('player-example',dict(name='Example',zh_name='测试',nick='EX',col=(5,10,15)),photos)
            ch._write_profile(p, dict(enumerate(photos)))
            for state in ch.STATES:
                saved = Path(tmp)/p.key/(state+'.png')
                self.assertEqual(pg.image.load(saved).get_size(),(320,360))
                loaded = ch.load_portrait(saved)
                self.assertEqual(pg.image.tobytes(loaded,'RGBA'),pg.image.tobytes(surface,'RGBA'))
            for lang in ('zh','en'):
                with patch.object(Language,'current',lang):
                    self.assertIn('320 × 360', Language.tr('Click a preview to change it. Photos fit within 320 × 360 pixels.'))
