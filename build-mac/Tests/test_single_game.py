"""单场比赛从主菜单进入模式选择，开赛和返回共用本次选择。"""
import unittest
from unittest.mock import patch

import pygame as pg

from Functions import Character as ch, Config as f, Display, Environment, Game, Language, Menu


class SingleGameTests(unittest.TestCase):
    def setUp(self):
        self.addCleanup(ch.select_lineup, (ch.p1num,ch.p2num), (ch.shirtnum1,ch.shirtnum2))
        for side, scale in enumerate(f.pitch_goals(), 1):
            self.addCleanup(Environment.set_goal, side, scale)
        for key,value in dict(mode="Time", mode0="Time", draw=False, et=False, tiescore=0,
                              gamespan=60, aimscore=5, goal_scales=[1.,1.], pitch_scale=1.,
                              away_goals=False, away_goals_extra=False, home_side=0,
                              home_backgrounds=[None,None], home_layouts=[None,None],
                              controllers=[0,0], fixture=None, obstacle_layout=0).items():
            self.enterContext(patch.object(f, key, value))
        self.enterContext(patch.object(Display, 'open_page', side_effect=pg.Surface))
        self.enterContext(patch.object(Display, 'mouse_pos', return_value=(0,0)))
        self.enterContext(patch.object(Display, 'canvas_pos', side_effect=lambda p: p))
        self.enterContext(patch.object(Display, 'present'))
        for attr in ('stands','stadium'):
            self.enterContext(patch.object(Game.art, attr, return_value=pg.Surface((1050,750))))

    def navigate(self, page, *actions):
        frames = []
        for action in actions:
            if isinstance(action, tuple):
                frames.append([pg.event.Event(kind, button=1, pos=action)
                               for kind in (pg.MOUSEBUTTONDOWN,pg.MOUSEBUTTONUP)])
            else:
                frames.append([pg.event.Event(pg.KEYDOWN, key=action)])
        with patch.object(Display, 'events', side_effect=frames) as poll:
            destination = page()
            self.assertEqual(poll.call_count, len(frames))
            return destination

    def test_menu_routes_and_primary_labels(self):
        for lang in ('zh','en'):
            with patch.object(Language,'current',lang):
                with patch.object(Menu.art, 'button', wraps=Menu.art.button) as buttons:
                    self.assertEqual(self.navigate(Menu.Menu, (525,496)), "Mode")
                labels = [args[3] for args,_ in buttons.call_args_list]
                self.assertEqual(labels, [Language.tr(k) for k in ('Single game','Tournament','CUSTOMS','SETTINGS')])
                rects = []
                for args, _ in buttons.call_args_list:
                    rect = pg.Rect((0,0), args[2])
                    rect.center = args[1]
                    rects.append(rect)
                self.assertEqual([r.height for r in rects], [60,60,46,46])
                self.assertEqual([b.top-a.bottom for a,b in zip(rects,rects[1:])], [8,8,8])
                for y, route in ((564,'Tournament'),(625,'Customs'),(679,'Config')):
                    self.assertEqual(self.navigate(Menu.Menu, (525,y)), route)

    def test_trophy_arrows_and_gaps(self):
        with Menu.Trophies.using(0):
            # 两个缩小按钮之间的空隙不能截获点击，箭头按奖杯的新中线切换。
            self.assertEqual(self.navigate(Menu.Menu,(525,598),(631,354),(525,652),(525,625)), 'Customs')
            self.assertEqual(Menu.Trophies.selected,1)
            self.assertEqual(self.navigate(Menu.Menu,(419,354),(525,679)), 'Config')
            self.assertEqual(Menu.Trophies.selected,0)

    def test_mode_start_and_return_preserve_selections(self):
        self.assertEqual(self.navigate(Menu.Menu,(342,327),(305,430),(945,520),(525,474)), "Mode")
        players = ch.p1num, ch.p2num, ch.shirtnum1, ch.shirtnum2
        self.assertEqual(f.controllers, [1,0])
        self.assertEqual(self.navigate(Game.Mode, (721,283), (725,218), (725,218),
                                       (721,283), (490,548), (431,670)), "Menu")
        self.assertEqual((f.mode, f.mode0, f.gamespan, f.aimscore), ('Score','Score',90,7))
        self.assertEqual(f.goal_scales, [1.25,1.])
        self.assertEqual(self.navigate(Menu.Menu,(525,474)), 'Mode')
        for choice in ('Penalty','Golden','Free','Time','HomeAway','Score'):
            with self.subTest(mode=choice):
                f.et, f.draw, f.tiescore = True, True, 4
                self.assertEqual(self.navigate(Game.Mode, (725,218), (619,670)), "Game")
                self.assertEqual((f.mode, f.mode0), (choice, choice))
                self.assertEqual((f.gamespan, f.aimscore), (90,7))
                self.assertEqual((f.et, f.draw, f.tiescore), (False,False,0))
                self.assertEqual(f.controllers,[1,0])
                self.assertEqual((ch.p1num,ch.p2num,ch.shirtnum1,ch.shirtnum2), players)

    def test_home_fields_and_keyboard_shortcuts(self):
        self.assertEqual(self.navigate(Game.Mode, (725,218), (563,132), (639,436), pg.K_ESCAPE),'Menu')
        self.assertEqual((f.mode0, f.home_side, f.home_layouts), ('HomeAway',2,[0,1]))
        self.assertEqual(self.navigate(Game.Mode, pg.K_RETURN), 'Game')
        self.assertEqual(f.home_layouts, [0,1])
        self.assertEqual(self.navigate(Game.Mode, pg.K_KP_ENTER), 'Game')
