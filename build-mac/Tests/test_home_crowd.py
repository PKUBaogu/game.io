"""主场观众颜色随主题变化，保留普通球场原有屋顶、楼层隔板及草坪。"""
import random
import unittest

import pygame as pg

from Functions import HomeCrowd


class HomeCrowdTests(unittest.TestCase):
    colors = ((255, 0, 0), (0, 0, 255))

    @staticmethod
    def stadium():
        sky = pg.Surface((1050, 750))
        sky.fill((95, 95, 95))
        return sky

    def test_each_stadium_shows_both_colors_only_in_stands(self):
        # 第一个场地右端有护栏，其他场地取看台隔层或计时牌的位置。
        clear_points = ((1035, 490), (525, 520), (525, 530), (525, 540),
                        (525, 525), (525, 525), (525, 550), (525, 550))
        original = self.stadium()
        for bgnum, clear in enumerate(clear_points, 1):
            with self.subTest(stadium=bgnum):
                sky = self.stadium()
                HomeCrowd.apply(sky, bgnum, self.colors)
                self.assertEqual(sky.get_at(clear), original.get_at(clear))
                for area in ((0, 0, 1050, 390), (0, 607, 1050, 143)):
                    self.assertEqual(pg.image.tobytes(sky.subsurface(area), 'RGB'),
                                     pg.image.tobytes(original.subsurface(area), 'RGB'))
                red = blue = 0
                for x in range(0, 1050, 4):
                    for y in range(390, 607, 4):
                        r, g, b, _ = sky.get_at((x, y))
                        red += r > max(g, b) + 40
                        blue += b > max(r, g) + 40
                self.assertGreater(red, 200)
                self.assertGreater(blue, 200)

    def test_deterministic_crowd_does_not_affect_game_randomness(self):
        state = random.getstate()
        first, second = self.stadium(), self.stadium()
        HomeCrowd.apply(first, 5, self.colors)
        HomeCrowd.apply(second, 5, self.colors)
        self.assertEqual(pg.image.tobytes(first, 'RGB'), pg.image.tobytes(second, 'RGB'))
        self.assertEqual(random.getstate(), state)
        self.assertEqual(first.get_at((525, 490)), (95, 95, 95, 255))  # 中央楼梯

    def test_no_home_colors_or_special_stadium_leaves_canvas_untouched(self):
        sky = self.stadium()
        expected = pg.image.tobytes(sky, 'RGB')
        for bgnum, colors in ((1, None), (8, ()), (9, self.colors), (10, self.colors)):
            HomeCrowd.apply(sky, bgnum, colors)
            self.assertEqual(pg.image.tobytes(sky, 'RGB'), expected)

    def test_matching_dark_or_light_colors_change_the_same_seats(self):
        black, white = self.stadium(), self.stadium()
        HomeCrowd.apply(black, 6, ((0, 0, 0),) * 2)
        HomeCrowd.apply(white, 6, ((255, 255, 255),) * 2)
        region = (300, 485, 120, 20)
        dark = pg.transform.average_color(black, region)
        light = pg.transform.average_color(white, region)
        self.assertGreater(min(light[:3]), max(dark[:3]) + 35)
