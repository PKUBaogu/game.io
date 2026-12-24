"""显示名称切换不改头像及存档身份，记分卡两色随球衣和换边更新。"""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import pygame
from Functions import Character as ch, Config as f, Game, Language, StatCharts


class ShirtIdentityTests(unittest.TestCase):
    def setUp(self):
        pygame.font.init()
        self.faces = ch.p1num, ch.p2num
        self.addCleanup(ch.select_lineup, self.faces, (ch.shirtnum1, ch.shirtnum2))
        self.enterContext(patch.object(f, "shirt_names", True))
        self.enterContext(patch.object(f, "mode", "Time"))
        self.enterContext(patch.object(f, "home_side", 0))
        self.enterContext(patch.object(ch, "shirts", ch.shirts[:]))
        self.kits = len(ch.shirts), len(ch.shirts)+1
        for key, colors in (("Argentina", ((40, 180, 255), (255, 255, 255))),
                            ("Dortmund", ((255, 210, 0), (15, 15, 15)))):
            ch.shirts.append(ch.Wardrobe.Outfit(key, "", pygame.Surface((72, 58)), palette=colors))
        ch.select_lineup(self.faces, self.kits)

    def test_uses_selected_kit_and_keeps_roster(self):
        face = ch.characterlist[self.faces[0]]
        shirt = ch.shirts[self.kits[0]]
        self.assertIsNot(ch.p1, face)
        self.assertEqual(ch.p1.key, face.key)
        self.assertIs(ch.p1.sides, face.sides)
        self.assertIs(ch.p1list[0], face.sides[0][0])
        self.assertEqual(ch.p1list[3], shirt.colors[0])
        self.assertEqual(ch.p1.colors, shirt.colors)
        self.assertEqual(ch.p1.nick, shirt.nick)
        for lang in ("zh", "en"):
            with patch.object(Language, "current", lang):
                self.assertEqual(ch.p1.display_name, shirt.display_name)
        ch.select_shirts(*self.kits[::-1])
        self.assertEqual(ch.p1.nick, ch.shirts[self.kits[1]].nick)
        f.shirt_names = False
        ch.refresh_identities()
        self.assertIs(ch.p1, face)
        self.assertEqual(ch.p1.colors, (face.col, face.col))

    def test_both_scoreboard_stripes_follow_players_during_swaps_and_goals(self):
        pitch = pygame.Surface((1050, 750))
        for swapped in (False, True):
            if swapped:
                ch.select_lineup(self.faces[::-1], self.kits[::-1])
            board = Game._Scoreboard(swapped)
            for scorer in (0, 1, 2):
                board.draw(pitch, 1, 2, scoring=scorer, elapsed=.2)
                for player, x in ((ch.p1, 134), (ch.p2, 916)):
                    self.assertEqual(tuple(pitch.get_at((x, 52)))[:3], player.colors[0])
                    self.assertEqual(tuple(pitch.get_at((x, 81)))[:3], player.colors[1])

    def test_two_leg_fixture_restores_names_and_shirts(self):
        with patch.object(f, "swap_ends", True), patch.object(f, "et", False), \
                patch.object(Game.it, "resetphysics"), patch.object(Game, "_play") as play:
            appearances = []
            play.side_effect = lambda *a, **kw: appearances.append((ch.p1.nick, ch.p2.nick))
            with patch.object(Game.e, "bgnum", Game.e.bgnum), patch.object(f, "obstacle_layout", 0):
                Game._two_legs((1, 0), (1, 0))
            left, right = (ch.shirts[k].nick for k in self.kits)
            self.assertEqual(appearances, [(left, right), (right, left)])
            self.assertEqual((ch.p1.nick, ch.p2.nick), (left, right))
            self.assertEqual((ch.shirtnum1, ch.shirtnum2), self.kits)

    def test_chart_uses_second_color_for_similar_kits(self):
        data = SimpleNamespace(players=(ch.p1, ch.p2), col1=ch.p1.col, col2=ch.p1.col)
        a, b = StatCharts._colors(data)
        self.assertEqual(a, StatCharts.art.accent(ch.p1.col))
        self.assertEqual(b, StatCharts.art.accent(ch.p2.secondary))
