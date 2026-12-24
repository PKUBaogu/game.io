"""赛事只存抽签种子、稳定的资源标识和玩家赛果，读档时按原顺序重演。"""
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

import pygame

from Functions import Character as ch, Config, Environment, Obstacles, Trophies
from Functions.TournamentEngine import Season
from Functions.TournamentFaces import reserves
from Functions.GamePaths import SAVES

SAVE = SAVES / 'tournament.json'
SLOTS = tuple(range(1, 31))
SAVE_VERSION = 9
CHAMPIONS_VERSION = 10
# 新版存档可以沿用旧规则重演，但旧版存档不得引用尚未存在的规则。
DRAW_RULES = {6: 2, 7: 3, 8: 4, 9: 5, CHAMPIONS_VERSION: 5}


def slot_path(slot):
    """第一格沿用旧档路径，其他存档独立读写。"""
    if type(slot) is not int or slot not in SLOTS:
        raise ValueError('Unknown tournament slot')
    return SAVE if slot == 1 else SAVE.with_name(f'{SAVE.stem}-{slot}{SAVE.suffix}')


def prepare():
    """过滤使用同一张常态照片的自建角色，保留普通模式的完整名单。"""
    unique = {}
    for i, player in enumerate(ch.characterlist):
        if player.key.startswith(('club-', 'reserve-')):
            continue
        photo = pygame.image.tobytes(player.sides[0][0], "RGBA")
        unique.setdefault(photo, i)
    return list(unique.values())


