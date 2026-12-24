"""奖杯印花的范围、透视、场地特效与决赛标志。"""
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import pygame as pg
import pymunk
from Functions import Config as f, Environment as env, FieldArt as art, Slope, Trophies
from Functions.TournamentMatch import Fixture


def pixels(surface):
    return pg.image.tobytes(surface, 'RGB')


class FinalPrintTests(unittest.TestCase):
    def setUp(self):
        if pg.display.get_surface() is None:
            initialized = pg.display.get_init()
            pg.display.set_mode((1,1), pg.HIDDEN)
            if initialized:
                self.addCleanup(pg.display.init)
            self.addCleanup(pg.display.quit)
        pg.font.init()
        self.enterContext(patch.object(env, 'bgnum', env.FINAL_BACKGROUNDS[0]))
        self.enterContext(patch.object(env, 'slope', None))
        self.enterContext(patch.object(f, 'pitch_scale', 1.0))
        self.enterContext(patch.object(f, 'home_side', 0))
        self.enterContext(patch.object(f, 'fixture', None))
        self.visuals = art.MatchArt(pymunk.Space())
        self.scene = pg.Surface((1050,750))

    def frame(self, active=(), training=False):
        self.visuals.pitch(self.scene, active, training)
        return pixels(self.scene.subsurface((405,590,240,140)))

    def test_fixture_controls_the_print_not_the_venue_or_time(self):
        plain = self.frame()
        for stage in ('Semi-finals', 'Third place'):
            f.fixture = Fixture(True, (2, 2), (1, 0), True, stage, False)
            self.assertEqual(self.frame(), plain)
        f.fixture = Fixture(True, (2, 2), (1, 0), True, 'Final', True)
        self.assertEqual(self.frame(training=True), plain)
        frames = {plain}
        with patch.object(Trophies, 'cup', side_effect=AssertionError('animated trophy')):
            for key in range(3):
                with Trophies.using(key):
                    seen = self.frame()
                    self.assertNotIn(seen, frames)
                    frames.add(seen)
                    self.visuals.time += 3.2
                    self.assertEqual(self.frame(), seen)
        f.fixture = None
        self.assertEqual(self.frame(), plain)

    def test_moon_ice_slope_and_an_ordinary_background(self):
        for bg in (2, env.FINAL_BACKGROUNDS[1]):
            env.bgnum = bg
            for active, env.slope in (([(0, 'Moonwalk')], None), ([(0, 'Slippery')], None),
                                      ([], Slope.Ramp(1, 1050, 650, 280))):
                f.fixture = None
                regular = self.frame(active)
                f.fixture = SimpleNamespace(is_final=True)
                with Trophies.using(1):
                    self.assertNotEqual(self.frame(active), regular)
                f.fixture = None
                self.assertEqual(self.frame(active), regular)

    def test_projected_bounds_and_depth(self):
        for kind in range(3):
            img = Trophies.pitch_print(kind, 212, 77, 292)
            box = img.get_bounding_rect(96)
            self.assertLess(abs(box.centery-38), 2)
            self.assertLess(abs(box.centerx-106), 3)
            self.assertTrue(51 <= box.height <= 61)
            self.assertTrue(46 <= box.width <= 110)
            self.assertTrue(all(((x-106)/106)**2+((y-38)/38.5)**2 < .92**2
                                for x in range(212) for y in range(77) if img.get_at((x,y)).a > 32))
        flat = pg.Surface((100, 200), pg.SRCALPHA)
        flat.fill('white')
        with patch.object(Trophies, '_print_source', return_value=flat):
            plane = Trophies.pitch_print(0, 212, 77, 290.123)
        def span(y):
            return sum(plane.get_at((x,y)).a > 100 for x in range(212))
        self.assertLess(span(16), span(38))
        self.assertLess(span(38), span(60))
