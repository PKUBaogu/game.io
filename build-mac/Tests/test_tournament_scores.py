"""赛事分段比分、瑞士轮主客标签和终场头像的显示。"""
import unittest
from unittest.mock import patch

import pygame as pg

from Functions import Character, Config, Display, Environment, FieldArt, Language, Timing, TournamentUI
from Functions.TournamentBoard import Board, active_stage, score_details, venue_details, field_label
from Functions.TournamentEngine import Match, Season, Team
from Functions.TournamentMatch import Fixture


class TournamentScores(unittest.TestCase):
    def setUp(self):
        pg.font.init()
        self.enterContext(patch.object(Language, 'current', 'zh'))
        self.enterContext(patch.object(Display, 'open_page', side_effect=pg.Surface))
        self.enterContext(patch.object(Display, 'mouse_pos', return_value=(0,0)))
        self.enterContext(patch.object(TournamentUI, 'backdrop', return_value=pg.Surface((1050,750))))
        self.faces = range(len(Character.characterlist))
        self.kits = range(len(Character.shirts))

    def test_two_legs_with_goals_in_extra_time_and_shootout(self):
        s=Season('cup',4,[(0,0)],self.faces,self.kits,home_away=True,seed=87)
        m=s.next_match
        m.finish([(2,1),(2,3)],(4,5),True,(1,1))
        board=Board(s)
        board.begin()
        board.change(('tab','games'))
        for lang, mini, full in (
                ('zh', ['首 2:1','次 1:2','加时 1:1','点球 4:5'],
                 ['总比分  4 - 4','首回合 2 - 1','次回合 1 - 2','加时 1 - 1','点球 4 - 5']),
                ('en', ['L1 2:1','L2 1:2','ET 1:1','PEN 4:5'],
                 ['Aggregate  4 - 4','Leg 1 2 - 1','Leg 2 1 - 2','Extra time 1 - 1','Penalties 4 - 5'])):
            Language.current=lang
            with patch.object(board,'text',wraps=board.text) as draw:
                board.fixture_row(m,245,47)
                labels=[c.args[0] for c in draw.call_args_list]
                self.assertIn('4 - 4', labels)
                self.assertIn('  '.join(mini),labels)
                draw.reset_mock()
                board.tooltip(pg.Rect(45,222,960,47),m)
                message=' '.join(c.args[0] for c in draw.call_args_list)
                for part in full:
                    self.assertIn(part,message)
        self.assertEqual(m.aggregate,(4,4))
        self.assertEqual(m.scores,[(2,1),(2,3)])
        self.assertEqual(m.extra_score,(1,1))

    def test_neutral_ties_goalless_extra_and_legacy(self):
        a,b=Team(0,0),Team(1,1)
        draw=Match(a,b)
        draw.finish([(0,0)])
        self.assertEqual(score_details(draw,True),['平局'])
        self.assertIn('0 - 0',score_details(draw)[0])
        tied=Match(a,b,knockout=True)
        tied.finish([(3,3)],(5,4),True,(0,0))
        self.assertEqual(score_details(tied,True),['常规 3:3','加时 0:0','点球 5:4'])
        won=Match(a,b,knockout=True)
        won.finish([(4,2)],None,True,(2,0))
        self.assertEqual(score_details(won,True),['常规 2:2','加时 2:0'])
        legacy=Match(a,b,1,True,True)
        legacy.finish([(2,0),(1,3)],(5,4),True)
        for compact in (True,False):
            text=' '.join(score_details(legacy,compact))
            self.assertIn('含加时', text)
            self.assertIn('点球',text)
            self.assertNotIn('常规',text)
            self.assertNotIn('加时 0:0',text)

    def test_swiss_home_badges_and_makeup(self):
        for home in (True,False):
            s=Season('swiss',5,[(0,0)],self.faces,self.kits,home_away=home,home_left=True,seed=51)
            board=Board(s)
            board.change(('tab','games'))
            with patch.object(board,'text',wraps=board.text) as text:
                board.draw()
                labels=[c.args[0] for c in text.call_args_list]
                for side in ('主','客'):
                    self.assertEqual(labels.count(side),len(s.rounds[0]) if home else 0)
                self.assertIn('瑞士轮  1 / 4',labels)
                board.change(('calendar',0))
                text.reset_mock()
                board.draw()
                self.assertIn('补赛',[c.args[0] for c in text.call_args_list])
            s.round_index=4
            self.assertEqual(active_stage(s),'瑞士轮补赛')
            self.assertEqual(board.round_title(4),'瑞士轮  补赛')
            with patch.object(Language,'current','en'):
                self.assertEqual(active_stage(s),'Swiss · Make-up')
                self.assertEqual(board.round_title(4),'Swiss  Make-up')

    def test_special_and_old_grounds(self):
        s=Season('cup',4,[(0,0)],self.faces,self.kits,home_away=True,seed=79)
        m=s.next_match
        details=venue_details(s,m)
        self.assertEqual(len(details),3)
        first=m.host-1
        for i,side in enumerate((first,1-first)):
            bg=m.backgrounds[side]
            self.assertIn(bg,Environment.FINAL_BACKGROUNDS)
            self.assertIn(field_label(bg),details[1+i])
        old=Season('cup',4,[(0,0)],self.faces,self.kits,home_away=True,seed=79,tour_rules=4)
        match=old.next_match
        match.finish([(0,1),(0,2)])
        with patch.object(old,'match_venues',side_effect=AssertionError('old backgrounds not recorded')):
            self.assertEqual(len(venue_details(old,match)),1)

    def test_announcement_omits_cpu_and_keeps_player_identity(self):
        frame=pg.Surface((1050,750))
        for popup in (True,False):
            for swapped in (True,False):
                with patch.object(Config,'fixture',Fixture(True,(3,3),(0,2),False)), \
                        patch.object(FieldArt,'player_tag',wraps=FieldArt.player_tag) as tag:
                    Timing.announcement(frame,'FULL TIME',winner=1,final=True,popup=popup,
                                        elapsed=1,score='2 - 0',swapped=swapped)
                    self.assertEqual([c.args[1] for c in tag.call_args_list],['P2'])
                    self.assertEqual(tag.call_args.args[2][0],94 if swapped else (636 if popup else 886)-94)