class Progress:
    def __init__(self, options, humans, faces, kits, seed=None, slot=1):
        self.path = slot_path(slot)
        self.slot = slot
        options = dict(options)
        champions = options.get('champions') is not None
        if champions:
            from Functions.ChampionsEngine import FORMAT
            options.update(FORMAT)
            options.setdefault('ucl_rules', 3)
            options.setdefault('avoid_country', True)
            options.setdefault('seconds', 60)
        else:
            options.pop('champions', None)
        options.setdefault('trophy', Trophies.selected)
        options.setdefault('tour_rules', DRAW_RULES[SAVE_VERSION])
        self.season = Season(**options, humans=humans, faces=faces, kits=kits, seed=seed,
                             field_counts=(Environment.bgtotal, len(Obstacles.NAMES)))
        if self.season.custom_fields and any(
                bg > Environment.bgtotal or layout >= len(Obstacles.NAMES)
                for bg, layout in self.season.venues):
            raise ValueError('Invalid venue')
        self.events = []
        # 只要求实际出场的资源存在。未抽中的位置仍需保留，以便按种子恢复原签表。
        used_faces = {p.face for p in self.season.teams}
        used_kits = {p.kit for p in self.season.teams}
        if any(i < 0 for i in used_faces | used_kits):
            raise ValueError('Missing tournament assets')
        self.data = dict(version=CHAMPIONS_VERSION if champions else SAVE_VERSION,
                         options=options, seed=self.season.seed,
                         faces=[ch.characterlist[i].key if i in used_faces else None for i in faces],
                         kits=[ch.shirts[i].key if i in used_kits else None for i in kits],
                         humans=[[faces.index(f), kits.index(k)] for f, k in humans],
                         events=self.events)

    def update(self, result):
        # 比分按当场左右顺序记录，读档时须在同一时刻还原站位切换。
        if isinstance(result, dict):
            if result == {'upgrade_sides': True} and self.season.legacy:
                self.season.upgrade_sides()
            elif result == {'order_bracket': True} and not self.season.ordered:
                self.season.order_bracket()
            elif result == {'modern_play': True} and not self.season.modern_play:
                self.season.modern_play = True
            elif result == {'classic_levels': True} and self.season.replay_levels is not None:
                self.season.replay_levels = self.season.fixed_replay_levels
            elif result == {'standard_difficulty': True} and self.season.replay_levels is not None:
                self.season.replay_levels = None
                self.season.fixed_replay_levels = None
            elif 'forfeit' in result:
                self.season.forfeit(result['forfeit'])
            elif type(result.get('home_left')) is bool:
                self.season.set_home_left(result['home_left'])
            else:
                raise ValueError('Invalid tournament action')
        elif result is None:
            if self.season.next_match or self.season.champion:
                raise ValueError("Not a CPU round")
            self.season.advance()
        else:
            self.season.record(*result)
        self.events.append(result)

    def set_home_left(self, value):
        if self.season.home_left != value:
            self.update({'home_left': value})

    def save(self):
        pending = self.path.with_suffix('.json.tmp')
        try:
            self.path.parent.mkdir(exist_ok=True)
            pending.write_text(json.dumps(self.data, ensure_ascii=False), 'utf8')
            pending.replace(self.path)
        except OSError:
            return False
        return True

    def export_txt(self, path):
        """用 UTF-8 纯文本保存可重演的赛事。对话框负责询问是否覆盖已有文本。"""
        target = Path(path)
        if target.suffix.lower() != '.txt':
            raise ValueError('Please choose a .txt file')
        stream = NamedTemporaryFile(mode='w', encoding='utf-8', dir=target.parent, delete=False)
        pending = Path(stream.name)
        try:
            with stream:
                json.dump(self.data, stream, ensure_ascii=False, indent=2)
            pending.replace(target)
        finally:
            pending.unlink(missing_ok=True)

    @classmethod
    def import_txt(cls, faces, path, slot=1):
        """先在内存中校验并重演，只有确认导入时才写入目标存档。"""
        source = Path(path)
        if source.suffix.lower() != '.txt' or not source.is_file():
            raise ValueError('Please choose a .txt file')
        # 文本只含比赛设置、资源标识和赛果，不嵌入图片，也不执行文件内的代码。
        limit = 2 * 1024 * 1024
        with source.open('rb') as stream:
            raw = stream.read(limit+1)
        if len(raw) > limit:
            raise ValueError('Oversized tournament text')
        data = json.loads(raw.decode('utf-8-sig'))
        _validate_text(data)
        game = cls._restore(faces, slot, data)
        # 在确认覆盖前排除错误转义及不一致的旧版组数，避免写出无法再次读取的文件。
        json.dumps(game.data, ensure_ascii=False, allow_nan=False).encode('utf-8')
        s = game.season
        if s.mode == 'groups' and (s.group_count != len(s.groups)
                                   or s.tour_rules == 1 and s.qualified_count != 2*len(s.groups)):
            raise ValueError('Inconsistent groups')
        return game

    @classmethod
    def load(cls, faces, slot=1):
        return cls._restore(faces, slot, json.loads(slot_path(slot).read_text('utf8')))

    @classmethod
    def _restore(cls, faces, slot, data):
        # 修改名单顺序不会令玩家或 CPU 换成另一支队伍。
        version = data.get('version', 1) if isinstance(data, dict) else None
        if type(version) is not int or not 1 <= version <= CHAMPIONS_VERSION:
            raise ValueError('Unsupported tournament save')
        if (version == CHAMPIONS_VERSION) != ('champions' in data['options']):
            raise ValueError('Inconsistent tournament format')
        if version == CHAMPIONS_VERSION:
            _validate_text(data)
        if data['options']['seconds'] not in Config.MATCH_LENGTHS:
            raise ValueError("Match length")
        fk = {ch.characterlist[i].key: i for i in faces}
        if version == CHAMPIONS_VERSION:
            # 普通赛事按照片去重，欧冠按固定球星标识恢复，即使玩家另存了同一张照片。
            fk.update((p.key, i) for i, p in enumerate(ch.characterlist) if p.key.startswith('star-'))
        fk.update((p.key, i) for i, p in enumerate(ch.characterlist) if p.key.startswith('reserve-'))
        # 仅为带历史候补的旧赛事恢复缺失的头像。新赛事不会从这里抽人。
        needed = max((i for i in range(1, 37) if f'reserve-{i:02d}' in data['faces']), default=0)
        if needed and f'reserve-{needed:02d}' not in fk:
            originals = [p for p in ch.characterlist if not p.key.startswith('reserve-')]
            for player in reserves(originals, needed):
                if player.key not in fk:
                    fk[player.key] = len(ch.characterlist)
                    ch.characterlist.append(player)
        kk = {kit.key: i for i, kit in enumerate(ch.shirts)}
        saved_faces = [fk[k] if k else -i-1 for i, k in enumerate(data['faces'])]
        saved_kits = [kk[k] if k else -i-1 for i, k in enumerate(data['kits'])]
        humans = [(saved_faces[f], saved_kits[k]) for f, k in data['humans']]
        options = data['options'].copy()
        if version == CHAMPIONS_VERSION:
            # 旧存档沿用原始抽签算法，避免已记录的比分套到别队。
            options.setdefault('ucl_rules', 1)
            options.setdefault('avoid_country', False)
        options.setdefault('tour_rules', DRAW_RULES.get(version, 1))
        if version < 6:
            options['tour_rules'] = 1
        old = version == 1
        if version < 4:
            options['difficulty'] = None
        if old:
            options['legacy'] = True
        game = cls(options, humans, saved_faces, saved_kits, data['seed'], slot=slot)
        for result in data['events']:
            game.update(result)
        if old:
            # 先按旧顺序还原每场原始比分，再采用新站位。下次正常保存时才写盘。
            game.update({'upgrade_sides': True})
        if not game.season.ordered:
            game.update({'order_bracket': True})
        # 升级点必须排在旧赛果之后。此后每次读取都在同一轮启用新倍率和淘汰赛签位。
        s = game.season
        if s.replay_levels is not None:
            game.update({'standard_difficulty': True})
        if (not s.modern_play and not s.champion
                and (s.difficulty in (0, 6) or (s.mode == 'groups' and not s.bracket))):
            game.update({'modern_play': True})
        return game


