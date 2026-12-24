"""赛事抽签、赛程、积分与电脑场次。所有比分均按 a、b 的顺序，不随主客场交换。"""
from dataclasses import dataclass, field
from itertools import permutations, zip_longest
from math import exp
from random import Random, getrandbits
from typing import Optional

from Functions import TournamentSeeds, TournamentFormat as Rules

STAGED = ('league_ko', 'swiss')
TABLE_MODES = ('league', *STAGED)


@dataclass(frozen=True)
class Team:
    face: int
    kit: int
    human: int = 0
    style: int = 1
    level: int = 1


@dataclass
class Match:
    a: Team
    b: Optional[Team]          # 杯赛首轮轮空时不生成对手或虚拟比分。
    host: int = 0              # 0 中立，1 为 a 主场，2 为 b 主场。两回合记录首回合。
    knockout: bool = False
    two_legs: bool = False
    level: int = 0             # 0 使用球队本届固定的强度。旧存档的淘汰赛沿用按轮次指定的强度。
    scores: list = field(default_factory=list)
    penalties: tuple = None
    extra_time: bool = False
    forfeited_by: int = 0     # 退出者的选人编号，不随站位改变。
    neutral_layout: Optional[int] = None
    qualifier: bool = False
    extra_score: tuple = None   # 加时单独进球。旧版玩家赛果只保留含加时的总数。
    backgrounds: tuple = ()     # 按双方顺序分配，换边时同步交换。
    away_goals: bool = False
    away_goals_extra: bool = False

    @staticmethod
    def away_result(legs, host):
        """首回合由 host 主场，次回合及其加时由对手主场。只在总比分相等时比较。"""
        if len(legs) != 2 or host not in (1, 2) or sum(x-y for x, y in legs):
            return 0
        a, b = (legs[1][0], legs[0][1]) if host == 1 else (legs[0][0], legs[1][1])
        return 1 if a > b else 2 if b > a else 0

    def away_decision(self, legs, extra_time):
        enabled = self.away_goals_extra if extra_time else self.away_goals
        return self.away_result(legs, self.host) if enabled and self.knockout and self.two_legs else 0

    @property
    def away_winner(self):
        return self.away_decision(self.scores, self.extra_time)

    @property
    def regulation_scores(self):
        legs = list(self.scores)
        if self.extra_score is not None:
            legs[-1] = tuple(x-y for x,y in zip(legs[-1], self.extra_score))
        return legs

    @property
    def bye(self):
        return self.b is None

    @property
    def aggregate(self):
        return sum(a for a, _ in self.scores), sum(b for _, b in self.scores)

    @property
    def winner(self):
        if self.bye:
            return self.a
        a, b = self.penalties or self.aggregate
        if a != b:
            return self.a if a > b else self.b
        side = self.away_winner
        return self.a if side == 1 else self.b if side == 2 else None

    def _swap(self):
        """换的是左右位置，主队和比分随队移动。"""
        if self.bye:
            return
        self.a, self.b = self.b, self.a
        self.host = 3 - self.host if self.host else 0
        self.scores = [(b, a) for a, b in self.scores]
        self.backgrounds = self.backgrounds[::-1]
        if self.extra_score is not None:
            self.extra_score = self.extra_score[::-1]
        if self.penalties:
            self.penalties = self.penalties[::-1]

    def finish(self, scores, penalties=None, extra_time=False, extra_score=None):
        """仅在整场（含全部回合及必要的点球）都有效后提交。"""
        def pair(score):
            if len(score) != 2 or any(type(g) is not int or g < 0 for g in score):
                raise ValueError("Invalid score")
            return tuple(score)

        legs = [pair(score) for score in scores]
        if self.bye or self.scores or len(legs) != (2 if self.two_legs else 1):
            raise ValueError("Unexpected leg count or match already finished")
        if type(extra_time) is not bool or (extra_time and not self.knockout):
            raise ValueError("Unexpected extra time")
        tied = sum(a - b for a, b in legs) == 0
        if extra_score is not None:
            extra_score = pair(extra_score)
            if (not extra_time or any(g > total for g,total in zip(extra_score, legs[-1]))
                    or sum(a-b for a,b in legs) != extra_score[0]-extra_score[1]):
                raise ValueError("Invalid extra-time breakdown")
        played_extra = extra_time or penalties is not None
        if played_extra and self.away_goals:
            regular = legs.copy()
            if extra_score is not None:
                regular[-1] = tuple(x-y for x, y in zip(regular[-1], extra_score))
            if self.away_decision(regular, False):
                raise ValueError("Away goals already decided the tie before extra time")
        away = self.away_decision(legs, played_extra)
        if penalties is not None:
            penalties = pair(penalties)
            if not self.knockout or not tied or away or penalties[0] == penalties[1]:
                raise ValueError("Invalid shoot-out")
        elif self.knockout and tied and not away:
            raise ValueError("Missing shoot-out")
        self.scores, self.penalties = legs, penalties
        self.extra_time = played_extra
        self.extra_score = extra_score


