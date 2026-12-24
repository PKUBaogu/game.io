"""由菜单和球场共用唯一的音乐通道，同组页面之间沿用当前播放进度。"""
from pathlib import Path
from random import SystemRandom

import pygame

from Functions import Config, GoalSound


_PAGES = {"Menu", "Tournament", "Champions", "Mode", "Customs", "Wardrobe", "Aboutitems", "Settings", "Config", "Help"}
_STADIUM = Path("Resources/terraces.ogg")
_TOURNAMENT = Path("Resources/tournament.ogg")
_CHAMPIONS_LOOP_MS = 164698  # 随包 OGG 时长，取整到混音器返回的毫秒精度。
_VOLUME = 0.13
_champions_position = 0
_playing = None
_moon = None
TRACKS = tuple(Path("Resources") / f"menu{i}.ogg" for i in (1, 2, 3, 4))
_rng = SystemRandom()
_last_menu = None


def _volume(track):
    if track == _STADIUM:
        return .38 * GoalSound.field_gain()
    return _VOLUME


def _menu_order():
    """先随机试其他曲目，只有其他曲目都缺失或损坏才重播上一首。"""
    choices = [path for path in TRACKS if path != _last_menu]
    _rng.shuffle(choices)
    if _last_menu in TRACKS:
        choices.append(_last_menu)
    return choices


def moonwalk(active, paused=False):
    """单独循环月球音乐，原来的看台或菜单音轨保持播放进度。"""
    global _moon
    try:
        if not pygame.mixer.get_init():
            return
        channel = pygame.mixer.Channel(GoalSound.MOON_CHANNEL)
        volume = _volume(_playing)
        if not active or not Config.music_enabled:
            channel.stop()
        else:
            if _moon is None:
                _moon = pygame.mixer.Sound("Resources/moonwalk.ogg")
            if not channel.get_busy():
                channel.set_volume(.32 * GoalSound.field_gain())
                channel.play(_moon, loops=-1, fade_ms=100)
            if paused:
                channel.pause()
            else:
                channel.unpause()
                # 比赛保留较轻的人群声，练习场避免两首音乐重叠。
                volume = volume*.38 if _playing==_STADIUM else 0
        if _playing:
            pygame.mixer.music.set_volume(volume)
    except (pygame.error, OSError, NotImplementedError):
        return


def _start(tracks, volume):
    global _playing, _last_menu, _champions_position
    music = pygame.mixer.music
    if _playing == _TOURNAMENT and tracks == (_STADIUM,):
        # get_pos 只计本次播放的毫秒数，不含上次的起点。
        _champions_position = (_champions_position + max(0, music.get_pos())) % _CHAMPIONS_LOOP_MS
    elif _TOURNAMENT not in tracks:
        _champions_position = 0
    if _playing:
        music.stop()
        music.unload()
        _playing = None
    for path in tracks:
        if not path.is_file():
            continue
        stadium = path == _STADIUM
        try:
            music.load(str(path))
            music.set_volume(volume)
            music.play(loops=-1 if stadium or path == _TOURNAMENT else 0, fade_ms=320 if stadium else 450)
            if path == _TOURNAMENT and _champions_position:
                try:
                    music.set_pos(_champions_position / 1000)
                except (pygame.error, NotImplementedError):
                    _champions_position = 0
        except (pygame.error, OSError):
            continue
        _playing = path
        if path in TRACKS:
            _last_menu = path
        return True
    return False


def update():
    """即使页面没有输入也检查曲终。暂停的球场声不会触发换曲。"""
    global _playing
    if _playing is None:
        return
    try:
        if not pygame.mixer.get_init():
            _playing = None
        elif not Config.music_enabled:
            enter("Menu")
        elif _playing == _STADIUM:
            # 暂停、换边和恢复由比赛控制。
            return
        elif not pygame.mixer.music.get_busy():
            # 练习场月球漫步时菜单音乐处于静音，换曲也沿用这个音量。
            tracks = (_TOURNAMENT,) if _playing == _TOURNAMENT else _menu_order()
            _start(tracks, pygame.mixer.music.get_volume())
    except (pygame.error, OSError, NotImplementedError):
        _playing = None


def enter(page):
    """只有欧冠赛事页面使用主题曲。所有对局及局内统计都使用球场环境声。"""
    global _playing
    stadium = page in ("Game", "Statistics")
    tracks = (_STADIUM,) if stadium else TRACKS if page in _PAGES else ()
    if page == "Champions" and _TOURNAMENT.is_file():
        tracks = (_TOURNAMENT,)
    volume = _volume(tracks[0] if tracks else None)
    try:
        if not pygame.mixer.get_init():
            _playing = None
            return False
        music = pygame.mixer.music
        if not Config.sfx_enabled:
            for index in range(1,pygame.mixer.get_num_channels()):
                pygame.mixer.Channel(index).stop()
        if not Config.music_enabled:
            moonwalk(False)
            tracks = ()
        if _playing in tracks and music.get_busy():
            music.set_volume(volume)
            return True
        return _start(_menu_order() if tracks is TRACKS else tracks, volume)
    except (pygame.error, OSError, NotImplementedError):
        _playing = None
    return False
