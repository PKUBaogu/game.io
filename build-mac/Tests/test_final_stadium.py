"""专用日夜场不改变菜单可选数量、比赛随机序列、场地尺寸或回放。"""
import random
import unittest
from io import BytesIO

import pygame as pg

from Functions import Environment as env, FieldArt, FinalStadium, GoalReplay


class FinalsStadiumTests(unittest.TestCase):
    def test_switchable_lights_and_team_palette(self):
        red = (240,20,40)
        blue = (19,71,240)
        for night in (False,True):
            off = FinalStadium.render(night,(red,red),False)
            on = FinalStadium.render(night,(red,red),True)
            other = FinalStadium.render(night,(blue,blue),True)
            striped = FinalStadium.render(night,(red,blue),True)
            self.assertGreater(on.get_at((525,287)).g, off.get_at((525,287)).g)
            def seats(surface):
                return pg.transform.average_color(surface,pg.Rect(25,539,1000,45))
            self.assertGreater(seats(on)[0],seats(other)[0]+12)
            self.assertGreater(seats(other)[2],seats(on)[2]+12)
            self.assertTrue(seats(on)[2]<seats(striped)[2]<seats(other)[2])
            self.assertEqual(other.get_at((525,100)),on.get_at((525,100)))
            self.assertEqual(off.get_at((525,100)),on.get_at((525,100)))

    def test_crowd_motion_stops_with_clock_and_respects_clip(self):
        state=random.getstate()
        for lights in (False,True):
            bg=FinalStadium.render(True,None,lights)
            pixels=pg.image.tobytes(bg,'RGB')
            def frame(ms):
                scene=bg.copy()
                crop=pg.Rect(25,300,955,220)
                scene.set_clip(crop)
                FinalStadium.animate(scene,True,None,ms,lights)
                self.assertEqual(crop,scene.get_clip())
                scene.set_clip(None)
                inside=pg.image.tobytes(scene.subsurface(crop),'RGB')
                scene.blit(bg,crop,crop)
                self.assertEqual(pg.image.tobytes(scene,'RGB'),pixels)
                return inside
            self.assertEqual(frame(458),frame(458))
            self.assertNotEqual(frame(458),frame(1213))
            self.assertEqual(pg.image.tobytes(bg,'RGB'),pixels)
        self.assertEqual(state,random.getstate())

    def test_private_choices_and_local_randomness(self):
        self.assertEqual(env.bgtotal, len(env.BACKGROUNDS))
        self.assertEqual(env.FINAL_BACKGROUNDS, (env.bgtotal+1,env.bgtotal+2))
        before = random.getstate()
        FinalStadium.render.cache_clear()
        day, night = map(env.background,env.FINAL_BACKGROUNDS)
        self.assertEqual(random.getstate(), before)
        self.assertEqual(day.get_size(),(1050,750))
        self.assertNotEqual(day.get_at((525,140)),night.get_at((525,140)))
        self.assertIs(env.background(env.FINAL_BACKGROUNDS[0]),day)
        self.assertIs(env.background(env.FINAL_BACKGROUNDS[1]),night)

    def test_pitch_stats_and_goal_recordings(self):
        if pg.display.get_surface() is None:
            initialized = pg.display.get_init()
            pg.display.set_mode((1,1),pg.HIDDEN)
            if initialized:
                self.addCleanup(pg.display.init)
            self.addCleanup(pg.display.quit)
        grass = pg.Rect(0,590,1050,160)
        standard = pg.image.tobytes(FieldArt.stadium(1).subsurface(grass),'RGB')
        recorder = GoalReplay.Recorder()
        for bg in env.FINAL_BACKGROUNDS:
            pitch = FieldArt.stadium(bg)
            self.assertEqual(pg.image.tobytes(pitch.subsurface(grass),'RGB'),standard)
            self.assertEqual(FieldArt.stands(bg).get_size(),(1050,750))
            self.assertEqual(FieldArt.stadium(bg,440,218,186).get_size(),(440,218))
            recorder.sample(pitch,0)
            clip=recorder.goal(pitch,.1)
            recorder.after(pitch,GoalReplay.AFTER)
            decoded=pg.image.load(BytesIO(next(clip.frames())), 'goal.jpg')
            self.assertEqual(decoded.get_size(),pitch.get_size())
            for a,b in zip(decoded.get_at((525,140)),pitch.get_at((525,140))):
                self.assertLess(abs(a-b),12)
        recorder.tape.file.close()
