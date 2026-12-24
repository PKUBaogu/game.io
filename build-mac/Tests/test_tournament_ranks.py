"""检查并列名次、季军赛、积分榜和赛后左右翻页，不接触实际存档。"""
from collections import Counter
from itertools import product
import unittest
from unittest.mock import patch

import pygame as pg

from Functions import Display, Language, TournamentUI
from Functions.TournamentBoard import Board, active_stage, decider, place_label
from Functions.TournamentEngine import Season
from Functions.TournamentRanks import final_places


def draw(mode, size, players=2, **options):
    return Season(mode, size, [(0, 0), (1, 1)][:players], range(36), range(36), seed=34, **options)


def complete(season, group_score=lambda m: (0, 0)):
    while not season.champion:
        for m in season.current:
            if m.bye:
                continue
            if m.knockout:
                m.finish([(1, 1)] * (1+m.two_legs), (2, 4))
            else:
                m.finish([group_score(m)])
        season.advance()


class PlaceTests(unittest.TestCase):
    def test_knockout_with_byes_and_third_place(self):
        for size, third in product((4, 6, 8, 12, 16), (True, False)):
            s = draw('cup', size, third_place=third, home_away=True, final_two=True)
            self.assertEqual(final_places(s), {})
            complete(s)
            places = final_places(s)
            self.assertEqual(set(places), set(s.teams))
            self.assertEqual(places[s.champion], (1, False))
            self.assertEqual(places[s.bracket[-1][0].a], (2, False))
            counts = {(1,False): 1, (2,False): 1, (3,False): 1, (4,False): 1}
            if third:
                self.assertEqual(places[s.bronze.winner], (3, False))
                self.assertEqual(places[s.bronze.a], (4, False))
            if size == 12:
                # 整块签区随机换位后，八强负队可能既有轮空队，也有踢过资格赛的队。
                # 本例所有回合都打平，参加资格赛的负队因此多两分，优先排名。
                played = {m.winner for m in s.bracket[0] if not m.bye}
                losers = [m.a for m in s.bracket[-3]]
                extra = len(played.intersection(losers))
                for team in losers:
                    self.assertEqual(places[team][0], 5 if team in played else 5+extra)
                for rank, n in ((5, extra), (5+extra, 4-extra)):
                    if n:
                        counts[rank,n>1] = n
            elif size > 4:
                counts[5,True] = min(size,8)-4
            if size > 8:
                counts[9,True] = size-8
            self.assertEqual(Counter(places.values()), counts)

    def test_groups_unqualified_ties_and_goals(self):
        for size in (4, 6, 8, 12, 16):
            s = draw('groups', size)
            complete(s)
            places = final_places(s)
            self.assertEqual(set(places), set(s.teams))
            n = len(s.groups)
            for i in range(n):
                for j, row in enumerate(s.table(i)[2:], 2):
                    self.assertEqual(places[row.team], (j*n+1, n > 1))
        s = draw('groups', 8)
        # A 组与 B 组的第三、第四名分列 5 到 8 位。组内名次优先于净胜球。
        def result(m):
            i = int(m.a in s.groups[1])
            a, b = (s.groups[i].index(p) for p in (m.a, m.b))
            goals = (2-i) if min(a, b) < 2 else 1
            return (goals, 0) if a < b else (0, goals)
        complete(s, result)
        places = final_places(s)
        self.assertEqual([places[group[j]] for j in (2, 3) for group in s.groups],
                         [(6, False), (5, False), (8, False), (7, False)])

    def test_single_match_round_names_and_ordinals(self):
        s = draw('cup', 8)
        with patch.object(Language, 'current', 'en'):
            for n, word in ((4, 'Quarter-final'), (2, 'Semi-final')):
                self.assertEqual(active_stage(s), 'Cup · '+word)
                self.assertEqual(TournamentUI.stage(n), word+'s')
                for m in s.current:
                    m.finish([(0, 1)])
                s.advance()
            self.assertEqual(active_stage(s), 'Cup · Final')
            self.assertEqual(place_label(3, True), 'Tied for 3rd')
            self.assertEqual([place_label(i, False) for i in (11, 12, 13, 21, 22, 23, 31)],
                             ['11th', '12th', '13th', '21st', '22nd', '23rd', '31st'])
        with patch.object(Language, 'current', 'zh'):
            self.assertEqual(place_label(5,True), '并列第 5 名')

    def test_forfeit_note_and_aggregate(self):
        s = draw('cup', 4, players=1, home_away=True)
        m = s.next_match
        s.forfeit(1)
        self.assertFalse(m.winner.human)
        self.assertEqual(sum(m.aggregate), 3)
        self.assertEqual(decider(m, short=True), '')
        with patch.object(Language, 'current', 'en'):
            self.assertEqual(decider(m), 'P1 forfeited')
        with patch.object(Language, 'current', 'zh'):
            self.assertEqual(decider(m), 'P1 弃赛')

    def test_final_cards(self):
        self.enterContext(patch.object(Display, 'open_page', side_effect=pg.Surface))
        for mode, n in (('league', 36), ('groups', 16), ('cup', 12)):
            s = draw(mode, n)
            complete(s, lambda m: (int(not m.a.human), int(not m.b.human)))
            page = Board(s)
            self.assertEqual(page.awards[0], s.champion)
            self.assertEqual([p.human for p in page.awards[1:]],
                             [i for i in (1, 2) if i != s.champion.human])
            page.change(('award', -1))
            for team in page.awards:
                page.change(('award', 1))
                self.assertEqual(page.awards[page.award], team)
                if mode == 'league':
                    rank = next(i for i,r in enumerate(s.table(),1) if r.team == team)
                    self.assertEqual(page.places[team], (rank,False))
                    self.assertEqual(page.page, (rank-1)//12)
                if mode == 'groups':
                    self.assertIn(team, s.groups[page.group])
        s = draw('league', 4, players=1)
        complete(s, lambda m: (int(bool(m.a.human)), int(bool(m.b.human))))
        self.assertEqual(Board(s).awards, [s.champion])
