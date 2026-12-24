"""先设置赛制，再选择参赛形象和个人主场。"""
import pygame

from Functions import Character as ch, Config, Environment, FieldArt as art, Menu, Obstacles
from Functions import TournamentFormat as rules
from Functions.TournamentEngine import STAGED
from Functions.TournamentSwiss import games_per_team
from Functions.TournamentVenue import draw_neutral, draw_neutral_controls, draw_venue
from Functions.TournamentUI import (
    Page, t, title, rank_by, panel, stamp, keys, PLAYER, MINT, WHITE, NAVY, GOLD,
    YELLOW, FAINT, DARK, LINE, ROW, PINK, difficulty_name, prelim_name,
)

MODES = ('cup', 'league', 'groups', *STAGED)
KNOCKOUT_SIZES = range(2, 37)
LEAGUE_SIZES = range(3, 37)


def _ordinal(rank):
    suffix = 'th' if rank % 100 in (11, 12, 13) else {1: 'st', 2: 'nd', 3: 'rd'}.get(rank % 10, 'th')
    return f'{rank}{suffix}'


def _direct_label(direct):
    if not direct:
        return t('直接出线名额', 'Automatic places')
    if direct == 1:
        return t('各组第一名', 'Group winners')
    return t(f'各组前 {direct} 名', f'Top {direct} per group')


def _group_summary(size, groups, total):
    counts = rules.group_sizes(size, groups)
    low, high = min(counts), max(counts)
    width = str(low) if low == high else f'{low}–{high}'
    direct, extra = divmod(total, groups)
    if total == size:
        return t(f'共 {groups} 组，全部 {total} 队出线，小组赛决定排位。',
                 f'All {total} teams advance. Group standings decide the rankings.')
    if groups == 1:
        return t(f'单组 {size} 队，前 {direct} 名出线。', f'One group of {size}. The top {direct} advance.')
    if not direct:
        return t(f'{groups} 组，每组 {width} 队  ·  成绩最好的 {total} 个小组第一出线',
                 f'{groups} groups of {width}  ·  The best {total} group winners advance')
    label = _direct_label(direct)
    bonus = ''
    if extra:
        best = f'the best {_ordinal(direct+1)}-placed team' if extra == 1 else f'{extra} best {_ordinal(direct+1)}-placed teams'
        bonus = t(f' + {extra} 个成绩最好的第 {direct+1} 名', f' + {best}')
    return t(f'{groups} 组，每组 {width} 队  ·  {label}{bonus}  ·  {total} 队出线',
             f'{groups} groups of {width}  ·  {label}{bonus}  ·  {total} advance')


def _cup_summary(size, protect_players=True):
    prelim = rules.cup_prelim(size)
    if not prelim:
        return t(f'{size} 队直接进入淘汰赛，共 {size.bit_length()-1} 轮。',
                 f'{size} teams enter the knockout stage. {size.bit_length()-1} rounds to the title.')
    if not protect_players:
        return t(f'玩家也可能参加资格赛，{2*prelim} 队争 {prelim} 席，{size-2*prelim} 队直接晋级。',
                 f'Players may draw a qualifier. {2*prelim} teams play for {prelim} places, {size-2*prelim} get byes.')
    return t(f'资格赛优先安排最弱的电脑队，{2*prelim} 队争 {prelim} 席，{size-2*prelim} 队直接晋级。',
             f'Qualifying  ·  {2*prelim} teams, weakest CPUs first  ·  Main draw  ·  {size-prelim} teams')


