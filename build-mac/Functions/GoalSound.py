"""比赛音效按需加载，欢呼、击球和裁判哨可同时播放。"""
import pygame

from Functions import Config, Obstacles


_sounds = {}
_low_sounds = {}
SUPPORT = ("support1", "support2")
# 循环音乐与三秒一次的喊声各用独立通道，普通音效不会抢占。
MOON_CHANNEL = 0
SIU_CHANNEL = 1
ITEMS = {
    "Biggoal":"goal", "Jumpaug":"jump", "Speedaug":"speed", "Power":"power",
    "Big":"big", "Small":"small", "Freeze":"ice", "Disable":"injury",
    "Wind":"gust", "Slope":"slope", "Bigball":"bigball",
    "Bouncyball":"rubber", "Dullball":"thud", "Sand":"sand",
    "Slippery":"slip", "Rain":"rain", "Moonwalk":"nogravity",
    "Pit":"hole", "Mud":"mud", "Pond":"water", "Streaker":"siu",
}


def field_gain():
    return 1.2 if Obstacles.ceiling_drop(Config.obstacle_layout) else 1.0


def _sound(name):
    if name not in _sounds:
        if name == "item_siu":
            # 可选的用户录音。没有文件或无法解码时使用内置金球奖现场喊声。
            try:
                _sounds[name] = pygame.mixer.Sound("Resources/siu.wav")
            except (pygame.error, OSError):
                pass
        if name not in _sounds:
            _sounds[name] = pygame.mixer.Sound(f"Resources/{name}.wav")
    gain = field_gain()
    if gain == 1:
        return _sounds[name]
    if name not in _low_sounds:
        # 通道音量的上限为 1，直接提高波形幅度，满音量哨声和主队进球同样增益。
        # 混音器使用默认的 16 位有符号 PCM，所有原始音效均留有足够余量。
        raw = _sounds[name].get_raw()
        try:
            import audioop
            amplified = audioop.mul(raw, 2, gain)
        except ImportError:  # Python 3.13 以后不再附带 audioop。
            from array import array
            amplified = array("h", (min(32767,max(-32768,round(x*gain)))
                                   for x in array("h",raw))).tobytes()
        _low_sounds[name] = pygame.mixer.Sound(buffer=amplified)
    return _low_sounds[name]


def _channel(name):
    # 只在需要时扩容。直接从第 2 号起分配，避免强制播放哨声时打断整段音乐。
    size = pygame.mixer.get_num_channels()
    if size < 14:
        size = 14
        pygame.mixer.set_num_channels(size)
    if name == "item_siu":
        return pygame.mixer.Channel(SIU_CHANNEL)
    first = 2 if name in ("goal_cheer","kickoff","halftime","fulltime") else 4
    for index in range(first,size):
        channel = pygame.mixer.Channel(index)
        if not channel.get_busy():
            return channel
    if first==2:
        return pygame.mixer.Channel(2 if name=="goal_cheer" else 3)


def _play(name, volume=1.0):
    try:
        if not Config.sfx_enabled or not pygame.mixer.get_init():
            return
        sound = _sound(name)
        # 音量只影响这一次播放，不去改动已缓存的音效或上一次进球的音量。
        channel = _channel(name)
        if channel is not None:
            channel.set_volume(volume)
            channel.play(sound, loops=0)
            return channel
    except (pygame.error, OSError, NotImplementedError):
        # 没有可用声卡或音效资源时仍然允许比赛继续。
        return


def play(side=0, home=0):
    # 音频文件预留了主队进球的增量，普通庆祝与此前版本音量一致。
    volume = 0.72 if not home or not side else 1.0 if home == side else 0.34
    return _play("goal_cheer", volume)


def finish(winner, home):
    # 决胜瞬间已有进球/扑救欢呼时，接续一次终场欢呼，避免两条相同波形重叠削波。
    for bank in (_sounds, _low_sounds):
        current = bank.get("goal_cheer")
        if current and current.get_num_channels():
            current.fadeout(120)
    return play(winner, home)


def item(tag):
    return _play("item_"+ITEMS[tag], .78 if tag=="Streaker" else .63)


def ground(tag):
    return _play("item_"+tag, .81)


def material(active):
    if (0,"Bouncyball") in active:
        return "item_rubber"
    if (0,"Dullball") in active:
        return "item_thud"


def bounce(strength, sound=None):
    return _play(sound or "bounce", min(1.0, 0.23 + strength / 265))


def body(strength):
    return _play("body", min(.88, .36 + strength / 260))


def post(strength):
    return _play("post", min(1.0, 0.46 + strength / 245))


def fans(side, home, variant):
    if home and side:
        return _play(variant, 0.95) if side == home else _play("boo", 0.7)
    return _play(variant, 0.43)


def quiet_fans():
    """只淡出看台声，保留本次进球庆祝和裁判哨。"""
    try:
        if pygame.mixer.get_init():
            for bank in (_sounds, _low_sounds):
                for name in (*SUPPORT, "boo"):
                    if name in bank:
                        bank[name].fadeout(140)
    except (pygame.error, NotImplementedError):
        return


def kick(sound=None):
    _play(sound or "kick")


def kickoff():
    _play("kickoff")


def halftime():
    _play("halftime")


def fulltime():
    _play("fulltime")