@dataclass
class Row:
    team: Team
    won: int = 0
    drawn: int = 0
    lost: int = 0
    gf: int = 0
    ga: int = 0

    @property
    def played(self):
        return self.won + self.drawn + self.lost

    @property
    def gd(self):
        return self.gf - self.ga

    @property
    def points(self):
        return 3 * self.won + self.drawn

    def add(self, gf, ga):
        self.gf += gf
        self.ga += ga
        self.won += gf > ga
        self.drawn += gf == ga
        self.lost += gf < ga


def _fixture(a, b, host=0, level=0, *, legacy=False, knockout=False):
    # 仅复原旧存档时沿用原来的左右顺序，避免将旧比分归给另一队。
    if legacy and (a.human == 2 or b.human == 1):
        a, b = b, a
        host = 3 - host if host else 0
    return Match(a, b, host, knockout=knockout, two_legs=bool(knockout and host), level=level)


def _schedule(group, home_away, rng, legacy):
    """圆圈法。单循环按随机签位均分左右，双循环还要独立抽取主队所在侧。"""
    wheel = list(group)
    if home_away and not legacy:
        # 每对球队回访时交换左右，既能主客各踢一次，也能左右各踢一次。
        pairs = len(group) * (len(group)-1) // 2
        sides = [1, 2] * (pairs // 2)
        if pairs % 2:
            sides.append(rng.choice((1, 2)))
        rng.shuffle(sides)
    if len(wheel) % 2:
        wheel.insert(0, None)
    rounds = []
    for turn in range(len(wheel) - 1):
        games = []
        for i in range(len(wheel) // 2):
            a, b = wheel[i], wheel[-i - 1]
            if a is None:
                continue
            if (i or turn) % 2:
                a, b = b, a
            if home_away and not legacy and sides.pop() == 2:
                games.append(Match(b, a, 2))
            else:
                games.append(_fixture(a, b, 1 if home_away else 0, legacy=legacy))
        rounds.append(games)
        wheel.insert(1, wheel.pop())
    if home_away and legacy:
        rounds += [[_fixture(m.a, m.b, 3 - m.host, legacy=True) for m in games] for games in rounds]
    elif home_away:
        rounds += [[Match(m.b, m.a, m.host) for m in games] for games in rounds]
    return rounds


def _cup_level(team_count):
    return 3 if team_count == 2 else 2 if team_count == 4 else 1


# 列为非常弱、弱、中等、强、非常强。按十分之一为单位计算，舍入不受浮点误差影响。
DIFFICULTY_WEIGHTS = (
    (10, 0, 0, 0, 0),
    (7, 3, 0, 0, 0),
    (2, 6, 2, 0, 0),
    (0, 2, 6, 2, 0),
    (0, 0, 2, 6, 2),
    (0, 0, 0, 3, 7),
    (0, 0, 0, 0, 10),
)


def cpu_factor(difficulty, fixed_replay=False):
    """只有重放旧版欧冠已赛场次时才使用旧的属性倍率。"""
    if fixed_replay:
        return (.90, .93, .97, 1., 1.03, 1.07, 1.10)[difficulty]
    return .9 if difficulty == 0 else 1.1 if difficulty == 6 else 1.


def cpu_levels(count, difficulty, rng):
    """先取各档整数部分，再按余数从大到小分配剩余席位，同余数随机抽签。"""
    if type(difficulty) is not int or not 0 <= difficulty < len(DIFFICULTY_WEIGHTS):
        raise ValueError("Invalid difficulty")
    parts = [divmod(count*w, 10) for w in DIFFICULTY_WEIGHTS[difficulty]]
    levels = [i+1 for i, (whole, _) in enumerate(parts) for _ in range(whole)]
    order = list(range(len(parts)))
    rng.shuffle(order)
    order.sort(key=lambda i: parts[i][1], reverse=True)
    levels.extend(i+1 for i in order[:count-len(levels)])
    rng.shuffle(levels)
    return levels


class Season:
    """抽签后只通过 record 提交玩家比分；无玩家的轮次由 advance 推进。"""

    def __init__(self, mode, size, humans, faces, kits, home_away=None, final_two=False,
                 head_to_head=False, seconds=60, seed=None, home_left=True, legacy=False,
                 third_place=False, difficulty=3, home_advantage=True,
                 custom_fields=False, venues=None, seeded=False, field_counts=(8, 16),
                 neutral_layout=None, random_neutral=False, trophy=0,
                 group_count=None, qualified_count=None, tour_rules=5, player_seeded=True,
                 ko_home_away=True, champions=None, avoid_country=True, ucl_rules=3,
                 away_goals=False, away_goals_extra=False):
        self.champions = champions
        self.ucl_rules = ucl_rules if champions else 0
        self.fixed_replay_levels = None
        self.replay_levels = None
        self.avoid_country = bool(self.ucl_rules >= 2 and avoid_country)
        self.away_goals = bool(away_goals)
        self.away_goals_extra = bool(away_goals_extra)
        self.in_prelim = False
        self.prelim = []
        if champions is not None:
            if (mode != 'swiss' or size != 36 or legacy or tour_rules != 5
                    or ucl_rules not in (1, 2, 3) or type(difficulty) is not int or not 0 <= difficulty <= 6):
                raise ValueError('Invalid Champions League format')
            home_away = ko_home_away = True
            player_seeded = third_place = final_two = False
            qualified_count, trophy = 24, 1
        if mode not in ("cup", "groups", *TABLE_MODES):
            raise ValueError("Unknown tournament format")
        if type(size) is not int or not (3 if mode in TABLE_MODES else 2) <= size <= 36:
            raise ValueError("Invalid team count")
        if not 1 <= len(humans) <= 2 or seconds <= 0:
            raise ValueError("Invalid player count or match length")
        self.mode, self.size, self.seconds = mode, size, seconds
        if home_away is None:
            home_away = mode == 'swiss'
        if mode == 'swiss' and tour_rules == 4:
            home_away = ko_home_away = True  # 复原旧档固定的两个阶段。
        self.ko_home_away = ko_home_away if mode == 'swiss' else home_away
        self.home_away, self.final_two, self.head_to_head = home_away, final_two, head_to_head
        self.third_place = mode != 'league' and size >= 4 and third_place
        self.seeded = mode in ('cup', 'groups') and seeded
        self.player_seeded = player_seeded
        self.pots = []
        self.tour_rules = 1 if legacy else tour_rules
        if (type(self.tour_rules) is not int or self.tour_rules not in (1, 2, 3, 4, 5)
                or (self.tour_rules == 1 and mode != 'league' and size not in (4, 6, 8, 12, 16))):
            raise ValueError('Invalid tournament rules')
        # 旧赛事先还原既有签位和比分，继续比赛时才切换到新版。
        self.modern_play = self.tour_rules >= 4
        self.group_count = self.direct = self.wildcards = 0
        self.qualified_count = size
        self.playoff_seeds = frozenset()
        if mode in STAGED:
            if self.tour_rules < 4:
                raise ValueError("Unsupported tournament format")
            if qualified_count is None:
                qualified_count = Rules.stage_default(size, mode == 'swiss')
            if type(qualified_count) is not int or qualified_count not in Rules.stage_counts(size):
                raise ValueError('Invalid number of qualifiers')
            self.qualified_count = self.direct = qualified_count
        elif mode == 'groups' and size > 2:
            default_groups, _ = Rules.defaults(size)
            self.group_count = default_groups if group_count is None else group_count
            if type(self.group_count) is not int or self.group_count not in Rules.group_counts(size):
                raise ValueError('Invalid group count')
            if qualified_count is None:
                qualified_count = Rules.default_qualified(size, self.group_count)
            if type(qualified_count) is not int or qualified_count not in Rules.qualified_counts(size):
                raise ValueError('Invalid number of qualifiers')
            self.qualified_count = qualified_count
            self.direct, self.wildcards = divmod(qualified_count, self.group_count)
        self.qualifying = bool(mode != 'league' and self.tour_rules >= 2 and Rules.cup_prelim(self.qualified_count))
        self.group_seeds = self.knockout_seeds = frozenset()
        if type(trophy) is not int or trophy not in (0, 1, 2):
            raise ValueError('Unknown trophy')
        self.trophy = trophy
        self.layout_count = field_counts[1]
        if neutral_layout is not None and (type(neutral_layout) is not int
                                           or not 0 <= neutral_layout < self.layout_count):
            raise ValueError('Invalid neutral layout')
        self.neutral_layout = neutral_layout
        self.random_neutral = bool(random_neutral)
        self.bronze = None
        self.in_bronze = False
        self.legacy = legacy
        self.difficulty = None if legacy else difficulty
        self.ordered = self.difficulty is not None
        self.home_advantage = bool(home_advantage)
        self.custom_fields = bool(custom_fields)
        self.venues = [tuple(v) for v in (venues or ())]
        if self.custom_fields and (len(self.venues) != len(humans) or any(
                len(v) != 2 or any(type(x) is not int for x in v) or v[0] < 1 or v[1] < 0
                for v in self.venues)):
            raise ValueError("Invalid home venue")
        self.home_left = False
        self.seed = getrandbits(63) if seed is None else seed
        self._rng = Random(self.seed)
        # 场地和同档种子的抽签不消耗比赛随机序列，读旧档时仍复原原有对阵。
        self._neutral_rng = Random(f'neutral/{self.seed}')
        self._background_rng = Random(f'backgrounds/{self.seed}')
        self._backgrounds = field_counts[0]
        self._marker_rng = Random(f'seed-marks/{self.seed}')
        self.humans = [tuple(p) for p in humans]
        self.faces = list(dict.fromkeys(faces))
        self.kits = list(dict.fromkeys(kits))
        used = {face for face, kit in self.humans}
        if len(used) != len(self.humans) or len(self.faces) < size:
            raise ValueError("Each team requires a different face")
        if any(face not in self.faces or kit not in self.kits for face, kit in self.humans):
            raise ValueError("Unknown face or kit")

        if champions is not None:
            from Functions import ChampionsEngine
            ChampionsEngine.draw(self)
        else:
            self._custom_teams(used)
        # 独立抽取主场，不改变旧存档的签位、比赛模拟和晋级结果。
        self.cpu_venues = {}
        if self.custom_fields:
            backgrounds, layouts = field_counts
            fields = [(bg, layout) for bg in range(1, backgrounds+1) for layout in range(layouts)
                      if (bg, layout) not in self.venues]
            bots = [team for team in self.teams if not team.human]
            self.cpu_venues = dict(zip(bots, Random(f'venues/{self.seed}').sample(fields, len(bots))))
        self.champion = None
        self.clinched = None
        self.groups, self.rounds, self.bracket = [], [], []
        self.round_index = 0
        if self.in_prelim:
            self.rounds = [self.prelim]
            self._neutral_fields(self.prelim)
            self.home_left = home_left
            self._right_hosts = []  # 主队固定在左侧只影响后续的瑞士轮。
        elif mode == "cup" or size == 2:
            if self.qualifying:
                count = Rules.cup_prelim(size)
                ties = TournamentSeeds.cup_playoffs(self.teams, count, self.seeded, self._rng, self.player_seeded)
                self._draw_round(self.teams, ties)
            else:
                self._draw_round(self.teams)
        else:
            if mode in TABLE_MODES:
                self.groups = [self.teams[:]]
            elif self.tour_rules < 2:
                width = 3 if size in (6, 12) else 4
                if self.seeded:
                    self.teams = TournamentSeeds.group_pool(self.teams, width, self._rng)
                self.groups = [self.teams[i:i + width] for i in range(0, size, width)]
            else:
                sizes = Rules.group_sizes(size, self.group_count)
                self.groups = TournamentSeeds.split_groups(self.teams, sizes, self.seeded, self._rng, self.player_seeded)
                self.teams = [t for group in self.groups for t in group]
            if self.seeded:
                self.group_seeds = TournamentSeeds.representatives(self.groups, self._marker_rng, self.player_seeded)
            if mode == 'swiss':
                from Functions import TournamentSwiss
                self.pots, days = TournamentSwiss.draw(self.teams, self._rng, balanced=self.tour_rules >= 5)
                self._swiss_rounds(days, home_left and not legacy)
            else:
                self.rounds = self._group_days()
                for day in self.rounds:
                    self._neutral_fields(day)
                self._init_home_left(home_left and not legacy)
        self.entrants = self.teams[:]  # 附加赛出局后仍保留参赛队和人类玩家。

    def _custom_teams(self, used):
        size = self.size
        self.teams = [Team(face, kit, number) for number, (face, kit) in enumerate(self.humans, 1)]
        available = [face for face in self.faces if face not in used]
        count = size - len(self.humans)
        if self.tour_rules >= 3:
            taken = {kit for _, kit in self.humans}
            if len(taken) != len(self.humans) or len(self.kits) < size:
                raise ValueError('Each team requires a different kit')
            outfits = self._rng.sample([kit for kit in self.kits if kit not in taken], count)
            # 每五台电脑打乱一次打法。读档时按原赛事种子重建相同阵容。
            model_rng = Random(f'styles/{self.seed}')
            styles = [style for _ in range(0, count, 5) for style in model_rng.sample(range(1, 6), 5)]
        # 强度另用一个由赛事种子确定的随机序列，不影响签位、头像、球衣或打法的抽签。
        levels = (cpu_levels(count, self.difficulty, Random(f'levels/{self.seed}'))
                  if self.difficulty is not None else None)
        for face in self._rng.sample(available, count):
            if levels is not None:
                level = levels.pop()
            else:
                level = _cup_level(size) if self.mode == "cup" else self._rng.randint(1, 3)
            if self.tour_rules >= 3:
                kit, style = outfits.pop(), styles.pop()
            else:
                # 老存档按原顺序消耗随机数，保证历史比赛和签位不变。
                kit, style = self._rng.choice(self.kits), self._rng.randint(1, 3)
            self.teams.append(Team(face, kit, 0, style, level))
        self._rng.shuffle(self.teams)

    def _swiss_rounds(self, days, home_left):
        self.swiss_games = 2 * sum(map(len, days)) // self.size
        self.rounds = [[Match(a,b,1 if self.home_away else 0) if self._rng.randrange(2)
                        else Match(b,a,2 if self.home_away else 0)
                        for a,b in day] for day in days]
        for day in self.rounds:
            self._neutral_fields(day)
        self._init_home_left(home_left)

    def _neutral_fields(self, games):
        # 按赛程固定每一场，读档、换边、进入加时或点球都不会重新抽取。
        for m in games:
            if m.bye:
                continue
            if m.knockout and m.two_legs:
                m.away_goals = self.away_goals
                m.away_goals_extra = self.away_goals_extra
            if not m.host:
                m.neutral_layout = (self._neutral_rng.randrange(1, self.layout_count)
                                    if self.random_neutral else self.neutral_layout)
            # 专用球场优先于定制主场，只替换背景，不覆盖障碍或主客属性。
            special = m.knockout and len(games) <= 2 and not m.qualifier
            if self.custom_fields and m.host and not special:
                m.backgrounds = self.venue(m.a)[0], self.venue(m.b)[0]
            else:
                choices = (range(self._backgrounds+1, self._backgrounds+3) if special
                           else range(1, self._backgrounds+1))
                bg = self._background_rng.choice(choices)
                m.backgrounds = bg, self._background_rng.choice(choices) if m.two_legs else bg

    def match_venues(self, match):
        """返回场上双方的背景和障碍。中立场沿用赛前抽定的同一布局。"""
        return tuple((bg, self.venue(team)[1] if match.host else match.neutral_layout)
                     for bg,team in zip(match.backgrounds, (match.a,match.b)))

    def _group_days(self):
        # 同一个比赛日内包含所有小组的场次。
        schedules = [_schedule(g, self.home_away, self._rng, self.legacy) for g in self.groups]
        return [[game for games in day for game in games]
                for day in zip_longest(*schedules, fillvalue=())]

    def venue(self, team):
        if self.custom_fields and team.human:
            return self.venues[team.human-1]
        return self.cpu_venues.get(team, (None, None))

    def order_bracket(self):
        """先照旧格式重放存档，再将每组上方晋级者连同主场和赛果一起移至上方。"""
        for prev, day in zip(self.bracket, self.bracket[1:]):
            for i, m in enumerate(day):
                if m.a != prev[2*i].winner:
                    m._swap()
        if self.bronze and len(self.bracket) > 1:
            top = self.bracket[-2][0]
            if self.bronze.a not in (top.a, top.b):
                self.bronze._swap()
        self.ordered = True

    def _init_home_left(self, flag):
        if self.mode in TABLE_MODES and self.home_away:
            self._right_hosts = [m for day in self.rounds for m in day if m.host == 2]
            self.home_left = False
            self.set_home_left(flag)

    def upgrade_sides(self):
        """旧档先照原签表重放，再按新版规则排左右。保留对手、主队和所有已赛事果。"""
        if not self.legacy:
            return
        self.legacy = False
        if self.rounds:
            # 圆圈法的日期、对手和主客次序不变，可按签位逐一对齐。
            for day, updated in zip(self.rounds, self._group_days()):
                for m, new in zip(day, updated):
                    if m.a != new.a:
                        m._swap()
            self._init_home_left(True)
        if self.bracket:
            for m in self.bracket[-1]:
                if not m.bye and not m.scores and self._rng.randrange(2):
                    m._swap()

    def set_home_left(self, flag):
        """只翻转抽签时右侧主场的联赛对阵，保留每队的赛果及主客身份。"""
        if self.mode not in TABLE_MODES or not self.home_away or self.home_left == bool(flag):
            return
        for m in self._right_hosts:
            m._swap()
        self.home_left = bool(flag)

    def _draw_round(self, teams, ties=None):
        level = _cup_level(len(teams)) if self.difficulty is None else 0
        two = self.final_two if len(teams) == 2 else self.ko_home_away
        fixed_seeds = self.mode == 'swiss' and self.tour_rules >= 5
        # 新版的资格赛和跨组对阵已按排位生成。旧档仍按原顺序抽 6 / 12 队轮空签。
        capacity = 1 << (len(teams)-1).bit_length()
        if ties is not None:
            byes = {i for i, (_, b) in enumerate(ties) if b is None}
            teams = [t for pair in ties for t in pair if t is not None]
        else:
            byes = {2*i+self._rng.randrange(2) for i in range(capacity-len(teams))}
        if ties is None and self.seeded and self.mode == 'cup' and not self.bracket:
            teams = TournamentSeeds.cup_pool(teams, byes, self._rng, self.player_seeded)
        pool = iter(teams)
        games = []
        for slot in range(capacity//2):
            a = next(pool)
            if slot in byes:
                games.append(Match(a, None, knockout=True, level=level))
                continue
            b = next(pool)
            if not fixed_seeds and not self.legacy and (not self.ordered or not self.bracket) and self._rng.randrange(2):
                a, b = b, a
            host = self._rng.choice((1, 2)) if two else 0
            if two and self.ucl_rules >= 2:
                # 每场下签位次回合主场。淘汰该队的胜者继承签位及往后各轮的主场顺序。
                host = 1
            elif two and self.mode in STAGED:
                # 高排位队次回合在主场。左右位置仍与签表上、下半区对应。
                host = 2 if self._stage_rank[a] < self._stage_rank[b] else 1
            games.append(_fixture(a, b, host, level, legacy=self.legacy, knockout=True))
        if self.modern_play and not fixed_seeds and not self.bracket and len(games) > 1:
            TournamentSeeds.shuffle_regions(games, self._rng)
        if not self.bracket and self.qualifying:
            for match in games:
                match.qualifier = True
        if self.seeded and (self.mode == 'cup' or not self.groups) and not self.bracket:
            self.knockout_seeds = TournamentSeeds.bracket_seeds(games, self._marker_rng, self.player_seeded)
        self._neutral_fields(games)
        self.bracket.append(games)

    def _draw_qualifiers(self):
        if self.tour_rules >= 2:
            self._group_knockout()
            return
        # 最多四组，穷举合法配对后等概率抽签。仅一个小组时，前两名直接进决赛。
        qualifiers = [self.table(i)[:2] for i in range(len(self.groups))]
        if len(qualifiers) == 1 and self.third_place:
            third, fourth = self.table(0)[2:]
            self.bronze = _fixture(third.team, fourth.team, knockout=True)
            self._neutral_fields([self.bronze])
            self.in_bronze = True
        if self.seeded:
            pairs = [[r.team for r in pair] for pair in qualifiers]
            self.knockout_seeds = self.group_seeds.intersection(t for pair in pairs for t in pair)
            if self.bronze:
                self.knockout_seeds |= self.group_seeds
            self._draw_round(TournamentSeeds.qualifier_pool(pairs, self._rng))
            return
        self._rng.shuffle(qualifiers)
        count = len(qualifiers)
        draws = [p for p in permutations(range(count))
                 if count == 1 or all(i != j for i, j in enumerate(p))]
        teams = []
        for i, j in enumerate(self._rng.choice(draws)):
            teams.extend((qualifiers[i][0].team, qualifiers[j][1].team))
        self._draw_round(teams)

    @staticmethod
    def _performance(row):
        return row.points, row.gd, row.gf

    def wildcard_table(self):
        """比较各组紧接直通区的球队，哪怕组大小不一，也按总积分而非场均积分。"""
        if not self.wildcards:
            return []
        rows = [self.table(i)[self.direct] for i, group in enumerate(self.groups) if len(group) > self.direct]
        return sorted(rows, key=self._performance, reverse=True)

    def group_order(self):
        if self.mode in TABLE_MODES:
            return [row.team for row in self.table()]
        tables = [self.table(i) for i in range(self.group_count)]
        return [r.team for band in zip_longest(*tables)
                for r in sorted((x for x in band if x is not None), key=self._performance, reverse=True)]

    def qualifiers(self):
        return self.group_order()[:self.qualified_count]

    def _group_knockout(self):
        ranked = self.group_order()
        qualified = ranked[:self.qualified_count]
        if self.qualifying:
            n = len(qualified)//3
            self.playoff_seeds = frozenset(qualified[n:2*n])
        # 资格赛排位仅用于配对，未出线的原种子不再由其他球队补位。
        self.knockout_seeds = self.group_seeds.intersection(qualified)
        if self.mode in STAGED:
            self._stage_rank = {t:i for i,t in enumerate(ranked)}
            if self.ucl_rules >= 2:
                from Functions import ChampionsDraw
                ties = ChampionsDraw.playoff(qualified, self.seed)
                self.knockout_seeds = frozenset(qualified[:16])
            elif self.mode == 'swiss' and self.tour_rules >= 5:
                ties = TournamentSeeds.from_swiss(qualified, self.qualifying, self._rng)
            else:
                ties = TournamentSeeds.from_table(qualified, self.qualifying, self._rng)
        else:
            ties = TournamentSeeds.from_groups(qualified, self.groups, self.qualifying, self.seeded, self._rng,
                                               self.player_seeded)
        self._draw_round(qualified, ties)
        if len(qualified) == 2 and self.third_place:
            self._schedule_bronze(ranked[2:4])

    def _schedule_bronze(self, losers):
        if self.seeded and self.groups:
            self.knockout_seeds |= self.group_seeds.intersection(losers)
        self.bronze = _fixture(*losers, level=2 if self.difficulty is None else 0, knockout=True)
        self._neutral_fields([self.bronze])
        self.in_bronze = True

    def table(self, group_index=0):
        """同分时可选小积分榜；各项均相同则保留初始抽签顺序。"""
        group = self.groups[group_index]
        rows = {t: Row(t) for t in group}
        results = [m for day in self.rounds for m in day if m.scores and m.a in rows]
        for m in results:
            a, b = m.scores[0]
            rows[m.a].add(a, b)
            rows[m.b].add(b, a)

        # 两队和多队同分均只统计同分队之间的比赛，不影响总积分、总进失球。
        direct = {t: Row(t) for t in group}
        if self.head_to_head:
            for m in results:
                if rows[m.a].points == rows[m.b].points:
                    a, b = m.scores[0]
                    direct[m.a].add(a, b)
                    direct[m.b].add(b, a)

        def rank(row):
            mini = direct[row.team]
            return row.points, mini.points, mini.gd, mini.gf, row.gd, row.gf

        return sorted(rows.values(), key=rank, reverse=True)

    @property
    def days(self):
        days = self.rounds + self.bracket
        if self.prelim and not self.in_prelim:
            days.insert(0, self.prelim)
        if self.bronze:
            days.insert(-1, [self.bronze])
        return days

    @property
    def in_final(self):
        return bool(self.bracket and len(self.bracket[-1]) == 1
                    and not self.in_bronze and not self.champion)

    @property
    def current(self):
        if self.champion:
            return []
        if self.in_bronze:
            return [self.bronze]
        return self.bracket[-1] if self.bracket else self.rounds[self.round_index]

    @property
    def next_match(self):
        return next((m for m in self.current if not m.bye and not m.scores
                     and (m.a.human or m.b.human)), None)

    def record(self, scores, penalties=None, extra_time=False, extra_score=None):
        match = self.next_match
        if match is None:
            raise ValueError("No player fixture pending")
        match.finish(scores, penalties, extra_time, extra_score)
        self._after_match()

    def forfeit(self, player):
        """弃赛判整组对阵 0 比 3 负，两回合也只记一个判罚比分。"""
        match = self.next_match
        if (not match or type(player) is not int or player not in (1, 2)
                or player not in (match.a.human, match.b.human)):
            raise ValueError("Invalid forfeiting player")
        match.forfeited_by = player
        match.scores = [(0, 3) if match.a.human == player else (3, 0)]
        self._after_match()

    def _after_match(self):
        if self.next_match is None:
            self.advance()
        else:
            self._check_title()

    def _check_title(self):
        """按每队实际剩余场数计算追分上限。锁定冠军后仍保留全部赛程。"""
        if self.mode != 'league' or self.clinched:
            return
        total = (self.size-1) * (2 if self.home_away else 1)
        if (self.round_index+1) * 2 < total:
            return
        leader, *others = self.table()
        possible = []
        for row in others:
            ceiling = row.points + 3*(total-row.played)
            if ceiling > leader.points:
                return
            if ceiling == leader.points:
                possible.append(row)
        if not possible or all(r.played == total for r in [leader, *possible]):
            self.clinched = leader.team
        elif self.head_to_head and self._wins_ties(leader.team, possible, total):
            self.clinched = leader.team

    def _wins_ties(self, first, possible, total):
        """追平者必须余下全胜，所以尚未交手的两个追赶者不能同时进入同分小积分榜。"""
        teams = {first, *(r.team for r in possible)}
        pairs = {(a, b): Row(a) for a in teams for b in teams if a != b}
        pending = set()
        for day in self.rounds:
            for m in day:
                if m.a not in teams or m.b not in teams:
                    continue
                if not m.scores:
                    if first in (m.a, m.b):
                        return False
                    pending.update(((m.a, m.b), (m.b, m.a)))
                else:
                    a, b = m.scores[0]
                    pairs[m.a, m.b].add(a, b)
                    pairs[m.b, m.a].add(b, a)

        def margin(a, b):
            return a.points-b.points, a.gd-b.gd, a.gf-b.gf

        def guaranteed(lead, risks):
            # 只考虑会缩小优势的同分队。最坏情况仍领先时，无需枚举其余组合。
            if lead <= (0, 0, 0):
                return False
            if tuple(map(sum, zip(lead, *risks.values()))) > (0, 0, 0):
                return True
            while risks:
                team, diff = risks.popitem()
                others = {t: d for t, d in risks.items() if (team, t) not in pending}
                if not guaranteed(tuple(a+b for a,b in zip(lead, diff)), others):
                    return False
            return True

        for row in possible:
            rival = row.team
            lead = margin(pairs[first, rival], pairs[rival, first])
            risks = {}
            for other in possible:
                team = other.team
                if team == rival or (rival, team) in pending:
                    continue
                diff = margin(pairs[first, team], pairs[rival, team])
                if other.played == total:
                    lead = tuple(a+b for a,b in zip(lead, diff))
                elif diff < (0, 0, 0):
                    risks[team] = diff
            if not guaranteed(lead, risks):
                return False
        return True

    def advance(self):
        """模拟本轮其余电脑对战，不跳过任何待打的玩家比赛。"""
        if self.champion:
            return
        if self.next_match:
            raise ValueError("Player fixture still pending")
        for match in self.current:
            if not match.bye and not match.scores:
                _simulate(match, self.seconds, self._rng, self.home_advantage,
                          self.difficulty if self.modern_play else None,
                          self.replay_levels is not None and self.replay_levels is self.fixed_replay_levels,
                          self.replay_levels)
        if self.in_prelim:
            from Functions import ChampionsEngine
            ChampionsEngine.qualify(self)
        elif self.in_bronze:
            # 季军赛单独占一个比赛日，不能将其胜者送入决赛或记为冠军。
            self.in_bronze = False
        elif self.bracket:
            if self.ucl_rules >= 2 and len(self.bracket) == 1:
                from Functions import ChampionsDraw
                ChampionsDraw.round_of_16(self.current, self.seed)
            winners = [m.winner for m in self.current]
            if len(winners) == 1:
                self.champion = winners[0]
            else:
                semis = self.current
                self._draw_round(winners)
                if len(winners) == 2 and self.third_place:
                    losers = [m.b if m.winner == m.a else m.a for m in semis if not m.bye]
                    if len(losers) == 1:
                        # 仅三支出线队时，一队直进决赛。资格赛负方与小组总排名第四争季军。
                        losers.append(self.group_order()[3])
                    if not self.ordered:
                        self._rng.shuffle(losers)
                    self._schedule_bronze(losers)
        else:
            self.round_index += 1
            if self.round_index == len(self.rounds):
                if self.mode == "league":
                    self.champion = self.table()[0].team
                else:
                    self._draw_qualifiers()
            else:
                self._check_title()


# 每队每 60 秒进球率。拦截、争顶、反击保留 V7.0 数据以重放原有赛事，
# 强压、劲射对阵取自 V7.1 Benchmark/Results/test.csv，同打法取行均值。
_RATES = (
    (3.096, 2.944, 3.248, 3.733, 2.833),
    (3.568, 3.272, 2.976, 3.800, 3.800),
    (2.224, 2.736, 2.480, 3.300, 2.767),
    (2.300, 2.967, 3.967, 3.083, 3.100),
    (3.067, 4.300, 3.600, 5.033, 4.000),
)


def _goals(mean, rng):
    """泊松抽样，模拟固定时长内的进球数。"""
    limit = exp(-mean)
    product = rng.random()
    goals = 0
    while product > limit:
        product *= rng.random()
        goals += 1
    return goals


def _shootout(rng):
    # 常规五轮，可提前结束。此后每一对罚球决出胜负。
    scores, left = [0, 0], [5, 5]
    while True:
        for side in (0, 1):
            left[side] -= 1
            scores[side] += rng.random() < .70
            if scores[0] > scores[1] + left[1] or scores[1] > scores[0] + left[0]:
                return tuple(scores)
        if not left[0]:
            left = [1, 1]


def _simulate(match, seconds, rng, home_advantage=True, difficulty=None, fixed_replay=False,
              replay_levels=None):
    a, b = match.a, match.b
    delta = (match.level or a.level) - (match.level or b.level)
    if replay_levels is not None:
        delta = replay_levels.get(a.kit, 3) - replay_levels.get(b.kit, 3)
    rate_a = _RATES[a.style - 1][b.style - 1] * 1.22 ** delta
    rate_b = _RATES[b.style - 1][a.style - 1] * 1.22 ** -delta
    # 与实际比赛使用同一倍率。模拟没有物理引擎，以每队的进球率体现属性变化。
    if not a.human:
        rate_a *= cpu_factor(difficulty, fixed_replay)
    if not b.human:
        rate_b *= cpu_factor(difficulty, fixed_replay)

    def play(host, length):
        boost = (0, .10, -.10)[host] if home_advantage else 0
        return (_goals(rate_a * (1 + boost) * length / 60, rng),
                _goals(rate_b * (1 - boost) * length / 60, rng))

    host = match.host
    scores = [play(host, seconds)]
    if match.two_legs:
        host = 3 - host
        scores.append(play(host, seconds))
    penalties = None
    extra_time = (match.knockout and not sum(x - y for x, y in scores)
                  and not match.away_decision(scores, False))
    if extra_time:
        # 加时计入最后一回合。总比分及启用的客场进球规则均未决胜才进行点球大战。
        u, v = play(host, max(1, seconds // 3))
        x, y = scores[-1]
        scores[-1] = x + u, y + v
        if u == v and not match.away_decision(scores, True):
            penalties = _shootout(rng)
    match.finish(scores, penalties, extra_time, (u,v) if extra_time else None)
