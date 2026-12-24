"""分组名册的分页、快选、撤销和存档兼容。排序文件仅写入临时目录。"""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import pygame
from Functions import Character as ch, Storage, Menu, Wardrobe, WorldStars
from Functions import TournamentSave as saves


class RosterViews(unittest.TestCase):
    def setUp(self):
        pygame.font.init()
        root = Path(self.enterContext(TemporaryDirectory()))
        self.addCleanup(ch.select_lineup, (ch.p1num, ch.p2num), (ch.shirtnum1, ch.shirtnum2))
        self.enterContext(patch.object(ch, "CUSTOM", root/"people"))
        self.enterContext(patch.object(Wardrobe, "CUSTOM", root/"kits"))
        self.enterContext(patch.object(ch, "characterlist", ch.characterlist.copy()))
        self.enterContext(patch.object(ch, "shirts", ch.shirts.copy()))

    def test_groups_are_disjoint_and_cards_fit(self):
        ch.shirts.append(replace(ch.shirts[0], key="outfit-test", name="Arsenal"))
        groups = [Menu._outfits(i) for i in range(3)]
        self.assertCountEqual([k.key for group in groups for k in group], [k.key for k in ch.shirts])
        self.assertEqual({k.key for k in groups[0]}, Wardrobe.NATIONAL_KEYS)
        self.assertTrue(Wardrobe.CAMPUS_KEYS | {"outfit-test"} <= {k.key for k in groups[2]})
        self.assertTrue(all(key in {k.key for k in groups[1]} for _, _, _, key in ch.PLAYERS))
        with patch.object(Menu, "_collection_board", side_effect=lambda *a, **kw: pygame.Surface((1050,750))):
            for kw, count in ((dict(wardrobe=True), 12), (dict(world=True), 15), ({}, 15)):
                _, cards = Menu._roster_board(0, **kw)
                self.assertEqual(len(cards), count)
                for j, (rect, item) in enumerate(cards):
                    self.assertTrue(pygame.Rect(60, 110, 930, 530).contains(rect))
                    self.assertFalse(any(rect.colliderect(other) for other, _ in cards[:j]))

    def test_star_order_is_independent_and_undoable(self):
        original = WorldStars.players()
        roster = ch.characterlist.copy()
        with Storage.player_changes(ch.CUSTOM) as history:
            WorldStars.move(1, 16)
            self.assertIs(WorldStars.players()[16], original[1])
            WorldStars.alphabetize()
            names = [p.name for p in WorldStars.players()]
            self.assertLess(names.index("Álvarez"), names.index("Arteta"))
            self.assertLess(names.index("Ødegaard"), names.index("Osimhen"))
            self.assertEqual(ch.characterlist, roster)
            self.assertFalse((ch.CUSTOM/"order.json").exists())
            history.restore()
            self.assertEqual(WorldStars.players(), original)

    def test_sort_keeps_lineup_and_saved_teams(self):
        faces = saves.prepare()
        ch.select_lineup((faces[0], faces[-1]), (0, 2))
        game = saves.Progress(dict(mode="cup", size=8, seconds=60),
                              [(faces[0], 0)], faces, list(range(len(ch.shirts))), seed=131)
        def line():
            return (ch.characterlist[ch.p1num], ch.characterlist[ch.p2num],
                    ch.shirts[ch.shirtnum1], ch.shirts[ch.shirtnum2])
        def teams(season):
            return [(ch.characterlist[t.face].key, ch.shirts[t.kit].key) for t in season.teams]
        before, draw = line(), teams(game.season)
        others = [k for k in ch.shirts if k.category != Wardrobe.CLUB]
        clubs = Menu._outfits(Wardrobe.CLUB)
        ch.alphabetize(True, clubs)
        ch.alphabetize(False)
        WorldStars.alphabetize()
        self.assertEqual(before, line())
        self.assertEqual(Menu._outfits(Wardrobe.CLUB), Storage.alphabetical(clubs))
        self.assertEqual([k for k in ch.shirts if k.category != Wardrobe.CLUB], others)
        self.assertEqual(ch.shirts, Storage.ordered(list(reversed(ch.shirts)), Wardrobe.CUSTOM))
        restored = saves.Progress._restore(saves.prepare(), 1, game.data)
        self.assertEqual(draw, teams(restored.season))

    def test_quick_pick_uses_full_roster_indices_on_both_sides(self):
        self.enterContext(patch.object(Menu.display, "canvas_pos", side_effect=lambda p: p))
        WorldStars.alphabetize()
        def click(rect):
            return picker.event(pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=rect.center, button=1))
        for side in (0, 1):
            picker = Menu.QuickPick()
            index = ch.characterlist.index(WorldStars.players()[-1])
            outfit = ch.shirts.index(Menu._outfits(Wardrobe.CLUB)[-1])
            with patch.object(pygame.time, "get_ticks", side_effect=[0, 155]):
                for _ in range(2):
                    picker.update(picker.targets[side].center, [index]*2, [outfit]*2)
            picker.layout()
            self.assertEqual(picker.group, [1, Wardrobe.CLUB])
            self.assertEqual(picker.pages, [(len(WorldStars.players())-1)//12,
                                            (len(Menu._outfits(Wardrobe.CLUB))-1)//6])
            for tab, kind, number, _ in picker.tabs.copy():
                click(tab)
                self.assertEqual(picker.group[kind], number)
                picker.flip(kind, -1)
                for tile, row, i in picker.tiles:
                    if row == kind:
                        self.assertEqual(click(tile), (side, kind, i))
                        if kind:
                            self.assertEqual(ch.shirts[i].category, number)
                        else:
                            self.assertEqual(ch.characterlist[i].key in ch.STAR_KEYS, bool(number))

    def test_empty_category_can_be_switched_and_scrolled(self):
        ch.shirts[:] = Menu._outfits(Wardrobe.CLUB)
        picker = Menu.QuickPick()
        picker.side = 0
        picker.layout()
        picker.flip(1, -1)
        self.assertFalse(any(kind for rect, kind, i in picker.tiles))
