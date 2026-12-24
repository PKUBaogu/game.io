"""衣柜双语全称、简称、双色和兼容性。所有写入均在临时目录。"""
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pygame
from Functions import Language, Wardrobe as w


def shirt(primary=(199, 20, 44), secondary=(12, 60, 183)):
    surface = pygame.Surface(w.SIZE, pygame.SRCALPHA)
    surface.fill((0, 255, 0, 0))
    pygame.draw.rect(surface, (0, 0, 0), (8, 6, 56, 52))
    pygame.draw.rect(surface, primary, (11, 9, 50, 46))
    pygame.draw.rect(surface, secondary, (43, 9, 18, 46))
    return surface


class WardrobeTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(w, "CUSTOM", self.folder))

    def test_detects_color_pair_ignoring_transparency_and_outline(self):
        image = shirt()
        self.assertEqual(w.detect_colors(image), ((199, 20, 44), (12, 60, 183)))
        solid = (4, 99, 177)
        self.assertEqual(w.detect_colors(shirt(solid, solid)), (solid, solid))
        blank = pygame.Surface(w.SIZE, pygame.SRCALPHA)
        blank.set_at((34, 26), solid)
        self.assertEqual(w.detect_colors(blank), (solid, solid))

    def test_rename_and_change_both_colors_without_replacing_image(self):
        outfits = []
        initial = w.save(outfits, None, "River", shirt(), zh_name="河流", nick="riv")
        self.assertEqual(initial.nick, "RIV")
        self.assertEqual(initial.colors, w.detect_colors(initial.image))
        folder = self.folder / initial.key
        original = (folder / "shirt.png").read_bytes()
        palette = ((4, 7, 22), (4, 7, 22))
        updated = w.save(outfits, initial, "River Football Club", initial.image,
                         zh_name="河流足球俱乐部", nick="rf", colors=palette)
        self.assertIs(updated.image, initial.image)
        self.assertEqual((folder / "shirt.png").read_bytes(), original)
        restored = w._read(folder)
        self.assertEqual((restored.nick, restored.colors), ("RF", palette))
        with patch.object(Language, "current", "zh"):
            self.assertEqual(restored.display_name, "河流足球俱乐部")
        with patch.object(Language, "current", "en"):
            self.assertEqual(restored.display_name, "River Football Club")
        replacement = shirt((40, 50, 60), (160, 170, 180))
        w.save(outfits, updated, "River", replacement, zh_name="河流")
        restored = w._read(folder)
        self.assertEqual(restored.nick, "RF")
        self.assertEqual(restored.colors, w.detect_colors(replacement))

    def test_rejects_invalid_short_name_and_color_before_writing(self):
        for nick in ("A", "ab", "Cde"):
            self.assertTrue(w.valid_code(nick))
        for nick in ("", "ABCD", "中", "Ｐ", "A0", "0", "A!", "a "):
            with self.assertRaises(ValueError):
                w.save([], None, "Sky", shirt(), nick=nick)
        for colors in ((), ((1, 2, 3),), ((0, 1, 2), (1, 2, 256)), ((False, 0, 1), (2, 3, 4))):
            with self.assertRaises(ValueError):
                w.save([], None, "Sky", shirt(), colors=colors)
        self.assertFalse(list(self.folder.iterdir()))

    def test_legacy_profiles_keep_names_and_derive_missing_fields(self):
        base = w.Outfit("LiChaSheng", "", shirt())
        folder = self.folder / base.key
        folder.mkdir()
        profile = folder / "profile.json"
        profile.write_text('{"name":"Lichadi"}', encoding="utf8")
        loaded = w._read(folder, base)
        self.assertEqual((loaded.english_name, loaded.chinese_name), ("Lichadi", "理叉地"))
        self.assertIs(loaded.image, base.image)
        self.assertEqual((loaded.nick, loaded.colors), (base.nick, base.colors))
        w.save([loaded], loaded, "Lichadi", loaded.image, zh_name="理叉地", nick="lcd")
        self.assertFalse((folder / "shirt.png").exists())
        self.assertEqual(w._read(folder, base).nick, "LCD")

        custom = self.folder / "outfit-legacy"
        custom.mkdir()
        pygame.image.save(shirt(), str(custom / "shirt.png"))
        for extra in ({}, {"nick": 42, "colors": [1, 2]}):
            old = json.dumps({"name": "Retro", **extra})
            (custom / "profile.json").write_text(old, encoding="utf8")
            kit = w._read(custom)
            self.assertEqual((kit.english_name, kit.chinese_name, kit.nick), ("Retro", "Retro", "RET"))
            self.assertEqual(kit.colors, w.detect_colors(kit.image))
            self.assertEqual((custom / "profile.json").read_text("utf8"), old)

    def test_all_new_builtins_registered_and_kept_in_order(self):
        codes = ("ATM", "BVB", "LIV", "ACM", "ENG", "ITA", "POR", "GER")
        with patch.object(w, "BUILTINS", w.ATLAS_KITS):
            outfits = w.load_outfits()
            self.assertEqual([item.key for item in outfits], list(w.ATLAS_KITS))
            self.assertEqual(tuple(item.nick for item in outfits), codes)
            self.assertTrue(all(item.english_name and item.chinese_name for item in outfits))
            self.assertTrue(all(item.image.get_size() == (72, 58) for item in outfits))
            self.assertTrue(all(item.preview.get_size() == (144, 116) for item in outfits))
            self.assertTrue(all(item.colors == w.detect_colors(item.preview) for item in outfits))
            (self.folder / "Deleted" / "Dortmund").mkdir(parents=True)
            self.assertNotIn("Dortmund", [item.key for item in w.load_outfits()])
        self.assertEqual(len({info[2] for info in w.BUILTINS.values()}), len(w.BUILTINS))
