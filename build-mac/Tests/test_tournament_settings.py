"""设置主页和高级设置的切换、应用与存档兼容性。所有读写均隔离在临时目录。"""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import pygame as pg

from Functions import Button, Config, Display, Language, Settings


APPLY = (525, 682)
RESET = (200, 38)
SWITCH_PAGE = (838, 38)
SOLO_OFF = (566, 139)
SOLO_ON = (802, 139)
REPLAY = (826, 229)


class SinglePlayerPreferences(unittest.TestCase):
    def setUp(self):
        self.addCleanup(Settings.Character.refresh_identities)
        folder = Path(self.enterContext(TemporaryDirectory()))
        for obj, field, name in ((Config, 'ANIMATION_FILE', 'animation.json'),
                                 (Config, 'ITEM_FILE', 'items.json'), (Button, 'FONT_FILE', 'fonts.json')):
            self.enterContext(patch.object(obj, field, folder / name))
        for name in Config.DEFAULTS.__dataclass_fields__:
            if hasattr(Config, name):
                self.enterContext(patch.object(Config, name, getattr(Config.DEFAULTS, name)))
        self.enterContext(patch.object(Button, 'all_caps', False))
        self.enterContext(patch.object(Button, 'selected_fonts', Button.default_fonts()))
        self.enterContext(patch.object(Display, 'fullscreen', Config.DEFAULTS.fullscreen))
        self.enterContext(patch.object(Display, 'resizable', Config.DEFAULTS.resizable))
        self.enterContext(patch.object(Display, 'open_page', side_effect=pg.Surface))
        self.enterContext(patch.object(Display, 'mouse_pos', return_value=(0, 0)))
        self.enterContext(patch.object(Display, 'canvas_pos', side_effect=lambda p: p))
        self.enterContext(patch.object(Display, 'present'))
        self.enterContext(patch.object(Settings.art, 'stands', return_value=pg.Surface((1050, 750))))

    def configure(self, *actions, lang='zh'):
        """每帧只发送一次点击或按键，翻页后先让新页面绘制并建立点击区域。"""
        frames = [[pg.event.Event(pg.MOUSEBUTTONDOWN, pos=action, button=1)
                   if isinstance(action, tuple) else pg.event.Event(pg.KEYDOWN, key=action)]
                  for action in actions]
        with patch.object(Language, 'current', lang), patch.object(Display, 'events', side_effect=frames) as poll:
            self.assertEqual(Settings.Config(), 'Menu')
            self.assertEqual(poll.call_count, len(actions))

    def single_keys_saved(self):
        return Config.load_animation()[Config._PREFERENCES.index('single_player_keys')+1]

    def test_default_game_speed_and_reset(self):
        self.assertEqual(Settings._numeric_values(Config)['dt'], 22)
        Config.dt = .031
        self.configure(RESET, APPLY)
        self.assertEqual(Config.dt, .022)

    def test_home_only_opens_settings_for_key_changes(self):
        from Functions import Menu
        for language in ('zh','en'):
            with patch.object(Language, 'current', language):
                with patch.object(Settings.art, 'button', wraps=Settings.art.button) as buttons, \
                        patch.object(Display, 'events', return_value=[
                            pg.event.Event(pg.MOUSEBUTTONDOWN, pos=(525,678), button=1)]):
                    self.assertEqual(Menu.Menu(), 'Config')
                labels = [args[3] for args, _ in buttons.call_args_list]
                self.assertNotIn(Language.tr('Keys & names'), labels)
                self.assertFalse(Config.ANIMATION_FILE.exists())
        self.configure(SOLO_OFF, APPLY)
        self.assertFalse(self.single_keys_saved())

    def test_old_and_invalid_settings(self):
        self.assertTrue(self.single_keys_saved())
        for data in ({'goal_wait': 2}, {'single_player_keys': 'false'}, {'single_player_keys': 0}):
            Config.ANIMATION_FILE.write_text(json.dumps(data), 'utf8')
            self.assertTrue(self.single_keys_saved())

    def test_custom_controls_and_display_names_persist(self):
        options = ('solo_wad','solo_p','shirt_names')
        def saved():
            values = dict(zip(Config._PREFERENCES, Config.load_animation()[1:]))
            return tuple(values[name] for name in options)
        Config.ANIMATION_FILE.write_text('{"solo_wad":1,"solo_p":"false","shirt_names":null}', 'utf8')
        self.assertEqual(saved(), (False,False,False))
        for lang, steps, expected in (
                ('zh', [SOLO_OFF, (802,181), (802,223), (802,265), APPLY], (True,True,True)),
                ('en', [(566,181), SWITCH_PAGE, SWITCH_PAGE, APPLY], (False,True,True)),
                ('zh', [RESET, APPLY], (False,False,False))):
            self.configure(*steps, lang=lang)
            self.assertEqual(tuple(getattr(Config,key) for key in options),expected)
            ch = Settings.Character
            self.assertEqual(ch.p1.nick, ch.shirts[ch.shirtnum1].nick if expected[2] else ch.characterlist[ch.p1num].nick)
            self.assertTrue(Config.single_player_keys)
            self.assertEqual(saved(),expected)

    def test_settings_are_on_their_own_pages(self):
        def labels(*actions):
            with patch.object(Settings.art, 'label', wraps=Settings.art.label) as text:
                self.configure(*actions)
            return [args[1] for args, _ in text.call_args_list]

        main = labels(APPLY)
        both = labels(SWITCH_PAGE, APPLY)
        advanced = both[len(main):]
        self.assertIn('高级设置', main)
        for label in ('键位与名称', '移动与跳跃', '名称显示', '主客场比赛', '道具'):
            self.assertIn(label, main)
            self.assertNotIn(label, advanced)
        for label in ('比赛设置', '进球动画', '终场动画', '背景音乐', '音效', '中文字体', '英文字体', '英文字母全部大写'):
            self.assertNotIn(label, main)
            self.assertIn(label, advanced)
        keys = {'单人键位', '开启单人键位', '使用单人键位', '默认单人键位'}
        self.assertEqual(sum(label in keys for label in main), 1)
        self.assertFalse(keys.intersection(advanced))

    def test_advanced_apply_and_reset_include_both_pages(self):
        self.configure(SOLO_OFF, SWITCH_PAGE, REPLAY, (870,322), (870,359), (650,580), APPLY)
        self.assertFalse(self.single_keys_saved())
        self.assertTrue(Config.goal_replay)
        self.assertFalse(Config.music_enabled)
        self.assertFalse(Config.sfx_enabled)
        self.assertTrue(Button.all_caps)
        saved = json.loads(Config.ANIMATION_FILE.read_text('utf8'))
        self.assertTrue(saved['goal_replay'])
        self.assertFalse(saved['music_enabled'])
        self.assertFalse(saved['sfx_enabled'])
        self.assertTrue(json.loads(Button.FONT_FILE.read_text('utf8'))['all_caps'])
        self.configure(RESET, APPLY, lang='en')
        self.assertTrue(self.single_keys_saved())
        self.assertFalse(Config.goal_replay)
        self.assertTrue(Config.music_enabled)
        self.assertTrue(Config.sfx_enabled)
        self.assertFalse(Button.all_caps)

    def test_advanced_back_and_escape_keep_pending_changes(self):
        for back in (SWITCH_PAGE, pg.K_ESCAPE):
            with self.subTest(back=back):
                self.configure(RESET, SOLO_OFF, SWITCH_PAGE, REPLAY, (870,322), back, APPLY, lang='en')
                self.assertFalse(self.single_keys_saved())
                saved = json.loads(Config.ANIMATION_FILE.read_text('utf8'))
                self.assertTrue(saved['goal_replay'])
                self.assertFalse(saved['music_enabled'])
                self.assertTrue(saved['sfx_enabled'])
                self.configure(SOLO_ON, APPLY)
                self.assertTrue(self.single_keys_saved())
                self.assertTrue(Config.goal_replay)

    def test_match_options_animations_and_fonts_survive_page_switch(self):
        defaults = Button.default_fonts()
        self.configure(SWITCH_PAGE, (418,150), pg.K_7, (479,190), (418,230), (418,270),
                       (775,149), (775,189), (491,497), (905,497),
                       (418,310), pg.K_3, pg.K_2, SWITCH_PAGE, APPLY, lang='en')
        self.assertEqual(Config.waittime, 7)
        self.assertEqual(Config.stoptime, Config.DEFAULTS.stoptime + .5)
        self.assertTrue(Config.halftime)
        self.assertFalse(Config.stoppage)
        self.assertFalse(Config.goal_popup)
        self.assertFalse(Config.end_popup)
        self.assertEqual(Config.dt, .032)
        for lang, original in defaults.items():
            options = list(Button.FONTS[lang])
            expected = options[(options.index(original)+1) % len(options)]
            self.assertEqual(Button.selected_fonts[lang], expected)
            self.assertEqual(Button.load_fonts()[lang], expected)