def _validate_text(data):
    """限制外部数据的类型和重放次数，游戏规则仍交给 Season 校验。"""
    if not isinstance(data, dict) or not isinstance(data.get('options'), dict):
        raise ValueError('No tournament information')
    options = data['options']
    version = data.get('version', 1)
    if (type(version) is not int or not 1 <= version <= CHAMPIONS_VERSION or type(data.get('seed')) is not int
            or data['seed'].bit_length() > 64 or type(options.get('seconds')) is not int):
        raise ValueError('Invalid tournament settings')
    # 存档版本与抽签规则分开。升级过的存档仍按旧规则重演，不能靠改版本号重抽。
    # 从第 7 版起，导出的 TXT 必须带有规则编号，防止误读升级过的旧赛事。
    max_rule = DRAW_RULES.get(version, 1)
    rules = options.get('tour_rules', max_rule if version < 7 else None)
    if (type(rules) is not int or not 1 <= rules <= max_rule
            or options.get('legacy') and rules != 1):
        raise ValueError('Invalid tournament rules')
    champions = version == CHAMPIONS_VERSION
    if champions:
        from Functions.ChampionsEngine import FORMAT, MODES
        from Functions.ChampionsRoster import ROWS
        if (options.get('champions') not in MODES
                or type(options.get('ucl_rules', 1)) is not int or options.get('ucl_rules', 1) not in (1, 2, 3)
                or any(options.get(k) != v for k, v in FORMAT.items())):
            raise ValueError('Invalid Champions League rules')
    for key in ('legacy', 'seeded', 'player_seeded', 'head_to_head', 'home_away', 'home_left', 'third_place',
                'final_two', 'ko_home_away', 'random_neutral', 'custom_fields', 'home_advantage',
                'away_goals', 'away_goals_extra', 'avoid_country'):
        if key in options and type(options[key]) is not bool:
            raise ValueError('Invalid tournament option')
    for key in ('faces', 'kits'):
        ids = data.get(key)
        if (not isinstance(ids, list) or not 1 <= len(ids) <= 4096
                or any(item is not None and (not isinstance(item, str) or not item) for item in ids)):
            raise ValueError('Invalid resource list')
        if rules >= 3:
            used = [item for item in ids if item is not None]
            if (len(used) != len(set(used)) or len(used) != (40 if champions else options.get('size'))
                    or champions and len(ids) != len(ROWS)):
                raise ValueError('Invalid number of tournament resources')
            if key == 'faces' and any(item.startswith(('reserve-', 'club-')) for item in used):
                raise ValueError('Unknown player')
    humans = data.get('humans')
    if not isinstance(humans, list) or not 1 <= len(humans) <= 2:
        raise ValueError('Invalid roster')
    for pair in humans:
        if (not isinstance(pair, list) or len(pair) != 2 or
                any(type(i) is not int or not 0 <= i < len(data[key]) or not data[key][i]
                    for i, key in zip(pair, ('faces', 'kits')))):
            raise ValueError('Invalid player')
    events = data.get('events')
    if not isinstance(events, list) or len(events) > 4096:
        raise ValueError('Invalid event log')
    for result in events:
        if result is None:
            continue
        if isinstance(result, dict):
            if len(result) != 1:
                raise ValueError('Invalid event')
        elif not isinstance(result, list) or not 1 <= len(result) <= (4 if version >= 9 else 3):
            raise ValueError('Invalid score')
