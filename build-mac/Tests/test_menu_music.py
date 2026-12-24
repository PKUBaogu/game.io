"""菜单换曲、切页、静音和球场音轨的隔离。"""
import unittest
from unittest.mock import patch

import pygame as pg

from Functions import Config, Display, MenuAudio as audio


class MenuMusicTests(unittest.TestCase):
    def setUp(self):
        self.mixer = self.enterContext(patch.object(pg, 'mixer'))
        self.mixer.get_init.return_value = (44100, -16, 2)
        self.mixer.get_num_channels.return_value = 4
        self.music = self.mixer.music
        self.music.get_busy.return_value = False
        self.music.get_volume.return_value = .125
        self.music.get_pos.return_value = 0
        self.enterContext(patch.object(audio, '_champions_position', 0))
        self.enterContext(patch.object(Config, 'music_enabled', True))
        self.enterContext(patch.object(Config, 'sfx_enabled', True))
        self.enterContext(patch.object(audio, '_playing', None))
        self.enterContext(patch.object(audio, '_last_menu', None))

    def test_idle_page_finishes_without_a_keypress(self):
        self.assertEqual(len(audio.TRACKS),4)
        self.assertTrue(all(path.is_file() for path in audio.TRACKS))
        self.assertTrue(audio.enter("Menu"))
        previous = audio._playing
        with patch.object(pg.event,'get',return_value=[]):
            for i in range(20):
                self.assertEqual(list(Display.events()), [])
                self.assertNotEqual(previous,audio._playing)
                self.assertIn(audio._playing,audio.TRACKS)
                previous = audio._playing
                self.music.play.assert_called_with(loops=0, fade_ms=450)
        self.assertEqual(self.music.play.call_count,21)

    def test_only_champions_uses_the_loop(self):
        self.assertTrue(audio.enter('Menu'))
        self.music.get_busy.return_value=True
        self.assertTrue(audio.enter('Tournament'))
        self.assertIn(audio._playing, audio.TRACKS)
        self.music.play.assert_called_once()
        self.assertTrue(audio.enter('Champions'))
        self.assertEqual(audio._playing, audio._TOURNAMENT)
        self.music.play.assert_called_with(loops=-1, fade_ms=450)
        self.assertTrue(audio.enter('Champions'))
        self.assertEqual(self.music.play.call_count,2)
        self.music.get_busy.return_value=False
        audio.update()
        self.assertEqual(audio._playing, audio._TOURNAMENT)
        self.assertTrue(audio.enter('Tournament'))
        self.assertIn(audio._playing, audio.TRACKS)

    def test_champions_music_stops_for_match_and_resumes_on_board(self):
        from Functions import MatchAudio
        from Functions.TournamentMatch import Fixture
        self.assertTrue(audio.enter('Champions'))
        self.music.get_busy.return_value=True
        fixture = Fixture(True,(3,4),(1,0),False,champions=True)
        self.music.get_pos.return_value = 12500
        with patch.object(Config,'fixture',fixture):
            self.assertTrue(audio.enter('Game'))
            crowd=MatchAudio.Crowd(1)
            crowd.start()
            self.assertEqual(audio._playing, audio._STADIUM)
            self.music.load.assert_called_with(str(audio._STADIUM))
            self.music.stop.assert_called_once()
            self.mixer.Sound.assert_not_called()
            crowd.pause(True)
            self.music.get_busy.return_value=False
            audio.update()
            self.music.pause.assert_called_once()
            crowd.pause(False)
            self.music.get_busy.return_value=True
            self.music.unpause.assert_called_once()
            self.assertTrue(audio.enter('Statistics'))
            self.assertEqual(audio._playing, audio._STADIUM)
            self.assertEqual(self.music.play.call_count,2)
            crowd.close()
        self.assertTrue(audio.enter('Champions'))
        self.assertEqual(audio._playing, audio._TOURNAMENT)
        self.music.set_pos.assert_called_once_with(12.5)
        self.music.set_volume.assert_called_with(audio._VOLUME)
        self.assertEqual(self.music.play.call_count,3)
        self.music.get_pos.return_value = 7200
        self.assertTrue(audio.enter('Game'))
        self.assertTrue(audio.enter('Champions'))
        self.music.set_pos.assert_called_with(19.7)
        self.assertTrue(audio.enter('Tournament'))
        self.assertEqual(audio._champions_position, 0)
        self.assertIn(audio._playing,audio.TRACKS)
        Config.music_enabled=False
        self.assertFalse(audio.enter('Champions'))
        self.assertIsNone(audio._playing)

    def test_extra_time_and_penalties_never_restart_the_anthem(self):
        from Functions import TournamentMatch as tm
        from Functions.TournamentEngine import Team
        phases = []
        self.assertTrue(audio.enter('Champions'))
        self.music.get_busy.return_value=True
        def phase():
            self.assertTrue(audio.enter('Game'))
            self.assertEqual(audio._playing, audio._STADIUM)
            phases.append((Config.mode,Config.et))
            tm.Statistics.score1 = 5 if Config.mode == 'Penalty' else 1
            tm.Statistics.score2 = 4 if Config.mode == 'Penalty' else 1
            return 'Continue'
        with patch.object(tm.Game,'Game',side_effect=phase), patch.object(tm.Character,'select_lineup'), \
             patch.object(tm.Statistics,'score1',0), patch.object(tm.Statistics,'score2',0):
            tm.play(Team(0,0,1),Team(1,1),0,True,False,0,champions=True)
        self.assertEqual(phases,[('Time', False),('Time', True),('Penalty', True)])
        self.assertEqual([args[0] for args,_ in self.music.load.call_args_list],
                         list(map(str,(audio._TOURNAMENT,audio._STADIUM,audio._TOURNAMENT))))

    def test_menu_switches_keep_progress_and_game_pause_stays_silent(self):
        self.assertTrue(audio.enter('Menu'))
        first = audio._playing
        self.music.get_busy.return_value=True
        for page in ('Mode','Help','Menu','Settings'):
            self.assertTrue(audio.enter(page))
            audio.update()
            self.assertEqual(audio._playing,first)
        self.music.play.assert_called_once()
        self.assertTrue(audio.enter('Game'))
        self.music.play.assert_called_with(loops=-1, fade_ms=320)
        self.assertTrue(audio.enter('Statistics'))
        self.music.get_busy.return_value=False
        audio.update()
        self.assertEqual(audio._playing,audio._STADIUM)
        self.assertEqual(self.music.play.call_count,2)
        self.assertTrue(audio.enter('Menu'))
        self.assertNotEqual(audio._playing,first)

    def test_music_and_sfx_switches_are_independent(self):
        Config.sfx_enabled=False
        self.assertTrue(audio.enter('Menu'))
        self.assertIn(audio._playing,audio.TRACKS)
        self.mixer.Channel.return_value.stop.assert_called()
        Config.music_enabled=False
        audio.update()
        self.assertIsNone(audio._playing)
        self.music.stop.assert_called_once()
        audio.update()
        self.assertFalse(audio.enter('Settings'))
        self.music.play.assert_called_once()
        Config.music_enabled=True
        self.assertTrue(audio.enter('Menu'))
        self.assertEqual(self.music.play.call_count,2)
        self.music.get_volume.return_value=0
        audio.update()
        self.music.set_volume.assert_called_with(0)

    def test_bad_files_do_not_stop_rotation(self):
        first,second,third,last = audio.TRACKS
        with patch.object(audio._rng,'shuffle'):
            self.assertTrue(audio.enter('Menu'))
            self.assertEqual(audio._playing,first)
            self.music.load.side_effect = [pg.error('bad OGG'),OSError(),None]
            audio.update()
            self.assertEqual(audio._playing,last)
            self.music.load.side_effect = [OSError()]*3+[None]
            audio.update()
            self.assertEqual(audio._playing,last)
            self.music.load.side_effect = pg.error('bad OGG')
            audio.update()
            self.assertIsNone(audio._playing)
            self.mixer.get_init.return_value=None
            self.assertFalse(audio.enter('Menu'))
