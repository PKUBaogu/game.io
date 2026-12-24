"""球星与自定义球员共用名册界面。显示顺序独立于赛事表、球衣和照片编号。"""
from Functions import Character as ch, Storage
from Functions.ChampionsRoster import STAR_KEYS


_ORDER = "world-order.json"


def _player(index):
    return next(player for player in ch.characterlist if player.key == STAR_KEYS[index])


def players():
    stars = [player for player in ch.characterlist if player.key in STAR_KEYS]
    return Storage.ordered(stars, ch.CUSTOM, _ORDER)


def move(source, target):
    stars = players()
    stars.insert(target, stars.pop(source))
    Storage.save_order(stars, ch.CUSTOM, _ORDER)


def alphabetize():
    Storage.save_order(Storage.alphabetical(players()), ch.CUSTOM, _ORDER)


def _draw(scene, index, mouse):
    """打包自检也使用正式页面的绘制入口。"""
    from Functions import Menu
    return Menu._collection(False, world=True, preview=(scene, index, mouse))


def run():
    from Functions import Menu
    with Storage.player_changes(ch.CUSTOM) as history:
        return Menu._collection(False, history, world=True)
