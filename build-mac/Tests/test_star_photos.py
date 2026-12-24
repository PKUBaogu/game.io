"""验证欧冠原图按表情、俱乐部和实际站位映射。"""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import pygame
from Functions import ChampionsPhotos as photos, Character as ch, Config, Wardrobe
from Functions.ChampionsRoster import PLAYERS, STAR_KEYS


def pixels(surface):
    return pygame.image.tobytes(surface, 'RGBA')


class StarPhotosTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(ch.select_lineup, (ch.p1num, ch.p2num), (ch.shirtnum1, ch.shirtnum2))
        self.enterContext(patch.object(ch, 'CUSTOM', Path(self.enterContext(TemporaryDirectory()))))
        self.enterContext(patch.object(ch, 'shirts', list(reversed(ch.shirts))))
        self.kits = {k.key: k for k in ch.shirts}
        self.stars = ch._stars()

    def test_all_slots_and_directions(self):
        self.assertEqual(len(photos.POSES), len(STAR_KEYS))
        for i, star in enumerate(self.stars):
            self.assertEqual(star.key, STAR_KEYS[i])
            self.assertEqual(star.col, self.kits[PLAYERS[i][3]].colors[0])
            self.assertRegex(photos.POSES[i], '^[LRlr]{3}$')
            for j, pose in enumerate(photos.POSES[i]):
                raw = pygame.image.load(str(photos.ROOT / star.key / f'card-{j+1}.png'))
                self.assertEqual(raw.get_size(), ch.PORTRAIT_SIZE)
                self.assertTrue(raw.get_masks()[3])
                if pose in 'Ll':
                    raw = pygame.transform.flip(raw, True, False)
                expected = photos._turn_right(raw) if pose.islower() else raw
                self.assertEqual(pixels(star.sides[0][j]), pixels(expected))
                self.assertEqual(pixels(star.sides[1][j]), pixels(pygame.transform.flip(expected, True, False)))

    def test_changed_team_colors_refresh_match_and_keep_custom_poses(self):
        self.enterContext(patch.object(Wardrobe, 'CUSTOM', ch.CUSTOM / 'Wardrobe'))
        self.enterContext(patch.object(Config, 'shirt_names', False))
        self.enterContext(patch.object(ch, 'characterlist', self.stars))
        ch.select_lineup((0, 1), (0, 1))
        initial = self.stars[0]
        photos_to_save = list(initial.sides[0])
        photos_to_save[1] = self.stars[2].sides[0][1]
        changed = ch.update_player(initial, initial.name, initial.nick, initial.col, photos_to_save)
        kit = self.kits[PLAYERS[0][3]]
        palette = ((17, 34, 51), (180, 200, 220))
        ch.save_outfit(kit, kit.english_name, kit.image, zh_name=kit.chinese_name, colors=palette)
        self.assertEqual(ch.p1list[3], palette[0])
        self.assertEqual(ch.p1.colors, palette)
        self.assertIs(ch.p1.sides, changed.sides)
        self.assertEqual(ch.p2.col, self.kits[PLAYERS[1][3]].colors[0])
        reloaded = ch._stars()[0]
        self.assertEqual(reloaded.col, palette[0])
        self.assertEqual(pixels(reloaded.sides[0][1]), pixels(photos_to_save[1]))
        self.assertEqual(pixels(reloaded.sides[1][1]), pixels(self.stars[2].sides[1][1]))
        self.assertEqual(pixels(reloaded.sides[0][0]), pixels(initial.sides[0][0]))
