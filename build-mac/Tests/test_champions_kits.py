"""Check that the Champions League sheets load without changing old kit IDs."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import pygame

from Functions import Wardrobe as wardrobe
from Functions.KitAtlas import CHAMPIONS_KITS, CLUB_COLORS


class ChampionsKits(TestCase):
    def test_atlas_and_wardrobe(self):
        with TemporaryDirectory() as folder, patch.object(wardrobe, "CUSTOM", Path(folder)):
            outfits = wardrobe.load_outfits()
        self.assertEqual(len(CHAMPIONS_KITS), 36)
        self.assertEqual([o.key for o in outfits[-36:]], list(CHAMPIONS_KITS))
        self.assertEqual(len({o.nick for o in outfits}), len(outfits))
        self.assertEqual(len({pygame.image.tobytes(o.image, "RGBA") for o in outfits[-36:]}), 36)
        self.assertLessEqual(CLUB_COLORS.keys(), CHAMPIONS_KITS.keys())
        for outfit in outfits[-36:]:
            with self.subTest(key=outfit.key):
                self.assertTrue(outfit.chinese_name and outfit.english_name)
                self.assertEqual(outfit.image.get_size(), (72, 58))
                self.assertEqual(outfit.preview.get_size(), (144, 116))
                self.assertTrue(wardrobe._palette(outfit.colors))
                mask = pygame.mask.from_surface(outfit.preview)
                self.assertFalse(mask.get_at((0, 0)))
                self.assertGreater(mask.count(), 144 * 116 // 2)
                self.assertEqual(len(mask.connected_components(30)), 1)
