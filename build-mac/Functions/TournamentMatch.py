"""把一场赛事对阵交给原版计时赛或主客场引擎，结果按开赛前的玩家顺序返回。"""
from dataclasses import dataclass

from Functions import Character, Config as f, Environment, Game, MenuAudio, Statistics
from Functions.TournamentEngine import Match, cpu_factor


@dataclass(frozen=True)
class Fixture:
    knockout: bool
    levels: tuple
    humans: tuple  # 首回合左、右两队对应的玩家编号，0 为电脑。
    hide_home: bool
    stage: str = ''
    is_final: bool = False
    difficulty: int | None = None
    champions: bool = False

    def factors(self, venue, swapped):
        """场地加成跟随主场，电脑难度跟随参赛队。"""
        players = self.humans[::-1] if swapped else self.humans
        multiplier = cpu_factor(self.difficulty)
        return tuple(value if player else value * multiplier for value, player in zip(venue, players))

    def inputs(self, swapped):
        """按本场上阵人数选键位；换边只交换屏幕位置，选人时的编号保持不变。"""
        left, right = self.humans[::-1] if swapped else self.humans
        if (left and right) or not f.single_player_keys:
            return left == 2 or right == 1, 0
        solo_side = 1 if left else 2 if right else 0
        return swapped, solo_side

    def action(self, draw):
        if self.knockout and draw:
            return "Penalty" if f.et else "Extra Time"
        return "Continue"


def _rounds():
    extra_score = None
    while True:
        action = Game.Game()
        if action == "Menu":
            return None
        if isinstance(action, str) and action in ("Forfeit1", "Forfeit2"):
            return {'forfeit': int(action[-1])}
        if action == "Statistics":
            Statistics.Statistics()
        a, b = Statistics.score1, Statistics.score2
        if f.mode == "Penalty":
            # 点球大战覆盖统计模块的比分，此时保留进入点球前的赛果。
            return scores, (a, b), True, extra_score
        if f.mode0 == "HomeAway":
            first = Statistics.periods[0]
            scores = [(first.score1, first.score2), (a-first.score1, b-first.score2)]
        else:
            scores = [(a, b)]
        if f.et:
            # 此处是原始顺序的总比分，扣去进入加时前的平局比分即可拆分加时进球。
            extra_score = a-f.tiescore, b-f.tiescore
        away_rule = f.away_goals_extra if f.et else f.away_goals
        if not f.fixture.knockout or a != b or (away_rule and Match.away_result(scores, f.home_side)):
            return (scores, None, True, extra_score) if f.et else (scores, None, False)
        f.tiescore = a
        if f.et:
            f.mode = "Penalty"
        else:
            f.et = True


def play(left, right, host, knockout, two_legs, level, hide_home=False, stage='', is_final=False,
         home_advantage=True, venues=None, keep_order=False, classic=False, neutral_layout=None,
         difficulty=None, away_goals=False, away_goals_extra=False, champions=False):
    """返回回合比分、点球与加时标志，弃赛时返回选人编号。"""
    teams = left, right
    players = Character.p1num, Character.p2num
    shirts = Character.shirtnum1, Character.shirtnum2
    background = Environment.bgnum
    fields = ("fixture", "controllers", "mode", "mode0", "et", "draw", "tiescore",
              "home_side", "home_advantage", "away_goals", "away_goals_extra",
              "swap_keys", "swap_ends", "obstacle_layout", "home_backgrounds", "home_layouts", "stadium_lights")
    previous = {key: getattr(f, key) for key in fields}
    try:
        # 旧版的 1–3 档对应新版的中等、强和非常强。
        levels = tuple((level or team.level)+(2 if classic else 0) for team in teams)
        f.fixture = Fixture(knockout, levels,
                            (left.human, right.human), hide_home, stage, is_final, difficulty, champions)
        f.controllers = [0 if team.human else team.style for team in teams]
        f.mode = f.mode0 = "HomeAway" if two_legs else "Time"
        f.et = f.draw = False
        f.tiescore = 0
        f.away_goals = bool(knockout and two_legs and host and away_goals)
        f.away_goals_extra = bool(knockout and two_legs and host and away_goals_extra)
        f.swap_keys = False  # 站位可交换，P1 与 P2 按键始终跟人。
        if keep_order:
            f.swap_ends = False
        if venues is not None:
            f.home_backgrounds, f.home_layouts = map(list, zip(*venues))
        f.home_side, f.home_advantage = host, bool(host and home_advantage)
        if host and not two_legs:
            Environment.bgnum, f.obstacle_layout = f.home_field(host, background)
        elif not host:
            if venues and venues[0][0]:
                Environment.bgnum = venues[0][0]
            if neutral_layout is not None:
                f.obstacle_layout = neutral_layout
        Character.select_lineup((left.face, right.face), (left.kit, right.kit))
        MenuAudio.enter("Game")
        return _rounds()
    finally:
        for key, value in previous.items():
            setattr(f, key, value)
        Environment.bgnum = background
        Character.select_lineup(players, shirts)
        MenuAudio.enter("Champions" if champions else "Tournament")
