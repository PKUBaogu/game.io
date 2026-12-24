"""首页和颁奖使用动态奖杯，赛事与决赛计时牌保留常亮辉光。"""
import unittest
from unittest.mock import patch

import pygame as pg

from Functions import Trophies


def frame(height, kind, elapsed):
    return pg.image.tobytes(Trophies.cup(height, kind, elapsed), 'RGBA')


class TrophyLightTests(unittest.TestCase):
    def test_tournament_glow_never_flashes(self):
        from Functions import TournamentUI, Timing
        self.assertIs(TournamentUI.cup, Trophies.icon)
        self.assertIs(Timing.cup, Trophies.icon)
        for kind in range(3):
            with self.subTest(kind=kind), Trophies.using(kind):
                with patch.object(pg.time, 'get_ticks', side_effect=AssertionError('animated icon')):
                    before = pg.image.tobytes(Trophies.icon(64), 'RGBA')
                self.assertNotEqual(frame(188, kind, .1), frame(188, kind, .83))
                # 同尺寸动态奖杯也不能将星光或扫光写到缓存图标上。
                frame(64, kind, .15)
                self.assertEqual(before, pg.image.tobytes(Trophies.icon(64, kind), 'RGBA'))

    def test_tournament_gold_and_silver_halos(self):
        # 金光来自原图半透明轮廓，银光在原图透明区域合成。
        gold = Trophies.icon(250, 0).get_at((25, 31))
        self.assertEqual(gold, Trophies._image(0).get_at((25, 31)))
        self.assertTrue(gold.r > gold.g > gold.b and 0 < gold.a < 182)
        for kind in (1, 2):
            for height in (64, 133):
                with self.subTest(kind=kind, height=height):
                    icon = Trophies.icon(height, kind)
                    source = pg.transform.smoothscale(Trophies._image(kind), icon.get_size())
                    count = 0
                    for x in range(icon.get_width()):
                        for y in range(height):
                            r, g, b, a = icon.get_at((x, y))
                            if source.get_at((x, y)).a < 15 and a > 30 and r < g < b:
                                count += 1
                    self.assertGreater(count, height)

    def test_animated_gold_halo_and_repeatable_frames(self):
        for height in (188, 64):
            with self.subTest(height=height):
                bright = Trophies.cup(height, 0, 0.0)
                original = pg.image.tobytes(bright, 'RGBA')
                dim = Trophies.cup(height, 0, 1.8)
                self.assertEqual(bright.get_size(), dim.get_size())
                # 只检查原图以外的光晕，避免将杯身本身的金色误当作发光。
                w, h = bright.get_size()
                golden_changes = 0
                for x in range(w//2 - height//4):
                    for y in range(h):
                        r, g, b, a = bright.get_at((x, y))
                        if r > g > b and a > 12 and a != dim.get_at((x, y)).a:
                            golden_changes += 1
                self.assertGreater(golden_changes, 0)
                self.assertEqual(original, frame(height, 0, 0.0))
                self.assertEqual(original, pg.image.tobytes(bright, 'RGBA'))

    def test_gold_does_not_change_selection_or_silver_frames(self):
        selection = Trophies.selected
        for height in (188, 64):
            for silver in (1, 2):
                with self.subTest(height=height, silver=silver), Trophies.using(silver):
                    before = frame(height, silver, 0.0)
                    for elapsed in (0.0, 0.65, 1.8):
                        Trophies.cup(height, 0, elapsed)
                    self.assertEqual(Trophies.selected, silver)
                    self.assertEqual(before, frame(height, None, 0.0))
        self.assertEqual(Trophies.selected, selection)