class Setup(Page):
    def __init__(self, faces):
        super().__init__()
        self.faces = [i for i in faces if not ch.characterlist[i].key.startswith(('club-', 'reserve-'))]
        # 复制后改名的同一套球衣也只参加一次抽签。
        unique = {}
        for i, shirt in enumerate(ch.shirts):
            unique.setdefault(pygame.image.tobytes(shirt.image, 'RGBA'), i)
        self.kits = list(unique.values())
        first = ch.p1num if ch.p1num in self.faces else self.faces[0]
        second = (ch.p2num if ch.p2num in self.faces and ch.p2num != first
                  else next((i for i in self.faces if i != first), first))
        self.picks = [first, second]
        # 按球衣标识查找，改名或重排不影响默认值。已删除时优先沿用普通比赛的选择。
        kits = {ch.shirts[i].key: i for i in self.kits}
        self.outfits = [kits.get('Argentina'), kits.get('Spain')]
        for i, fallback in enumerate((ch.shirtnum1, ch.shirtnum2)):
            if self.outfits[i] is None:
                self.outfits[i] = next((k for k in [fallback, *self.kits]
                                        if k in self.kits and k not in self.outfits), 0)
        self.players = 1
        self.select(0)
        self.mode = 'cup'
        self.sizes = dict(cup=16, groups=16, league=8, league_ko=8, swiss=16)
        self._qualified = {mode: rules.stage_default(self.sizes[mode], mode == 'swiss') for mode in STAGED}
        self.group_count, self.qualified_count = rules.defaults(self.sizes['groups'])
        self.previous_groups = None
        self.home_away = self.final_two = self.h2h = False
        self.swiss_home = self.ko_home_away = True
        self.away_goals = self.away_goals_extra = False
        self.third_place = False
        self.seeded = self.player_seeded = True
        self.home_left = True
        self.home_advantage = True
        self.custom_fields = False
        self.venues = [list(Config.home_field(i, Environment.bgnum)) for i in (1, 2)]
        self.neutral_layout = Config.obstacle_layout
        self.random_neutral = False
        self.choosing_neutral = False
        self.difficulty = 3
        self.seconds = Config.gamespan if Config.gamespan in Config.MATCH_LENGTHS else 60
        self.notice = ''

    @property
    def qualified_count(self):
        return self._qualified[self.mode if self.mode in STAGED else 'groups']

    @qualified_count.setter
    def qualified_count(self, value):
        self._qualified[self.mode if self.mode in STAGED else 'groups'] = value

    @property
    def home_away(self):
        return self.swiss_home if self.mode == 'swiss' else self._home_away

    @home_away.setter
    def home_away(self, value):
        if self.mode == 'swiss':
            self.swiss_home = value
        else:
            self._home_away = value

    @property
    def final_only(self):
        return self.mode != 'league' and self.sizes[self.mode] == 2

    @property
    def with_bronze(self):
        return self.mode != 'league' and self.sizes[self.mode] >= 4 and self.third_place

    @property
    def has_home(self):
        return ((self.home_away and not self.final_only) or (self.mode != 'league' and self.final_two)
                or (self.mode == 'swiss' and self.qualified_count > 2 and self.ko_home_away))

    @property
    def has_neutral(self):
        # 三四名决赛始终在中立场进行，即使其余比赛全是主客场。
        return ((not self.home_away and not self.final_only)
                or (self.mode == 'swiss' and self.qualified_count > 2 and not self.ko_home_away)
                or (self.mode != 'league' and (not self.final_two or self.with_bronze)))

    def select(self, i):
        self.side = i
        self.face_page = self.faces.index(self.picks[i])//18
        self.kit_page = self.kits.index(self.outfits[i])//12

    def selection(self):
        self.logo(t('锦标赛', 'Tournament'), 230)
        self.text(t('选择参赛形象', 'Choose your players'), 525, 42, 32, WHITE, 353)
        for n in (1, 2):
            if n == 2 and len(self.faces) < 2:
                continue
            self.button(647+144*n, 43, 136, 46, (t('单人', '1 player'), t('双人', '2 players'))[n-1],
                        ('players', n), MINT if n == self.players else None)
        panel(self.scene, (31, 93, 328, 543), LINE, 20, NAVY)
        for i in range(self.players):
            x = 195 if self.players == 1 else (121, 269)[i]
            self.button(x, 138, 277 if self.players == 1 else 138, 46,
                        t(('玩家一', '玩家二')[i], f'Player {i+1}'), ('side', i),
                        PLAYER[i+1] if self.side == i else None)
        i = self.side
        player = ch.characterlist[self.picks[i]]
        shirt = ch.shirts[self.outfits[i]]
        self.grid(False)
        self.grid(True)
        self.wheel = 'kit_page' if self.mouse[1] >= 414 else 'face_page'
        cpu_hint = self.players == 2 and Config.single_player_keys
        if self.custom_fields and self.has_home:
            draw_venue(self, player, shirt, cpu_hint)
            return
        self.scene.set_clip((32, 169, 326, 327))
        stamp(self.scene, art.spotlight(ch.identity(player, shirt).col), 195, 333)
        Menu.lineup_player(self.scene, i+1, 195, 429, player, shirt)
        self.scene.set_clip(None)
        primary, secondary = (shirt, player) if Config.shirt_names else (player, shirt)
        self.text(primary.display_name, 195, 478, 36, WHITE, 283)
        self.text(secondary.display_name, 195, 521, 26, PLAYER[i+1], 280)
        pygame.draw.line(self.scene, LINE, (57, 558), (333, 558), 2)
        self.text(keys(i+1, self.players == 1), 195, 585 if cpu_hint else 595, 23, FAINT, 285)
        if cpu_hint:
            self.text(t('对电脑   ', 'Vs CPU   ')+keys(i+1, True, compact=True), 195, 616, 19, MINT, 280)

    def grid(self, kit):
        if kit:
            y, items, picks, page, kind, per = 414, self.kits, self.outfits, self.kit_page, 'kit', 12
        else:
            y, items, picks, page, kind, per = 93, self.faces, self.picks, self.face_page, 'face', 18
        panel(self.scene, (376, y, 643, 222 if kit else 306), LINE, 18)
        self.text(t('球衣', 'Shirts') if kit else t('头像', 'Faces'), 445, y+30, 26, MINT)
        if len(items) > per:
            self.pager(912, y+30, page, (len(items)+per-1)//per, kind+'_page')
        hint = ''
        for slot, idx in enumerate(items[page*per:(page+1)*per]):
            rect = pygame.Rect(394+102*(slot%6), y+56+79*(slot//6), 96, 73)
            over = self.hit(rect, (kind, idx))
            active = idx == picks[self.side]
            other = self.players == 2 and idx == picks[1-self.side]
            bg = (242, 252, 254) if over else (205, 224, 236)
            panel(self.scene, rect, None, 9, bg)
            if kit:
                item = ch.shirts[idx]
                img = ch.match_kit(item, .93, .93)
            else:
                item = ch.characterlist[idx]
                img = ch.portrait(item.sides[self.side][0], (59, 66))
            stamp(self.scene, img, *rect.center)
            if over:
                hint = item.display_name
            if active or other or over:
                theme = GOLD if over else PLAYER[self.side+1 if active else 2-self.side]
                pygame.draw.rect(self.scene, theme, rect, 4, border_radius=9)
            if active or other:
                n = self.side+1 if active else 2-self.side
                panel(self.scene, (rect.right-33, rect.bottom-24, 32, 23), None, 6, DARK)
                self.text(f'P{n}', rect.right-17, rect.bottom-13, 19, PLAYER[n])
        self.text(hint, 659, y+30, 23, GOLD, 292)

    def group_rules(self):
        """拖动时同步预览实际分组和出线名额，确认后才离开设置页。"""
        size = self.sizes['groups']
        self.logo(t('锦标赛', 'Tournament'), 230)
        self.text(t('分组与出线', 'Group rules'), 525, 42, 32)
        self.text(t(f'参赛 {size} 队', f'{size} teams'), 910, 42, 23, MINT)
        panel(self.scene, (32, 88, 986, 286), LINE, 18)
        self.text(t('小组数量', 'Groups'), 228, 132, 26)
        choices = rules.group_counts(size)
        if len(choices) == 1:
            groups = choices[0]
            self.text(t('1 组', '1 group'), 708, 132, 26, MINT)
        else:
            groups = self.slider(132, 'group_count', self.group_count, choices)
        pygame.draw.line(self.scene, LINE, (62, 169), (987, 169))
        self.text(t('出线总队数', 'Teams advancing'), 228, 207, 26, WHITE, 355)
        choices = rules.qualified_counts(size)
        total = self.slider(207, 'qualified_count', self.qualified_count, choices)
        sizes = rules.group_sizes(size, groups)
        self.text(t('每组至少 3 队  ·  可选出线队数  ', 'At least 3 per group  ·  Available totals  ')
                  + ' / '.join(map(str, choices)),
                  525, 261, 21, FAINT, 932)
        # 每格代表一个小组。组数不能整除队数时同时列出两种实际人数。
        width = min(190, 936//groups)
        for i, count in enumerate(sizes):
            x = 525 + (2*i+1-groups)*width//2
            rect = pygame.Rect(x-width//2+3, 286, width-6, 69)
            panel(self.scene, rect, None, 9, ROW)
            letter = chr(65+i)
            self.text(t(f'{letter} 组', letter), x, 303, 19, FAINT, width-12)
            self.text(t(f'{count} 队', f'{count} teams'), x, 333, 24, WHITE, width-12)
        direct, extra = divmod(total, groups)
        automatic = groups*direct
        prelim = rules.group_prelim(total)
        panel(self.scene, (32, 390, 986, 243), LINE, 18)
        self.text(_direct_label(direct), 200, 427, 22, FAINT, 271)
        self.text(t(f'{automatic} 队', str(automatic)), 200, 475, 34, MINT if direct else FAINT, 269)
        self.text('+', 362, 460, 32, FAINT)
        bonus = (t(f'成绩最好的小组第 {direct+1} 名', f'Best {_ordinal(direct+1)}-placed teams')
                 if direct else t('成绩最好的小组第一', 'Best group winners'))
        self.text(bonus if extra else t('额外出线名额', 'Extra places'), 525, 427, 22, FAINT, 285)
        self.text(t(f'{extra} 队', str(extra)), 525, 475, 34, MINT if extra else FAINT, 259)
        self.text('=', 688, 460, 32, FAINT)
        self.text(t('出线总数', 'Teams advancing'), 850, 427, 22, FAINT, 280)
        self.text(t(f'{total} 队', str(total)), 850, 475, 34, GOLD, 258)
        pygame.draw.line(self.scene, LINE, (62, 516), (987, 516))
        if total == size:
            detail = t('全部参赛队出线，按小组赛成绩确定排位。',
                       'Every team advances. Group standings determine the rankings.')
        elif extra:
            eligible = sum(count > direct for count in sizes)
            detail = t(f'小组第 {direct+1} 名共 {eligible} 队，按总积分、净胜球、进球数排序，取前 {extra} 名。',
                       f'The best {extra} of {eligible} qualify on points, then goal difference, then goals scored.')
        else:
            games = sorted({(count-1)*(1+self.home_away) for count in sizes})
            amount = '–'.join(map(str, games))
            detail = t(f'小组赛每队踢 {amount} 场，按组内名次直接出线。',
                       f'{amount} group games per team. All places are decided by group standings.')
        if prelim == 1:
            path = t('总排名第一直接进入决赛，其余两队先踢资格赛。',
                     'The top team goes to the final. The other two play a qualifier.')
        elif prelim:
            path = t(f'前 {prelim} 队免踢资格赛，另 {2*prelim} 队按排名进行 {prelim} 组资格赛。',
                     f'The top {prelim} get byes. The other {2*prelim} play {prelim} qualifying ties by rank.')
        elif total == 2:
            path = t('两支出线队直接争夺冠军。', 'The two qualifiers play in the final.')
        else:
            path = t(f'{total} 队直接进入淘汰赛，无需资格赛。', f'All {total} enter the knockout stage directly.')
        self.text(detail, 525, 550, 22, FAINT, 932)
        self.text(path, 525, 593, 24, WHITE, 932)
        self.button(114, 692, 162, 54, t('取消', 'Cancel'), 'group_cancel')
        self.button(388, 692, 327, 54, t('恢复默认', 'Reset defaults'), 'group_reset')
        self.button(882, 692, 270, 56, t('确认', 'Apply'), 'group_apply', YELLOW, 29, True)

    def _legs(self, key, x, y, compact=False):
        if key == 'final':
            value = self.final_two
            labels = t('一回合', 'One leg'), t('两回合', 'Two legs')
        else:
            value = self.home_away
            labels = t('单回合', 'Single'), t('主客场', 'Home & away')
        for step in (-1, 1):
            self.arrow(x+(113 if compact else 216)*step, y, step, (key, not value), 38 if compact else 44)
        self.text(labels[value], x, y, 24 if compact else 28, MINT, 176 if compact else 360)

    def _stage_rows(self, n):
        """总榜出线名额随队数预览。瑞士轮、淘汰赛与决赛各自选择赛制。"""
        swiss = self.mode == 'swiss'
        choices = rules.stage_counts(n)
        total = self.qualified_count if n == self.sizes[self.mode] else rules.stage_default(n, swiss)
        self.text(t('出线总队数', 'Teams advancing'), 228, 369, 26)
        if len(choices) > 1:
            total = self.slider(369, 'qualified_count', total, choices)
        else:
            self.text(str(total), 708, 369, 27, MINT)
        pygame.draw.line(self.scene, LINE, (62, 398), (987, 398))
        if swiss:
            home = t('主客场', 'Home/away')
            choices = ((t('瑞士轮','Swiss'), 'swiss_home', self.swiss_home, (t('中立场','Neutral'),home)),
                       (t('淘汰赛','Knockout'), 'ko_home', self.ko_home_away, (t('单回合','One leg'),home)),
                       (t('决赛','Final'), 'final', self.final_two, (t('一回合','One leg'),t('两回合','Two legs'))))
            for i,(label,key,enabled,values) in enumerate(choices):
                x = 250+316*i
                if i:
                    pygame.draw.line(self.scene, LINE, (x-207,409),(x-207,445))
                self.text(label, x-148,427,23,WHITE,100)
                if key == 'ko_home' and total == 2:
                    self.text(t('直接决赛','Final only'),x,427,21,FAINT,166)
                    continue
                for step in (-1,1):
                    self.arrow(x+step*81,427,step,(key,not enabled),34)
                self.text(values[enabled],x,427,23,MINT,120)
            return total
        self.text(t('联赛及淘汰赛', 'League & KO'), 153, 427, 24, WHITE, 188)
        self._legs('home', 377, 427, True)
        pygame.draw.line(self.scene, LINE, (531, 409), (531, 445))
        self.text(t('决赛', 'Final'), 626, 427, 24)
        self._legs('final', 844, 427, True)
        return total

    def _draw_seeds(self, y, mixed):
        columns = ((65, 172), (253, 179), (448, 186)) if mixed else ((115, 232), (409, 232), (703, 248))
        size = 24 if mixed else 28
        options = [('seeded', t('种子队模式', 'Seeded draw')),
                   ('player_seeded', t('玩家为种子队', 'Seed players')),
                   ('third_place', t('三四名决赛', 'Third place' if mixed else 'Third-place match'))]
        for (key, label), (x, width) in zip(options, columns):
            if key == 'third_place' and self.sizes[self.mode] < 4:
                continue
            if key == 'player_seeded' and not self.seeded:
                panel(self.scene, (x, y-size//2, size, size), LINE, 6, NAVY)
                self.text(label, x+(size+width)//2+5, y, size-3, LINE, width-size-16)
                continue
            self.check((x, y-20, width, 40), label, getattr(self, key), key, size=size)

    def rules(self):
        self.logo(t('锦标赛', 'Tournament'), 230)
        self.competition_switch(False)
        self.button(902,43,231,45,t('欧洲冠军联赛  ›','Champions League  >'),'competition',font=22)
        x = 32
        for key, width in zip(MODES, (114, 128, 236, 236, 236)):
            self.button(x+width//2, 119, width, 56, title(key), ('mode', key),
                        YELLOW if self.mode == key else None, 24)
            x += width+9
        panel(self.scene, (32, 164, 986, 471), LINE, 18)
        league, staged = self.mode == 'league', self.mode in STAGED
        rows = (198, 255, 312) if staged else (204, 264, 324)
        sizes = LEAGUE_SIZES if league or staged else KNOCKOUT_SIZES
        labels = t('参赛队数', 'Teams'), t('每场时长', 'Match length'), t('难度', 'Difficulty')
        for y, label in zip(rows, labels):
            self.text(label, 228, y, 26)
            divider = y+(28 if staged else 30)
            pygame.draw.line(self.scene, LINE, (62, divider), (987, divider))
        n = self.slider(rows[0], 'size', self.sizes[self.mode], sizes)
        self.slider(rows[1], 'time', self.seconds, Config.MATCH_LENGTHS, '"')
        self.slider(rows[2], 'difficulty', self.difficulty, range(7), formatter=difficulty_name)
        if staged:
            total = self._stage_rows(n)
        else:
            if self.final_only:
                self.text(t('赛程', 'Format'), 228, 379, 26)
                self.text(t('直接决赛', 'Straight to the final'), 708, 379, 26, MINT, 369)
            else:
                self.text(t('循环方式', 'League format') if league else t('决赛前', 'Before the final'),
                          228, 379, 26)
                self._legs('home', 708, 379)
            pygame.draw.line(self.scene, LINE, (62, 404), (987, 404))
            if league:
                self.text(t('主客场站位', 'Home team position'), 228, 429, 26)
                self.check((476, 406, 462, 46), t('主队始终在 P1 位（左侧）', 'Home team always on P1 side (left)'),
                           self.home_left, 'home_left')
            else:
                self.text(t('决赛', 'Final'), 228, 429, 26)
                self._legs('final', 708, 429)
        pygame.draw.line(self.scene, LINE, (62, 454), (987, 454))
        if not self.final_only:
            self.text(t('积分相同', 'Tie-break'), 228, 480, 26)
            for j in (False, True):
                self.button(582+252*j, 480, 239, 42, rank_by(j), ('rank', j), MINT if j == self.h2h else None)
            pygame.draw.line(self.scene, LINE, (62, 506), (987, 506))
        # 同时有主客场和中立场时，右侧单独预留一列中立场设置。
        mixed = self.has_home and self.has_neutral
        left, right = ((65, 236), (332, 296)) if mixed else ((135, 294), (550, 392))
        y = 529
        if self.final_only:
            self.text(t('两支球队直接争夺冠军，可选择一回合或两回合。',
                        'The two teams play a one-leg or two-leg final.'), 525, 506, 23, FAINT, 927)
        elif staged:
            if self.mode != 'swiss' or self.swiss_home:
                self.check((left[0], y-20, left[1], 40), t('主队始终在 P1 位', 'Home on P1 side'),
                           self.home_left, 'home_left')
            else:
                self.text(t('瑞士轮为中立场', 'Neutral Swiss games'), left[0]+left[1]//2,y,22,FAINT,left[1]-12)
            if self.sizes[self.mode] >= 4:
                self.check((right[0], y-20, right[1], 40), t('三四名决赛', 'Third-place match'),
                           self.third_place, 'third_place')
        elif not league:
            self._draw_seeds(y, mixed)
        home_y = 550 if league or self.final_only else 573
        if self.has_home:
            self.check((left[0], home_y-20, left[1], 40), t('启用主场优势', 'Home advantage'),
                       self.home_advantage, 'home_advantage')
            self.check((right[0], home_y-20, right[1], 40), t('定制主场场地', 'Custom home grounds'),
                       self.custom_fields, 'custom_fields')
        if self.has_neutral:
            draw_neutral_controls(self, y if mixed else None, home_y)
        if not league:
            self.check((538, 656, 248, 36), t('客场进球规则', 'Away goals'),
                       self.away_goals, 'away_goals', size=25)
            self.check((538, 692, 248, 36), t('加时赛客场进球规则', 'Away goals after ET'),
                       self.away_goals_extra, 'away_goals_extra', size=25)
        if n == 2 and self.final_two and (self.away_goals or self.away_goals_extra):
            detail = t('两回合总比分相同，在勾选的阶段比较客场进球。', 'If the aggregate is level, compare away goals at the selected stages.')
        elif n == 2:
            detail = t('打平时先加时，仍然打平则点球决胜。', 'Ties go to extra time, then penalties.')
        elif self.mode == 'cup':
            detail = _cup_summary(n, not self.seeded or self.player_seeded)
        elif staged:
            if self.mode == 'swiss':
                games = games_per_team(n)
                stage = (t(f'瑞士轮每队 {games//2} 主 {games//2} 客', f'Swiss · {games//2} home, {games//2} away')
                         if self.swiss_home else t(f'瑞士轮每队 {games} 场中立场',f'Swiss · {games} neutral games'))
            else:
                games = (n-1)*(1+self.home_away)
                stage = t(f'联赛每队 {games} 场', f'{games} league games per team')
            detail = stage + t(f'  ·  前 {total} 名晋级淘汰赛', f'  ·  Top {total} advance to the knockout stage')
            prelim = rules.group_prelim(total)
            if prelim:
                detail += t(f'  ·  前 {prelim} 名轮空', f'  ·  Byes for the top {prelim}')
        elif league:
            rounds = (n-1+n%2)*(1+self.home_away)
            detail = t(f'共 {rounds} 轮，每队 {(n-1)*(1+self.home_away)} 场。',
                       f'{rounds} rounds, {(n-1)*(1+self.home_away)} games per team.')
        else:
            counts = (self.group_count, self.qualified_count) if n == self.sizes['groups'] else rules.defaults(n)
            detail = _group_summary(n, *counts)
        hovered = next((key for rect, key in self.hits if rect.collidepoint(self.mouse)), None)
        if hovered == 'away_goals':
            detail = t('仅限两回合淘汰赛。次回合常规时间结束时总比分相同，客场进球多者获胜。',
                       'Two-legged ties only. If level after normal time, the team with more away goals wins.')
        elif hovered == 'away_goals_extra':
            detail = t('仅限两回合淘汰赛。加时后总比分仍相同，比较含加时在内的客场进球，再决定是否点球。',
                       'Two-legged ties only. If still level after extra time, count all away goals before penalties.')
        elif hovered in ('seeded', 'player_seeded'):
            region = t('组', 'group') if self.mode == 'groups' else t('分区', 'section')
            if self.seeded and self.player_seeded:
                detail = t(f'玩家优先成为种子。没有玩家的{region}在最强档中随机选一队。',
                           f'Players are seeds. Each CPU-only {region} draws one of its strongest teams as a seed.')
            elif self.seeded:
                detail = t(f'玩家按非种子队抽签，每个{region}从最强的电脑队中随机选一支种子队。',
                           f'Players are unseeded. Each {region} draws a seed from its strongest CPU teams.')
            else:
                detail = t('启用种子队模式后，可选择是否将玩家列为种子队。',
                           'Enable the seeded draw to choose whether players are seeds.')
        elif hovered in (('rank', False), ('rank', True)) and self.mode == 'cup':
            detail = t('未设季军赛时，三、四名先比总积分。同分且没有交手记录时，比较净胜球。',
                       'Without a third-place match, compare points first. Use goal difference if the teams never met.')
        elif hovered == 'third_place':
            if self.mode != 'cup' and self.qualified_count == 2:
                detail = t('出线前总排名第三和第四的球队以单场比赛争夺季军。',
                           'Teams ranked third and fourth before the knockout stage play for third place.')
            elif self.mode != 'cup' and self.qualified_count == 3:
                detail = t(f'{prelim_name(self.mode)}负方与出线前总排名第四的球队以单场比赛争夺季军。',
                           'The play-off loser plays the fourth-ranked team for third place.' if self.mode == 'swiss'
                           else 'The losing qualifier plays the fourth-ranked team for third place.')
            else:
                detail = t('半决赛负方以单场比赛争夺季军。',
                           'The losing semi-finalists play one match for third place.')
        elif hovered == 'custom_fields':
            detail = t('玩家在下一步选择自己的主场，电脑队的主场随机分配。',
                       'Choose your home ground in the next step. CPU teams get random home grounds.')
        elif hovered == 'neutral_picker':
            detail = t('点击预览并选择中立场障碍。主客场比赛不受影响。',
                       'Preview and pick a neutral layout. Home and away games are unaffected.')
        elif hovered == 'random_neutral':
            last = len(Obstacles.NAMES)-1
            detail = t(f'每场中立场比赛从 01 至 {last} 号障碍中随机抽取一种布局。',
                       f'Neutral matches draw a random layout from 01 to {last} each time.')
        self.text(detail, 525, 610, 21, FAINT, 920)

    def draw(self, rules, saved=False):
        self.can_switch = False
        self.begin()
        if self.choosing_neutral:
            draw_neutral(self)
            return
        if self.previous_groups is not None:
            self.group_rules()
            return
        if rules:
            self.rules()
        else:
            self.selection()
        knockout = rules and self.mode != 'league'
        self.button(102 if knockout else 114, 692, 140 if knockout else 162, 54, t('返回', 'Back'), 'back')
        if rules:
            caption = (t(f'已选存档 {saved} · 更换', f'Slot {saved} · Change') if type(saved) is int
                       else t('赛事存档', 'Saved tournaments'))
            if self.mode == 'groups' and not self.final_only:
                self.button(276, 692, 180, 54, caption, 'resume', font=22)
                self.button(449, 692, 140, 54, t('分组与出线', 'Group rules'), 'group_rules', MINT, 22)
            elif knockout:
                self.button(352, 692, 332, 54, caption, 'resume', MINT, 25)
            else:
                self.button(388, 692, 327, 54, caption, 'resume', MINT, 25)
        draw = t(f'抽签至存档 {saved}', f'Draw · Slot {saved}') if type(saved) is int else t('随机抽签', 'Draw teams')
        self.button(908 if knockout else 882, 692, 218 if knockout else 270, 56, t('下一步', 'Next') if rules else draw,
                    'players' if rules else 'draw', YELLOW, 29, True)
        if not rules:
            count = self.sizes[self.mode]
            self.text(t(f'{title(self.mode)} · {count} 队 · {self.seconds}"',
                        f'{title(self.mode)} · {count} teams · {self.seconds}"'),
                      470, 679, 23, WHITE, 511)
            summary = t('难度  ', 'Difficulty  ')+difficulty_name(self.difficulty)
            if self.has_home and self.custom_fields:
                summary += t('  ·  电脑主场随机分配', '  ·  Random CPU grounds')
            self.text(summary, 470, 707, 21, MINT, 511)
        if self.notice:
            self.text(self.notice, 525, 652, 20, PINK, 967)

    def get_action(self):
        action = super().get_action()
        if self.previous_groups is not None and action == 'back':
            return 'group_cancel'
        return 'neutral_picker' if self.choosing_neutral and action == 'back' else action

    def change(self, action):
        if action == 'group_rules':
            self.previous_groups = self.group_count, self.qualified_count
            return
        if action in ('group_cancel', 'group_apply'):
            if action == 'group_cancel':
                self.group_count, self.qualified_count = self.previous_groups
            self.previous_groups = None
            return
        if action == 'group_reset':
            self.group_count, self.qualified_count = rules.defaults(self.sizes['groups'])
            return
        if action == 'neutral_picker':
            self.choosing_neutral = not self.choosing_neutral
            return
        if action in ('home_left', 'third_place', 'seeded', 'player_seeded', 'away_goals', 'away_goals_extra',
                      'home_advantage', 'custom_fields', 'random_neutral'):
            setattr(self, action, not getattr(self, action))
            return
        key, value = action
        if key == 'players':
            if value > min(len(self.faces), len(self.kits)):
                return
            self.players = value
            if value == 2 and self.picks[0] == self.picks[1]:
                self.picks[1] = next(f for f in self.faces if f != self.picks[0])
            if value == 2 and self.outfits[0] == self.outfits[1]:
                self.outfits[1] = next(k for k in self.kits if k != self.outfits[0])
            self.select(value-1)
        elif key == 'side':
            self.select(value)
        elif key == 'mode':
            self.mode = value
        elif key == 'face':
            if value not in self.faces:
                return
            if self.players == 2 and value == self.picks[1-self.side]:
                self.picks.reverse()
            self.picks[self.side] = value
        elif key == 'kit':
            if value not in self.kits:
                return
            if self.players == 2 and value == self.outfits[1-self.side]:
                self.outfits.reverse()
            self.outfits[self.side] = value
        elif key == 'face_page':
            self.face_page = (self.face_page+value) % ((len(self.faces)+17)//18)
        elif key == 'kit_page':
            self.kit_page = (self.kit_page+value) % ((len(self.kits)+11)//12)
        elif key == 'home':
            self.home_away = value
        elif key == 'swiss_home':
            self.swiss_home = value
        elif key == 'ko_home':
            self.ko_home_away = value
        elif key == 'final':
            self.final_two = value
        elif key == 'rank':
            self.h2h = value
        elif key == 'size':
            if self.sizes[self.mode] != value:
                if self.mode == 'groups':
                    self.group_count, self.qualified_count = rules.defaults(value)
                elif self.mode in STAGED:
                    self.qualified_count = rules.stage_default(value, self.mode == 'swiss')
            self.sizes[self.mode] = value
        elif key == 'group_count':
            self.group_count = value
        elif key == 'qualified_count':
            self.qualified_count = value
        elif key == 'time':
            self.seconds = value
        elif key == 'difficulty':
            self.difficulty = value
        elif key == 'neutral_layout':
            self.neutral_layout = value
            self.random_neutral = self.choosing_neutral = False
        elif key == 'stadium':
            venue = self.venues[self.side]
            venue[0] = (venue[0]-1+value) % Environment.bgtotal + 1
        elif key == 'layout':
            venue = self.venues[self.side]
            venue[1] = (venue[1]+value) % len(Obstacles.NAMES)

    def resource_error(self):
        count = self.sizes[self.mode]
        if count > len(self.faces):
            return t('没有足够的人物形象', 'Not enough player portraits')
        if count > len(self.kits):
            return t('没有足够的球衣', 'Not enough shirts')
        return ''

    def entries(self):
        error = self.resource_error()
        if error:
            raise ValueError(error)
        options = dict(mode=self.mode, size=self.sizes[self.mode], home_away=self.home_away and not self.final_only,
                       home_left=self.home_left,
                       home_advantage=self.home_advantage, custom_fields=self.has_home and self.custom_fields,
                       neutral_layout=self.neutral_layout, random_neutral=self.has_neutral and self.random_neutral,
                       venues=[v.copy() for v in self.venues[:self.players]], difficulty=self.difficulty,
                       final_two=self.mode != 'league' and self.final_two,
                       head_to_head=not self.final_only and self.h2h, seconds=self.seconds)
        if self.mode != 'league':
            options.update(third_place=self.with_bronze, away_goals=self.away_goals,
                           away_goals_extra=self.away_goals_extra)
        if self.mode in ('cup', 'groups'):
            seeded = self.seeded and not self.final_only
            # 未启用种子队时，沿用资格赛优先安排低档电脑的规则。
            options.update(seeded=seeded, player_seeded=not seeded or self.player_seeded)
        if self.mode == 'groups':
            options.update(group_count=self.group_count)
        if self.mode == 'groups' or self.mode in STAGED:
            options.update(qualified_count=self.qualified_count)
        if self.mode == 'swiss':
            options.update(ko_home_away=self.ko_home_away)
        humans = list(zip(self.picks, self.outfits))[:self.players]
        return options, humans, self.faces, self.kits
