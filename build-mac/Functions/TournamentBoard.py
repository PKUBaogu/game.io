"""已抽签赛事的晋级图、积分榜、赛程和下一场比赛。"""
from functools import lru_cache
from math import ceil, cos, pi, sin

import pygame

from Functions import Button, Character as ch, Config, Environment, FieldArt as art, Obstacles, Slider
from Functions.Language import tr
from Functions.TournamentEngine import Match, STAGED
from Functions.TournamentRanks import event_rows, final_places
from Functions.TournamentUI import (
    Page, t, title, phase_name, stage, name, name_heading, short_name, profile, rank_by, panel, stamp,
    cup, keys, difficulty_name, prelim_name,
    PLAYER, MINT, WHITE, NAVY, GOLD, YELLOW, FAINT, ROW, DARK, LINE, PINK, HOVER,
)


WIN_FILL = (15, 92, 86)
ADVANCED = (255, 235, 60)
UCL_ADVANCE = (13, 72, 174)
UCL_DIRECT = (22, 89, 207)
UCL_LIGHT = (121, 213, 255)
# 双向大签表的视口恰好容纳五列。两端对齐首轮，正中对齐决赛。
TREE_GAP = 198
TREE_WIDTH = 178
STRENGTHS = (('非常弱', 'Very weak'), ('弱', 'Weak'), ('中等', 'Medium'),
             ('强', 'Strong'), ('非常强', 'Very strong'))


@lru_cache(maxsize=12)
def _star(size):
    """共用同一枚抗锯齿种子队星标，即使头像背景较亮也保留轮廓。"""
    center = size*2
    image = pygame.Surface((center*2, center*2), pygame.SRCALPHA)
    for color, scale in ((DARK, 1), (GOLD, .8)):
        points = []
        for i in range(10):
            radius = scale * center * (.48 if i % 2 else 1)
            points.append((center+round(radius*sin(i*pi/5)), center-round(radius*cos(i*pi/5))))
        pygame.draw.polygon(image, color, points)
    return pygame.transform.smoothscale(image, (size, size))


def seed_star(scene, x, y, size=20):
    stamp(scene, _star(size), x, y)


def strength(team, season):
    if team.human:
        return '—'
    if season.difficulty is None:
        # 旧赛事在不同阶段可采用不同强度，不能用某轮的数值代表整届。
        return difficulty_name(None)
    return t(*STRENGTHS[team.level-1])


def event_totals(season, places):
    """按最终名次列出全体参赛队，含小组出局队。每回合计一场，点球大战不计入进球。"""
    return sorted(event_rows(season).values(), key=lambda row: places[row.team][0])


def knockout_title(day, season):
    if day is season.prelim:
        return t('正赛附加赛', 'Qualifying play-off')
    if day[0] is season.bronze:
        return t('三四名决赛', 'Third place')
    if any(m.qualifier for m in day):
        return t('淘汰赛附加赛', 'Knockout play-offs') if season.champions else prelim_name(season.mode)
    if any(m.bye for m in day):
        return t('首轮', 'First round')
    return stage(len(day))


def champions_mode(s):
    return {'classic': t('经典', 'Classic'), 'dark': t('黑马', 'Dark horse'),
            'wild': t('狂野', 'Wild')}[s.champions]


def active_stage(s):
    """比赛和统计页共用同一个阶段名称，主客场两回合属于同一轮。"""
    if s.in_prelim:
        return knockout_title(s.prelim, s)
    if s.bracket:
        # 签表标题指整轮比赛，计时牌和统计页只指其中一场。
        label = knockout_title(s.current, s).removesuffix('s')
        return (t('杯赛 · ', 'Cup · ') if s.mode == 'cup' else '') + label
    n = s.round_index + 1
    if s.mode == 'groups':
        return t(f'小组赛第 {n} 轮', f'Group stage · Round {n}')
    if s.mode == 'swiss':
        if s.round_index >= s.swiss_games:
            return t('瑞士轮补赛', 'Swiss · Make-up')
        return t(f'瑞士轮第 {n} 轮', f'Swiss · Round {n}')
    return t(f'联赛第 {n} 轮', f'League · Round {n}')


def stage_places(s):
    """晋级抽签和晋级之路共用第一阶段的原始名次，不混入淘汰赛成绩。"""
    if not s.bracket or s.mode == 'cup':
        return {}
    return {row.team: (chr(65+i) if s.mode == 'groups' else '#') + str(rank)
            for i in range(len(s.groups)) for rank, row in enumerate(s.table(i), 1)}


def matchday(index, total):
    return t(f'第 {index+1} / {total} 轮', f'Round {index+1} / {total}')


def ordinal(rank):
    suffix = 'th' if rank % 100 in (11, 12, 13) else {1: 'st', 2: 'nd', 3: 'rd'}.get(rank % 10, 'th')
    return f'{rank}{suffix}'


def place_label(rank, shared):
    if rank == 1:
        return t('冠军', 'Champion')
    return t(('并列' if shared else '') + f'第 {rank} 名',
             ('Tied for ' if shared else '') + ordinal(rank))


def score(pair):
    return f'{pair[0]} - {pair[1]}'


def decider(m, short=False):
    if m.forfeited_by:
        return '' if short else f'P{m.forfeited_by} '+t('弃赛', 'forfeited')
    if m.away_winner:
        if short:
            return t('客', 'AG')
        return t('加时客场进球胜', 'Away goals after ET') if m.extra_time else t('客场进球胜', 'Away goals')
    if m.penalties:
        return t('点', 'PEN') if short else t('点球 ', 'Pens ')+score(m.penalties)
    if m.extra_time:
        return t('加', 'AET') if short else t('加时胜', 'After extra time')
    return ''


def score_details(m, compact=False):
    """按首回合站位列出各时段进球。总比分含加时，点球大战只决定胜者。"""
    if m.forfeited_by:
        return [decider(m)]
    if not m.scores:
        return [t('两回合', 'Two legs')] if m.two_legs else []
    if not (m.two_legs or m.extra_time):
        if compact:
            return [t('平局', 'Draw')] if not m.winner else []
        return [t('常规时间  ', 'Full time  ')+score(m.aggregate)]

    def part(label, goals):
        return label+' '+(f'{goals[0]}:{goals[1]}' if compact else score(goals))

    # 旧赛事只保存了最后一回合含加时的比分，不能凭总分推测加时进球数。
    bundled = m.extra_time and m.extra_score is None
    legs = m.scores if bundled else m.regulation_scores
    periods = []
    if m.two_legs:
        periods.append(part(t('首', 'L1') if compact else t('首回合', 'Leg 1'), legs[0]))
        last = t('次', 'L2') if compact else t('次回合', 'Leg 2')
        if bundled:
            last += t('含加时', ' incl. ET')
        periods.append(part(last, legs[1]))
    else:
        last = t('含加时', 'AET') if bundled else t('常规', 'FT') if compact else t('常规时间', 'Regulation')
        periods.append(part(last, legs[0]))
    deciders = []
    if m.extra_score is not None:
        deciders.append(part(t('加时', 'ET' if compact else 'Extra time'), m.extra_score))
    if m.away_winner:
        deciders.append(t('客场进球', 'AG') if compact else decider(m))
    if m.penalties:
        deciders.append(part(t('点球', 'PEN' if compact else 'Penalties'), m.penalties))
    if compact:
        return periods + deciders
    lines = ['     '.join(periods)]
    if deciders:
        lines.append('     '.join(deciders))
    if m.two_legs or not bundled:
        lines.insert(0, t('总比分  ', 'Aggregate  ' if m.two_legs else 'After extra time  ')+score(m.aggregate))
    return lines


def hide_home(s, m):
    """瑞士轮显示主客场标记，即使主队固定在左边。"""
    return s.home_left and not m.knockout and s.mode != 'swiss'


def layout_label(layout):
    obstacle = tr(Obstacles.NAMES[layout]) if layout else t('无障碍', 'No obstacles')
    return f'{layout:02}  {obstacle}'


def field_label(bg):
    if bg in Environment.FINAL_BACKGROUNDS:
        return (t('满座球场 · 白天', 'Full stands · Day') if bg == Environment.FINAL_BACKGROUNDS[0]
                else t('满座球场 · 夜晚', 'Full stands · Night'))
    return tr('Day {}' if bg % 2 else 'Night {}', (bg+1)//2)


def format_match(m, hide_home):
    parts = []
    if m.two_legs:
        parts.append(t('两回合', 'Two legs'))
    if m.host and not hide_home:
        home = name(m.a if m.host == 1 else m.b)
        if m.two_legs:
            parts.append(t(f'{home} 先主场', f'{home} home first'))
        else:
            parts.append(t(f'{home} 主场', f'{home} at home'))
    elif not m.host:
        parts.append(t('单回合', 'Single game'))
        if m.neutral_layout is not None:
            parts.extend((t('中立场', 'Neutral'), layout_label(m.neutral_layout)))
    return ' · '.join(parts)


def venue_details(s, m):
    """先显示赛制，再按比赛次序标明实际球场。旧档已赛场次不推测随机背景。"""
    info = format_match(m, hide_home(s, m))
    current = s.tour_rules >= 5 or not m.scores
    venues = s.match_venues(m) if current else ()
    if not m.host:
        if venues:
            info += ' · '+field_label(venues[0][0])
        return [info]
    lines = [info] if info else []
    if venues or s.custom_fields:
        for i in ((m.host-1, 2-m.host) if m.two_legs else (m.host-1,)):
            team = (m.a, m.b)[i]
            bg, layout = venues[i] if venues else s.venue(team)
            if bg:
                detail = f'{name(team)}  ·  {field_label(bg)}'
                if layout is not None:
                    detail += '  ·  '+layout_label(layout)
                lines.append(detail)
    return lines


class Board(Page):
    def __init__(self, season):
        super().__init__()
        self.s = season
        self.win_fill = UCL_ADVANCE if season.champions else WIN_FILL
        self.accent = UCL_LIGHT if season.champions else MINT
        self.slot = None
        self.notice = ''
        self.focus_round()

    def focus_round(self):
        """对局后定位到下一位玩家的小组。结束时回到冠军所在页。"""
        s = self.s
        self.tab = 'games' if s.in_prelim else 'bracket' if s.bracket else 'table'
        self.days = s.days
        # 已踢完的欧冠附加赛保留在赛程第一页，瑞士轮从第二页起，积分只计正赛。
        self.offset = int(bool(s.prelim) and not s.in_prelim)
        self.day = (len(self.days)-1-int(s.in_bronze) if s.bracket
                    else min(len(self.days)-1, self.offset + s.round_index))
        self.sheet = 0
        self.calendar = False
        self.group = self.page = self.group_sheet = 0
        self.team_groups = {p: i for i, g in enumerate(s.groups) for p in g}
        self.wild_rows = s.wildcard_table() if s.wildcards else []
        self.advancing = set(s.qualifiers()) if s.mode != 'league' and s.groups else set()
        self.group_places = stage_places(s)
        self.preview_ranks = {}
        if s.next_match and not s.next_match.knockout and s.mode in ('league', *STAGED):
            self.preview_ranks = {row.team: n for n, row in enumerate(s.table(), 1)}
        self.pot = ({team: i for i, teams in enumerate(s.pots, 1) for team in teams}
                    if s.mode == 'swiss' else {})
        if s.champions:
            self.play_in = {team for m in s.prelim for team in (m.a, m.b)}
            self.pot.update((team, 5) for team in self.play_in if team not in self.pot)
            self.pot_page = next(self.pot[team]-1 for team in s.entrants if team.human == 1)
        self.places = final_places(s)
        self.awards = []
        self.award = 0
        self.summary_page = 0
        if s.champion:
            self.tab = 'summary'
            self.summary = event_totals(s, self.places)
            self.awards = [s.champion] + sorted(
                (team for team in s.entrants if team.human and team != s.champion),
                key=lambda team: team.human)
        self.tree_page = 0
        self.tree_scroll = self.tree_limit = 0
        if s.bracket:
            self.focus_bracket()
        if s.groups:
            m = s.next_match
            if m:
                watched = m.a if m.a.human else m.b
            else:
                watched = s.champion or next((p for p in s.teams if p.human), s.table()[0].team)
            self.follow_team(watched)
        self.active_day = self.day

    @property
    def rows_per_page(self):
        return 6 if self.s.mode == 'groups' else 12

    def follow_team(self, watched):
        self.group = self.team_groups[watched]
        rows = self.s.table(self.group)
        rank = next(i for i, row in enumerate(rows) if row.team == watched)
        self.page = rank // self.rows_per_page
        if self.s.mode == 'groups':
            self.group_sheet = next((i//2 for i, item in enumerate(self.group_games())
                                     if item == watched or isinstance(item, Match)
                                     and watched in (item.a, item.b)), 0)

    def change(self, action):
        key, value = action
        if key == 'tab':
            self.tab = value
            self.calendar = False
        elif key == 'page':
            self.page = (self.page+value) % ceil(len(self.s.groups[self.group])/self.rows_per_page)
        elif key == 'summary_page':
            self.summary_page = (self.summary_page+value) % ceil(len(self.summary)/12)
        elif key == 'pot':
            self.pot_page = value
        elif key == 'pot_page':
            self.pot_page = (self.pot_page+value) % len(self.s.pots)
        elif key == 'group':
            self.group = (self.group+value) % len(self.s.groups)
            self.page = self.group_sheet = 0
        elif key == 'group_sheet':
            self.group_sheet = (self.group_sheet+value) % ceil(len(self.group_games())/2)
        elif key == 'tree_page':
            self.tree_page = (self.tree_page+value) % (self.sections+1)
        elif key in ('tree_scroll', 'tree_wheel'):
            if key == 'tree_wheel':
                value = self.tree_scroll + value * (TREE_GAP//2)
            self.tree_scroll = max(0, min(value, self.tree_limit))
        elif key == 'finals':
            self.tree_page = self.sections
        elif key == 'calendar':
            self.calendar = not self.calendar
        elif key in ('day', 'jump', 'today'):
            if key == 'day':
                self.day = (self.day+value) % len(self.days)
            else:
                self.day = self.active_day if key == 'today' else value
            self.sheet = 0
            self.calendar = False
        elif key == 'sheet':
            self.sheet = (self.sheet+value) % ceil(len(self.fixture_rows())/9)
        elif key == 'award':
            self.award = (self.award+value) % len(self.awards)
            team = self.awards[self.award]
            self.summary_page = next(i for i, row in enumerate(self.summary) if row.team == team)//12
            # 查看玩家的最终名次时，积分榜也翻到这名玩家所在的页面。
            if team in self.team_groups:
                self.follow_team(team)

    def round_title(self, index):
        s = self.s
        day = self.days[index]
        index -= self.offset
        if day is not s.prelim and index < len(s.rounds):
            if s.mode == 'swiss':
                text = (f'{index+1} / {s.swiss_games}' if index < s.swiss_games else t('补赛', 'Make-up'))
                return phase_name(s.mode)+'  '+text
            if s.mode in STAGED:
                return f'{phase_name(s.mode)}  {index+1} / {len(s.rounds)}'
            return matchday(index, len(s.rounds))
        return knockout_title(day, s)

    @property
    def visible_seeds(self):
        # 回看小组赛时保留原始种子标记，不因已抽好淘汰赛签表而改变。
        if self.tab == 'summary':
            return self.s.group_seeds if self.s.groups else self.s.knockout_seeds
        if self.tab == 'bracket' or (self.tab == 'games' and self.day-self.offset >= len(self.s.rounds)):
            return self.s.knockout_seeds
        return self.s.group_seeds

    def seed_key(self, x, y):
        if self.visible_seeds:
            seed_star(self.scene, x-35, y, 26)
            self.text(t('种子队', 'Seed'), x+12, y, 20, GOLD, 66)

    def portrait(self, team, x, y, height, side=0, *, seeds=None, card=0):
        if self.s.champions:
            # 与场上共用左右朝向、赛果表情和玩家换脸。
            photo = ch.characterlist[team.face].sides[side][card]
            stamp(self.scene, ch.portrait(photo, (round(height*8/9), height)), x, y)
        else:
            self.avatar(team, x, y, height, side)
        if team in (self.visible_seeds if seeds is None else seeds):
            # 星标固定在头像的外角，保留原有胜者底色及真人专属队名颜色。
            size = min(27, max(20, height//2+3))
            dx = round(height*.37)
            seed_star(self.scene, x+dx if side else x-dx, y+(height-size)//2, size)

    def draw(self):
        self.begin()
        s = self.s
        self.logo(t('欧洲冠军联赛', 'Champions League') if s.champions else title(s.mode),
                  164 if s.mode in ('cup', 'league') else 296)
        heading = t('赛事结束', 'Full time') if s.champion else self.round_title(self.active_day)
        if self.tab == 'games' and not s.champion:
            heading = t('当前  ', 'Now  ')+heading
        self.text(heading, 534, 28, 31, WHITE, 265)
        subtitle = (champions_mode(s)+'   ·   ') if s.champions else ''
        self.text(subtitle + t('难度  ', 'Difficulty  ')+difficulty_name(s.difficulty),
                  534, 60, 21, MINT, 268)
        if self.slot is not None:
            self.text(t(f'存档 {self.slot}', f'Slot {self.slot}'), 727, 42, 22, FAINT, 82)
        self.button(840, 42, 128, 43, t('新赛事', 'New event'), 'new', font=22)
        self.button(968, 42, 102, 43, t('主菜单', 'Menu'), 'back', font=22)
        tabs = []
        if s.in_prelim:
            tabs.append(('pots', t('分档名单', 'Pots')))
        if s.groups:
            tabs.append(('table', t('积分榜', 'Standings')))
        if self.wild_rows:
            n = s.direct + 1
            tabs.append(('wildcard', t(f'最佳第{n}名', 'Best '+ordinal(n))))
        if s.bracket:
            tabs.append(('bracket', t('晋级之路', 'Bracket')))
        tabs.append(('games', t('赛程赛果', 'Fixtures')))
        if s.champion:
            tabs.append(('summary', t('赛事总览', 'Overview')))
        spacing = min(134, (432 if s.mode in STAGED else 536)//len(tabs))
        for i, (key, caption) in enumerate(tabs):
            rect = self.button(27+spacing//2+i*spacing, 106, spacing-8, 43, caption, ('tab', key),
                               MINT if self.tab == key else None, 23)
            if key == 'wildcard' and self.tab != key:
                pygame.draw.rect(self.scene, GOLD, rect, width=2, border_radius=10)
        self.hover = None
        if self.tab == 'bracket':
            self.bracket()
        elif self.tab == 'pots':
            self.pot_list()
        elif self.tab in ('table', 'wildcard'):
            self.standings()
        elif self.tab == 'summary':
            self.overview()
        else:
            self.fixtures()
        self.footer()
        if self.hover:
            self.tooltip(*self.hover)
        if self.notice:
            panel(self.scene, (240, 5, 570, 55), PINK, 12, DARK)
            self.text(self.notice, 525, 32, 22, PINK, 545)

    def pot_list(self):
        """附加赛期间列出全部 40 支球队，尚未晋级的 8 支单列为第五档。"""
        self.wheel = 'pot_page'
        for i, pot in enumerate(self.s.pots):
            caption = t(f'{i+1} 档 · {len(pot)} 队', f'Pot {i+1} · {len(pot)}')
            self.button(373+143*i, 106, 132, 39, caption, ('pot', i),
                        MINT if i == self.pot_page else None, 21)
        panel(self.scene, (31, 144, 988, 483), LINE, 16)
        columns = (207, 432, 611, 750, 912)
        for x, label in zip(columns, (t('球队', 'Club'), t('球员', 'Player'),
                                      t('打法', 'Tactics'), t('强度', 'Strength'), t('资格', 'Entry'))):
            self.text(label, x, 168, 21, FAINT)
        for j, team in enumerate(self.s.pots[self.pot_page]):
            y = 211+j*48
            rect = pygame.Rect(42, y-23, 966, 46)
            over = rect.collidepoint(self.mouse)
            if over:
                self.hover = rect, team
            panel(self.scene, rect, MINT if team.human else None, 8,
                  HOVER if over else ROW if j%2 == 0 else NAVY)
            self.kit(team, 83, y, 36)
            self.text(ch.shirts[team.kit].display_name, columns[0], y, 23, PLAYER[team.human], 193)
            self.portrait(team, 333, y, 41)
            self.text(ch.characterlist[team.face].display_name, columns[1]+16, y, 21, WHITE, 170)
            if team.human:
                art.player_tag(self.scene, team.human, (columns[2], y))
            else:
                self.text(profile(team), columns[2], y, 20, FAINT, 125)
            self.text(strength(team, self.s), columns[3], y, 21, WHITE, 128)
            status = (t('附加赛', 'Play-off') if self.pot_page == 4 else
                      t('直通 · 种子', 'Seeded') if self.pot_page == 0 else t('直通', 'Direct'))
            self.text(status, columns[4], y, 21, MINT, 149)

    def overview(self):
        league = self.s.mode == 'league'
        pages = ceil(len(self.summary)/12)
        self.wheel = 'summary_page'
        self.pager(904, 106, self.summary_page, pages, 'summary_page', 86, 38)
        if not league:
            self.seed_key(616, 106)
            if self.visible_seeds:
                self.text(t('全部回合', 'All legs'), 732, 106, 20, FAINT, 123)
            else:
                self.text(t('含全部回合', 'All legs included'), 673, 106, 21, FAINT, 210)
        panel(self.scene, (31, 144, 988, 483), LINE, 16)
        labels = (t('最终名次', 'Final rank'), name_heading(), t('玩家 / 电脑', 'Player / CPU'),
                  t('电脑强度', 'CPU strength'), t('场', 'P'), t('进球', 'GF'),
                  t('失球', 'GA'), t('净胜球', 'GD'), t('积分', 'Pts'))
        columns = (116, 309, 481, 630, 734, 793, 853, 914, 972)
        for x, label in zip(columns, labels):
            self.text(label, x, 167, 20, FAINT, 145 if x < 700 else 58)
        step = min(66, 432//min(12, len(self.summary)))
        first = 12*self.summary_page
        for j, row in enumerate(self.summary[first:first+12]):
            team = row.team
            theme = PLAYER[team.human]
            champion = team == self.s.champion
            y = 188+step//2+j*step
            rect = pygame.Rect(42, y-step//2, 966, step-1)
            tint = ROW if j % 2 == 0 else NAVY
            if champion:
                tint = self.win_fill
            elif team.human:
                tint = art.mix(NAVY, theme, .15)
            if rect.collidepoint(self.mouse):
                tint = HOVER
                self.hover = rect, team
            panel(self.scene, rect, None, 6, tint)
            self.text(place_label(*self.places[team]), 116, y, 21, GOLD if champion else FAINT, 132)
            self.portrait(team, 211, y, min(47, step-3))
            self.kit(team, 255, y, min(36, step-7))
            self.text(name(team), 339, y, 22, theme, 121)
            if team.human:
                art.player_tag(self.scene, team.human, (columns[2], y))
            else:
                self.text(profile(team), columns[2], y, 20, FAINT, 145)
            self.text(strength(team, self.s), columns[3], y, 21, FAINT if team.human else MINT, 137)
            for x, value in zip(columns[4:], (row.played, row.gf, row.ga, f'{row.gd:+}' if row.gd else '0')):
                self.text(value, x, y, 22, WHITE, 57)
            self.text(row.points, columns[-1], y, 23, GOLD, 53)
        if self.s.champions and first == 36:
            # 总览第 4 页只列附加赛出局的四支队，附上其对应的两回合比分。
            self.text(t('正赛附加赛 · 两回合赛果', 'Qualifying play-offs · Both legs'),
                      525, 354, 22, WHITE, 900)
            for j, game in enumerate(self.s.prelim):
                self.fixture_row(game, 398+60*j, 55)

    def standings(self):
        s = self.s
        wildcard = self.tab == 'wildcard'
        groups = s.mode == 'groups' and not wildcard
        rows = self.wild_rows if wildcard else s.table(self.group)
        per = self.rows_per_page if groups else 12
        first = 0 if wildcard else self.page*per
        clinched = s.clinched if not s.champion else None
        if wildcard:
            self.seed_key(616, 106)
            n = s.direct+1
            panel(self.scene, (672, 86, 346, 40), None, 9, WIN_FILL)
            self.text(t(f'小组第 {n} 名 · 前 {s.wildcards} 名出线',
                        f'{ordinal(n)} in group · Top {s.wildcards} advance'), 845, 106, 22, MINT, 326)
        elif groups:
            letter = chr(65+self.group)
            self.pager(894, 106, self.group, len(s.groups), 'group', 96, 38,
                       t(letter+' 组', 'Group '+letter))
            self.wheel = 'group'
            if len(rows) > per:
                self.pager(670, 106, self.page, ceil(len(rows)/per), 'page', 73, 38)
                if 144 <= self.mouse[1] < 428 or len(s.groups) == 1:
                    self.wheel = 'page'
            else:
                self.text(rank_by(s.head_to_head), 669, 106, 22, FAINT, 200)
        else:
            self.pager(904, 106, self.page, ceil(s.size/12), 'page', 86, 38)
            self.wheel = 'page'
            if s.mode in STAGED:
                if s.home_away and not s.bracket:
                    self.check((307, 84, 186, 44), t('主队始终在 P1 位', 'Home always left'),
                               s.home_left, 'home_left', size=23)
                n = s.qualified_count
                if s.champions:
                    panel(self.scene, (501, 88, 277, 36), None, 8, self.win_fill)
                    self.text(t('前 8 直通 · 9–24 名踢附加赛', '1–8 advance · 9–24 play-offs'),
                              639, 106, 20, WHITE, 263)
                else:
                    panel(self.scene, (501, 88, 130, 36), None, 8, WIN_FILL)
                    self.text(t(f'前 {n} 名晋级', f'Top {n} qualify'), 566, 106, 20, MINT, 120)
                    self.text(rank_by(s.head_to_head), 713, 106, 20, FAINT, 146)
            elif s.home_away:
                self.check((438 if s.champion else 318, 84, 198 if s.champion else 206, 44),
                           t('主队始终在 P1 位', 'Home always left'), s.home_left, 'home_left', size=23)
            if clinched:
                self.text(t('提前夺冠  ', 'Clinched  ')+name(clinched), 659, 106, 22, GOLD, 244)
            elif s.mode == 'league' and s.home_away:
                self.text(rank_by(s.head_to_head), 721, 106, 20, FAINT, 138)
            elif s.mode == 'league':
                self.text(t('同分看 ', 'Tie-break  ')+rank_by(s.head_to_head), 594, 106, 22, FAINT, 317)
        panel(self.scene, (31, 144, 988, 483), LINE, 16)
        labels = [t('名次', '#'), name_heading(),
                  t('电脑强度', 'CPU strength') if s.champion else t('玩家 / 电脑', 'Player / CPU'),
                  t('场', 'P'), t('胜', 'W'), t('平', 'D'), t('负', 'L'),
                  t('进球', 'GF'), t('失球', 'GA'), t('净胜球', 'GD'), t('积分', 'Pts')]
        if wildcard:
            labels[2] = t('所在小组', 'Group')
        columns = (70, 228, 385 if s.champions else 406, 538, 595, 650, 705, 761, 822, 891, 973)
        for x, label in zip(columns, labels):
            self.text(label, x, 167, 20, FAINT, 154 if x in columns[1:3] else 65)
        if s.champions:
            self.text(t('档', 'Pot'), 483, 167, 19, FAINT, 42)
        step = min(76 if groups else 66, (224 if groups else 432)//min(per, len(rows)))
        for j, row in enumerate(rows[first:first+per]):
            rank = first+j+1
            y = 188+step//2+j*step
            r = pygame.Rect(42, y-step//2, 966, step-1)
            team = row.team
            theme = PLAYER[team.human]
            tint = ROW if j % 2 == 0 else NAVY
            if team.human:
                tint = art.mix(NAVY, theme, .15)
            advancing = rank == 1 if s.mode == 'league' else team in self.advancing
            if s.champions and rank <= 8:
                tint = UCL_DIRECT
            elif advancing:
                tint = self.win_fill
            if r.collidepoint(self.mouse):
                tint = art.mix(tint, self.accent, .15) if advancing else HOVER
                self.hover = (r, team)
            panel(self.scene, r, None, 6, tint)
            if advancing:
                pygame.draw.rect(self.scene, self.accent, (42, r.y+3, 4, step-7), border_radius=2)
            if team == clinched:
                stamp(self.scene, cup(min(step-6, 38)), 70, y)
            else:
                self.text(rank, 70, y, 22, self.accent if advancing else FAINT)
            self.portrait(team, 115, y, min(47, step-3))
            self.kit(team, 157, y, min(36, step-7))
            self.text(name(team), 243, y, 23, theme, 125)
            if s.champions:
                if team.human:
                    art.player_tag(self.scene, team.human, (385, y))
                else:
                    self.text(strength(team, s) if s.champion else profile(team), 385, y, 20, FAINT, 133)
                self.text(self.pot[team], 483, y, 21, self.accent, 40)
            elif wildcard:
                letter = chr(65+self.team_groups[team])
                info = t(letter+' 组', 'Group '+letter)
                art.player_line(self.scene, team.human, info, (410, y), 20, theme if team.human else FAINT, 179)
            elif team.human:
                art.player_tag(self.scene, team.human, (410, y))
            else:
                self.text(strength(team, s) if s.champion else profile(team), 410, y, 20, FAINT, 179)
            for x, value in zip(columns[3:], (row.played, row.won, row.drawn, row.lost,
                                              row.gf, row.ga, f'{row.gd:+}' if row.gd else '0', row.points)):
                self.text(value, x, y, 24 if x == 973 else 22, GOLD if x == 973 else WHITE, 65 if x == 891 else 53)
            if (s.champions and rank == 8 or wildcard and rank == s.wildcards
                    or s.mode in STAGED and rank == s.qualified_count):
                pygame.draw.line(self.scene, self.accent, (53, r.bottom), (996, r.bottom), 2)
        if groups:
            self.group_preview()

    def group_preview(self):
        s = self.s
        i = min(s.round_index, len(s.rounds)-1)
        games = self.group_games()
        pygame.draw.line(self.scene, LINE, (57, 428), (993, 428))
        if not s.direct:
            rule = t(f'取最好的 {s.wildcards} 个小组第一', f'Best {s.wildcards} group winners')
        elif s.direct >= len(s.groups[self.group]):
            rule = t('本组全部出线', 'All teams qualify')
        elif self.wild_rows:
            rule = t(f'前 {s.direct} 名和最佳第 {s.direct+1} 名',
                     f'Top {s.direct} and best {ordinal(s.direct+1)}')
        else:
            rule = t(f'前 {s.direct} 名出线', f'Top {s.direct} qualify')
        if self.wild_rows:
            self.button(196, 456, 292, 36, rule, ('tab', 'wildcard'), font=20)
            pygame.draw.lines(self.scene, GOLD, False, [(324,450), (330,456), (324,462)], 3)
        else:
            self.text(rule, 196, 456, 21, WHITE, 298)
        pages = ceil(len(games)/2)
        label = self.round_title(i)
        if pages > 1:
            label += f'  ·  {self.group_sheet+1}/{pages}'
            if 428 <= self.mouse[1] <= 626:
                self.wheel = 'group_sheet'
        self.pager(525, 456, self.group_sheet, pages, 'group_sheet', 149, 34, label)
        xc = 789 if self.visible_seeds else 851
        panel(self.scene, (xc-71, 439, 142, 34), None, 8, WIN_FILL)
        self.text(t('晋级区', 'Qualifying') if not s.bracket else t('已出线', 'Qualified'),
                  xc, 456, 20, MINT, 132)
        self.seed_key(937, 456)
        for j, item in enumerate(games[self.group_sheet*2:self.group_sheet*2+2]):
            self.fixture_row(item, 511+59*j, 54, self.group)

    def group_games(self, index=None, day=None):
        """同一小组的对阵和轮空共用一个列表。组内赛程结束时只显示一行提示。"""
        index = self.group if index is None else index
        day = min(self.s.round_index, len(self.s.rounds)-1) if day is None else day
        fixtures = [m for m in self.s.rounds[day] if self.team_groups[m.a] == index]
        if not fixtures:
            return [None]
        playing = {team for m in fixtures for team in (m.a, m.b)}
        return fixtures + [team for team in self.s.groups[index] if team not in playing]

    def fixture_rows(self):
        """按小组列出同一天的全部场次。轮空只在展示时补行，不生成虚拟比赛。"""
        if self.days[self.day] is self.s.prelim or self.day-self.offset >= len(self.s.rounds):
            return [(m, None) for m in self.days[self.day]]
        return [(item, i if self.s.mode == 'groups' else None)
                for i in range(len(self.s.groups)) for item in self.group_games(i, self.day-self.offset)]

    def round_grid(self):
        total = len(self.days)
        columns = min(total, 10)
        rows = ceil(total/columns)
        width = min(132, 956//columns)
        height = min(72, 406//rows)
        for i, (label, color) in enumerate(((t('已赛', 'Played'), MINT),
                                             (t('本轮', 'Current'), GOLD),
                                             (t('未赛', 'Upcoming'), FAINT))):
            x = 339+180*i
            pygame.draw.circle(self.scene, color, (x-62, 180), 6)
            self.text(label, x+8, 180, 22, color)
        for i in range(total):
            x = 525 - (columns-1)*width//2 + (i % columns)*width
            y = 408 - (rows-1)*height//2 + (i//columns)*height
            color = MINT if self.s.champion or i < self.active_day else GOLD if i == self.active_day else None
            caption = str(i+1-self.offset)
            if self.days[i] is self.s.prelim:
                caption = t('正赛前', 'Qual.')
            elif self.s.mode == 'swiss' and self.s.swiss_games <= i-self.offset < len(self.s.rounds):
                caption = t('补赛', 'Make-up')
            if i-self.offset >= len(self.s.rounds):
                day = self.days[i]
                if day[0] is self.s.bronze:
                    caption = t('季军赛', '3rd')
                elif day[0].qualifier:
                    caption = prelim_name(self.s.mode) if self.s.mode == 'swiss' else t('资格赛', 'Playoff')
                else:
                    caption = {1: t('决赛', 'Final'), 2: t('半决赛', 'SF'),
                               4: t('1/4', 'QF')}.get(len(day), t(f'1/{len(day)}', f'R{2*len(day)}'))
            self.button(x, y, width-10, height-10, caption, ('jump', i), color, 25)

    def fixtures(self):
        games = self.fixture_rows()
        panel(self.scene, (31, 144, 988, 483), LINE, 16)
        self.pager(900, 106, self.day, len(self.days), 'day', 99, 38, self.round_title(self.day))
        self.wheel = 'day'
        if self.s.mode == 'league':
            self.button(499, 106, 132, 40, t('全部轮次', 'All rounds'), ('calendar', 0),
                        MINT if self.calendar else None, 21)
        elif self.s.mode in STAGED:
            self.button(516, 106, 100, 40, t('全部轮次', 'Rounds'), ('calendar', 0),
                        MINT if self.calendar else None, 21)
            if len(games) <= 9 and not self.calendar:
                self.seed_key(625, 106)
        elif len(games) <= 9:
            self.seed_key(625, 106)
        if self.day != self.active_day or self.calendar:
            self.button(739, 106, 72, 38, t('末轮', 'Last') if self.s.champion else t('本轮', 'Now'),
                        ('today', 0), None, 19)
        if self.calendar:
            self.round_grid()
            return
        if self.days[self.day] is self.s.prelim:
            self.text(t('8 队争夺 4 个正赛席位', '8 teams compete for 4 league places'),
                      525, 188, 31, WHITE, 900)
            for j, (game, _) in enumerate(games):
                self.fixture_row(game, 264+j*81, 73)
            self.text(t('主客场两回合，按总比分决胜。胜者进入第四档，与 32 支直通队一起参加瑞士轮。',
                        'Winners over two legs join pot 4. They meet the 32 direct qualifiers in the league stage.'),
                      525, 585, 22, FAINT, 922)
            return
        if len(games) > 9:
            self.pager(633, 106, self.sheet, ceil(len(games)/9), 'sheet', 42, 34)
            if self.mouse[1] >= 142:
                self.wheel = 'sheet'
        step = min(72, 458//min(len(games), 9))
        items = games[self.sheet*9:self.sheet*9+9]
        for j, (entry, group) in enumerate(items):
            y = (385-len(items)*step//2)+j*step+step//2
            self.fixture_row(entry, y, step-3, group)

    def fixture_row(self, entry, y, h, group=None):
        # 淘汰赛的轮空占签位，小组和联赛的轮空则只有球队。复用同一套列位置。
        m = entry if isinstance(entry, Match) else None
        advances = m and m.bye
        if advances:
            entry, m = m.a, None
        rect = pygame.Rect(45, y-h//2, 960, h)
        nxt = m and self.s.next_match is m
        over = rect.collidepoint(self.mouse)
        if over and entry is not None:
            self.hover = rect, entry
        panel(self.scene, rect, MINT if nxt else None, 9, HOVER if over else ROW)
        if group is not None:
            letter = chr(65+group)
            panel(self.scene, (55, y-16, 86, 32), LINE, 8, DARK)
            self.text(t(letter+' 组', 'Group '+letter), 98, y, 19, MINT, 76)
            if entry is None:
                self.text(t('该组本轮无比赛', 'No fixtures for this group'), 575, y, 22, FAINT)
                return
            x, role, label, kit, face, host = 575, 386, 279, 186, 138, 94
        elif m and m.knockout:
            # 为常规回合、加时和点球留足横向空间，避免与主客标记重合。
            x, role, label, kit, face, host = 525, 436, 336, 248, 201, 160
        else:
            x, role, label, kit, face, host = 525, 436, 319, 222, 174, 128
        for i, team in enumerate((m.a, m.b) if m else (entry,)):
            d = -1 if not i else 1
            won = m and team == m.winner
            if won:
                edge = x+d*(role+41)
                inner = x+d*(host-21)
                panel(self.scene, (min(edge, inner), rect.top+3, abs(edge-inner), h-6), None, 7, self.win_fill)
            card = 1 if won else 2 if m and m.winner else 0
            self.portrait(team, x+d*face, y, min(46, h-5), i, card=card)
            self.kit(team, x+d*kit, y, min(37, h-9))
            self.text(name(team), x+d*label, y, 24, GOLD if won else PLAYER[team.human],
                      128 if m and m.knockout else 142)
            art.player_tag(self.scene, team.human or 'CPU', (x+d*role, y), min(h-8, 26), 43, FAINT)
            if m and m.host and not hide_home(self.s, m):
                if i+1 == m.host:
                    self.text(t('主', 'H'), x+d*host, y, 21, MINT)
                elif self.s.mode == 'swiss':
                    self.text(t('客', 'A'), x+d*host, y, 21, FAINT)
        if not m:
            self.text(t('轮空', 'Bye'), x, y, 24, MINT)
            self.text(t('直接晋级', 'Advances') if advances else t('本轮休息', 'No match this round'),
                      x+label, y, 22, GOLD if advances else FAINT, 274)
            return
        result = score(m.aggregate) if m.scores else 'VS'
        extra = '  '.join(score_details(m, compact=True))
        self.text(result, x, y-10 if extra else y, 25, WHITE if m.scores else MINT, 115 if group is not None else 184)
        if m.forfeited_by:
            art.player_line(self.scene, m.forfeited_by, t('弃赛', 'forfeited'), (x,y+12), 17, GOLD, 115)
        elif extra:
            self.text(extra, x, y+12, 18, GOLD, 2*host-44)

    def focus_bracket(self):
        """按实际签位定位下一场，较大的淘汰赛从两翼向中央决赛展开。"""
        tree = self.s.bracket
        slots = len(tree[0])
        self.depth = slots.bit_length()
        if slots > 8:
            self.sections = 0
            self.tree_limit = 2 * (self.depth-3) * TREE_GAP
            self.tree_scroll = self.tree_limit//2
            if not self.s.champion and len(tree[-1]) > 4:
                current = tree[-1]
                match = self.s.next_match or next((m for m in current if m.a.human or m.b and m.b.human), None)
                right = match and current.index(match) >= len(current)//2
                self.tree_scroll = self.tree_limit if right else 0
            return
        # 一页每列最多 8 场。有小组名次时每页最多 3 列，给队名和点球比分留空间。
        self.sections = 2 if slots == 8 and self.group_places else 0
        self.cutoff = min(3, self.depth-2) if self.sections else 0
        if not self.sections:
            return
        if len(tree) > self.cutoff or self.s.champion:
            self.tree_page = self.sections
            return
        current = tree[-1]
        match = self.s.next_match or next((m for m in current if m.a.human or m.b and m.b.human), None)
        if match:
            self.tree_page = current.index(match) // (len(current)//self.sections)

    def section_navigation(self):
        if not self.sections:
            self.text(t('悬停查看回合比分和球员', 'Hover for legs and team details'),
                      847 if self.visible_seeds else 791, 106, 22, FAINT, 331 if self.visible_seeds else 433)
            return
        page, count = self.tree_page, self.sections
        if page == count:
            caption = t('决赛阶段', 'Final rounds')
        elif count == 2:
            caption = (t('上半区', 'Upper half'), t('下半区', 'Lower half'))[page]
        else:
            caption = t(f'第 {page+1} 分区', f'Section {page+1}')
        self.pager(849, 106, page, count+1, 'tree_page', 147, 38,
                   f'{caption}  ·  {page+1}/{count+1}')
        self.wheel = 'tree_page'

    def bracket(self):
        s = self.s
        tree = s.bracket
        self.seed_key(625, 106)
        if self.tree_limit:
            self.wide_bracket()
            return
        self.section_navigation()
        panel(self.scene, (23, 140, 1004, 496), LINE, 16, DARK)
        # 每一轮按整张签表的序号取比赛，分页不会改变相邻关系与晋级方向。
        preliminary = self.tree_page < self.sections
        begin, stop = (0, self.cutoff) if preliminary else (self.cutoff, self.depth)
        depth = stop-begin
        gap = 248 if depth == 4 else 307
        width = gap-36
        mid = 525 if depth >= 3 or preliminary else 387
        start = mid-(depth-1)*gap//2
        top, span = 184, 444
        for i in range(begin, stop):
            total = len(tree[0]) >> i
            count = total // self.sections if preliminary else total
            offset = self.tree_page*count if preliminary else 0
            x = start+(i-begin)*gap
            ink = GOLD if i+1 == len(tree) and not s.in_bronze else FAINT
            label = knockout_title(tree[i], s) if i < len(tree) else stage(total)
            self.text(label, x, 164, 23, ink, width-10)
            for j in range(count):
                slot = offset+j
                m = tree[i][slot] if i < len(tree) else None
                cy = top+round((j+.5)*span/count)
                h = 51 if count == 8 else 80 if count >= 4 else 109
                if i+1 < stop:
                    a = x+width//2
                    b = x+gap-width//2
                    dest = top+round((j//2*2+1)*span/count)
                    color = self.accent if m and m.winner else LINE
                    pygame.draw.lines(self.scene, color, False, [(a-1,cy),(a+18,cy),(a+18,dest),(b,dest)], 2)
                waiting = (None, None)
                if i == len(tree):
                    waiting = tuple(src.winner for src in tree[-1][2*slot:2*slot+2])
                self.tie(m, x, cy, width, h, waiting)
        end = start+(depth-1)*gap
        if preliminary:
            dest = stage(len(tree[0]) >> stop)
            self.button(end, top+span//2, width-30, 42, t('前往'+dest, 'View '+dest),
                        ('finals', 0), font=22)
            return
        if depth < 3:
            end = 847 if depth == 2 else 740
        stamp(self.scene, cup(145 if depth >= 3 else 209), end, 262 if depth >= 3 else 335)
        if s.third_place:
            self.text(t('三四名决赛', 'Third place'), end, 491, 23, GOLD if s.in_bronze else FAINT)
            self.tie(s.bronze, end, 558, width, 88, (None, None))
        elif s.champion:
            self.text(t('冠军', 'Champions'), end, 495, 28, GOLD)
            self.portrait(s.champion, end, 548, 64)
            self.text(name(s.champion), end, 601, 25, ADVANCED, 206)
        else:
            current = next(m for m in tree[-1] if not m.bye)
            self.text(t('本轮赛制', 'Round format'), end, 515, 21, FAINT)
            self.text(t('主客场', 'Home & away') if current.two_legs else t('单回合', 'Single game'),
                      end, 556, 26, GOLD, width)

    def tree_navigation(self):
        """滑条松开前实时预览，左右滚动不改变淘汰赛的比赛顺序。"""
        track = pygame.Rect(204, 593, 642, 38)
        active = self.drag == 'tree_scroll'
        offset = (Slider.index_at(self.drag_x, track.left, track.right, self.tree_limit+1)
                  if active else self.tree_scroll)
        self.sliders['tree_scroll'] = track, range(self.tree_limit+1), offset
        self.wheel = 'tree_wheel'
        middle = self.tree_limit//2
        left, right = ((t('银色半区', 'Silver'), t('蓝色半区', 'Blue')) if self.s.ucl_rules >= 2
                       else (t('上半区', 'Upper half'), t('下半区', 'Lower half')))
        for x, label, value in ((738, left, 0), (850, t('决赛', 'Final'), middle),
                                (962, right, self.tree_limit)):
            self.button(x, 106, 106, 40, label, ('tree_scroll', value),
                        MINT if value == offset else None, 20)
        pygame.draw.line(self.scene, LINE, (39,590), (1011,590))
        self.text(t('向左', 'Left'), 86, 612, 21, FAINT, 92)
        self.text(t('向右', 'Right'), 964, 612, 21, FAINT, 92)
        for step in (-1,1):
            value = max(0, min(offset+step*TREE_GAP, self.tree_limit))
            action = ('tree_scroll', value) if value != offset else None
            self.arrow(525+step*364, 612, step, action, 34)
        for i in range(1, self.tree_limit//TREE_GAP):
            x = track.left+round(track.width*i*TREE_GAP/self.tree_limit)
            pygame.draw.line(self.scene, GOLD if x == 525 else LINE, (x,605), (x,619), 3)
        Slider.draw(self.scene, track.left, track.right, 612, offset, self.tree_limit+1,
                    track.inflate(28,0).collidepoint(self.mouse), active)
        return 525+middle-offset

    def wide_bracket(self):
        """首轮前半部分在左，后半部分在右；同列由上到下对应原签表顺序。"""
        s, tree = self.s, self.s.bracket
        panel(self.scene, (23,140,1004,496), LINE, 16, DARK)
        center = self.tree_navigation()
        view = pygame.Rect(30, 143, 990, 446)
        previous_clip = self.scene.get_clip()
        self.scene.set_clip(view)
        top, span = 174, 414
        for i in range(self.depth):
            total = len(tree[0]) >> i
            label = knockout_title(tree[i], s) if i < len(tree) else stage(total)
            ink = GOLD if i+1 == len(tree) and not s.in_bronze else FAINT
            count = max(1, total//2)
            for side in ((-1,1) if total > 1 else (0,)):
                x = center + side*(self.depth-1-i)*TREE_GAP
                if x+TREE_GAP//2 <= view.left or x-TREE_GAP//2 >= view.right:
                    continue
                self.text(label, x, 158, 21, ink, TREE_WIDTH)
                start = count if side > 0 else 0
                # 33–36 队最多 4 场资格赛，其余均为轮空。轮空占一行，实赛占两行。
                narrow = count > 8
                units = ([1 if m.bye else 2 for m in tree[i][start:start+count]]
                         if narrow else [1]*count)
                step = span/sum(units)
                used = 0
                for j, rows in enumerate(units):
                    slot = start+j
                    m = tree[i][slot] if i < len(tree) else None
                    y = round(top+(used+rows/2)*step)
                    used += rows
                    height = (int(step*rows)-2 if narrow else
                              48 if count == 8 else 82 if count == 4 else 100)
                    if side:
                        dest = round(top+(j//2+.5)*span/max(1,count//2))
                        mid = x-side*(TREE_GAP//2)
                        edge = x-side*(TREE_WIDTH//2)
                        target = x-side*(TREE_GAP-TREE_WIDTH//2)
                        color = self.accent if m and m.winner else LINE
                        pygame.draw.lines(self.scene, color, False,
                                          [(edge,y), (mid,y), (mid,dest), (target,dest)], 2)
                    waiting = (None,None)
                    if i == len(tree):
                        waiting = tuple(None if s.ucl_rules >= 2 and src.bye else src.winner
                                        for src in tree[-1][2*slot:2*slot+2])
                    self.tie(m, x, y, TREE_WIDTH, height, waiting)
        if view.left-TREE_GAP//2 < center < view.right+TREE_GAP//2:
            stamp(self.scene, cup(133), center, 244)
            if s.third_place:
                self.text(t('三四名决赛', 'Third place'), center, 465, 21,
                          GOLD if s.in_bronze else FAINT, TREE_WIDTH)
                self.tie(s.bronze, center, 532, TREE_WIDTH, 96, (None,None))
            elif s.champion:
                self.text(t('冠军', 'Champion'), center, 463, 23, GOLD)
                self.portrait(s.champion, center, 513, 61)
                self.text(name(s.champion), center, 565, 23, ADVANCED, TREE_WIDTH)
        self.scene.set_clip(previous_clip)

    def _tie_teams(self, m, waiting):
        if not m:
            return waiting
        if m.bye and self.s.mode == 'swiss' and self.s.tour_rules >= 5:
            # 单独的直通签也靠下摆放，与晋级后进入的下方签位一致。
            return None, m.a
        return m.a, m.b

    def bracket_icon(self, team, x, y, size):
        if Config.shirt_names:
            self.kit(team, x, y, size)
        else:
            self.avatar(team, x, y, size)

    def wide_tie(self, m, rect, waiting):
        """紧凑对阵卡。大号卡分行显示签位和点球提示，小号卡为比分预留空间。"""
        compact_bye = m and m.bye and rect.height < 30
        tall = rect.height >= 80
        if not compact_bye:
            pygame.draw.line(self.scene, LINE, (rect.left+6,rect.centery), (rect.right-6,rect.centery))
        for i in range(1 if compact_bye else 2):
            y = rect.centery if compact_bye else rect.centery+(1 if i else -1)*(rect.height//4)
            team = m.a if compact_bye else self._tie_teams(m, waiting)[i]
            if not team:
                self.text(t('轮空晋级', 'Bye') if m else t('待定', 'TBD'),
                          rect.centerx, y, 18, MINT if m else FAINT, rect.width-12)
                continue
            won = m and team == m.winner
            if won:
                area = rect.inflate(-6,-4) if compact_bye else pygame.Rect(
                    rect.left+3, rect.centery+1 if i else rect.top+2, rect.width-6, rect.height//2-3)
                panel(self.scene, area, None, 5, self.win_fill)
            fg = ADVANCED if won or not m else FAINT if m.scores else PLAYER[team.human]
            head_h = 29 if tall else 19 if compact_bye else 21
            self.bracket_icon(team, rect.left+head_h//2+8, y, head_h)
            seeded = team in self.s.knockout_seeds
            if self.s.ucl_rules >= 2:
                seeded = m and (m.bye or m.two_legs and team == m.b)
            if seeded:
                seed_star(self.scene, rect.left+9, y+(head_h-12)//2, 17 if tall else 14)
            result = ''
            if compact_bye:
                result = t('轮空', 'Bye')
            elif m and not m.bye:
                result = str(m.aggregate[i]) if m.scores else '-'
                if m.penalties:
                    result += f'({m.penalties[i]})'
            score_w = 46 if compact_bye or m and m.penalties else 32 if result else 0
            left = rect.left+head_h+12
            right = rect.right-score_w-4
            if team.human:
                # 最密集的资格赛签位只有约 18 像素高，编号固定在头像右侧。
                row_h = rect.height if compact_bye else rect.height//2
                height = min(24 if tall else 19, row_h-3)
                width = 35 if tall else 28
                art.player_tag(self.scene, team.human, (left+width//2,y), height, width)
                left += width+4
            label = name(team)
            prefix = self.group_places.get(team,'')
            tag = decider(m, short=True) if won else ''
            # 过长的队名用简称，悬停始终可看全称。保留签位、点球提示和完整比分。
            detail = ' '.join(k for k in (prefix, tag) if k) if tall else ''
            if not tall:
                label = ' '.join(k for k in (prefix, label, tag) if k)
            if Button.GameFont(Config.font, 14).size(label)[0] > right-left:
                label = short_name(team)
                if not tall:
                    label = ' '.join(k for k in (prefix, label, tag) if k)
            mid = (left+right)//2
            self.text(label, mid, y-8 if detail else y, 20 if tall else 18, fg, right-left)
            if detail:
                self.text(detail, mid, y+10, 16, MINT, right-left)
            if result:
                self.text(result, rect.right-2-score_w//2, y, 17 if compact_bye else 19,
                          MINT if compact_bye else fg, score_w-4)

    def tie(self, m, x, y, w, h, waiting):
        rect = pygame.Rect(0, 0, w, h)
        rect.center = x, y
        if m and m.bye and self.s.ucl_rules >= 2 and len(self.s.bracket) == 1:
            first = self.s._stage_rank[m.a] // 2 * 2 + 1
            panel(self.scene, rect, LINE, 9, NAVY)
            self.text(t(f'第 {first} / {first+1} 名', f'#{first} / #{first+1}'), x, y-10, 18, ADVANCED, w-12)
            self.text(t('十六强待抽签', 'Draw pending'), x, y+10, 16, FAINT, w-12)
            return
        over = m and rect.collidepoint(self.mouse) and self.scene.get_clip().collidepoint(self.mouse)
        if over:
            self.hover = (rect, m.a if m.bye else m)
        nxt = m and m is self.s.next_match
        edge = WHITE if over else MINT if nxt else LINE
        panel(self.scene, rect, edge, 9, HOVER if over else ROW if m else NAVY)
        if w == TREE_WIDTH:
            self.wide_tie(m, rect, waiting)
            return
        pygame.draw.line(self.scene, LINE, (rect.left+8,y), (rect.right-8,y))
        for i in (0, 1):
            line = y + (1 if i else -1)*(h//4)
            p = self._tie_teams(m, waiting)[i]
            if p is None:
                if m and m.bye:
                    self.text(t('轮空晋级', 'Bye'), x, line, 20, MINT)
                else:
                    self.text(t('待定', 'TBD'), x, line, 21, FAINT)
                continue
            won = m and p == m.winner
            if won:
                area = pygame.Rect(rect.left+3, rect.top+3 if not i else y+1, w-6, h//2-4)
                panel(self.scene, area, None, 6, self.win_fill)
            fg = ADVANCED if won or not m else FAINT if m.scores else PLAYER[p.human]
            tag = decider(m, short=True) if won else ''
            # 头像、玩家、出线签位、比分独立排版。长队名可用简称，玩家编号始终同样清晰。
            head = min(h//2-4, 33)
            self.bracket_icon(p, rect.left+head//2+8, line, head)
            if p in self.s.knockout_seeds:
                seed_star(self.scene, rect.left+9, line+(head-15)//2, 19)
            left = rect.left+head+12
            if p.human:
                badge_h = min(26, h//2-5)
                badge_w = min(39, round(badge_h*1.55))
                art.player_tag(self.scene, p.human, (left+badge_w//2, line), badge_h, badge_w)
                left += badge_w+5
            if self.group_places:
                slot = self.group_places[p]
                slot_w = 35 if len(slot) > 2 else 24
                self.text(slot, left+slot_w//2, line, 18, MINT, slot_w)
                left += slot_w+4
            score_w = 43 if m and m.penalties else 28 if m and not m.bye else 0
            right = rect.right-7-score_w
            if tag:
                self.text(tag, right-17, line, 18, MINT, 32)
                right -= 37
            text = name(p)
            if Button.GameFont(Config.font, 15).size(text)[0] > right-left:
                text = short_name(p)
            self.text(text, (left+right)//2, line, 20 if h < 60 else 23, fg, right-left)
            if not score_w:
                continue
            value = str(m.aggregate[i]) if m.scores else '-'
            if m.penalties:
                value += f'({m.penalties[i]})'
            self.text(value, rect.right-6-score_w//2, line, 21, fg, score_w-2)

    def award_card(self):
        team = self.awards[self.award]
        theme = PLAYER[team.human]
        if len(self.awards) > 1:
            self.arrow(71, 690, -1, ('award', -1), 43)
            self.arrow(707, 690, 1, ('award', 1), 43)
            if 647 <= self.mouse[1] < 733 and 31 <= self.mouse[0] < 741:
                self.wheel = 'award'
        if team == self.s.champion:
            stamp(self.scene, cup(69), 132, 690)
        else:
            art.player_tag(self.scene, team.human, (132,690), 36, 52)
        seeds = self.s.group_seeds if self.s.groups else self.s.knockout_seeds
        self.portrait(team, 205, 689, 68, seeds=seeds, card=int(team == self.s.champion))
        self.kit(team, 276, 691, 53)
        if team == self.s.champion and team.human:
            art.player_line(self.scene, team.human, name(team), (411,689), 28, theme, 193)
        else:
            self.text(name(team), 411, 689, 30, theme, 193)
        label = place_label(*self.places[team])
        paged = len(self.awards) > 1
        self.text(label, 600, 681 if paged else 689, 29, GOLD, 153)
        if paged:
            for i in range(len(self.awards)):
                x = 600 + 18*i - 9*(len(self.awards)-1)
                pygame.draw.circle(self.scene, GOLD if self.award == i else LINE, (x,712), 5)

    def footer(self):
        s, m = self.s, self.s.next_match
        panel(self.scene, (31, 647, 988, 86), LINE, 16)
        if s.champion:
            self.award_card()
            label = t('重播颁奖', 'Replay ceremony')
        elif m:
            solo = not (m.a.human and m.b.human)
            ranks = self.preview_ranks
            for i, team in enumerate((m.a, m.b)):
                # 从外侧往中央依次排列头像、球衣和姓名，避免遮住主场说明及按键。
                sign = 1 if i else -1
                x = 392+sign*148
                seeds = s.knockout_seeds if m.knockout else s.group_seeds
                if s.ucl_rules >= 2 and m.knockout and not s.in_prelim:
                    seeds = (m.b,) if m.two_legs else ()
                self.portrait(team, 392+sign*316, 689, 62, i, seeds=seeds)
                sx = 392+sign*259
                if ranks:
                    rank = ranks[team]
                    panel(self.scene, (sx-29,655,58,24), LINE, 8, DARK)
                    self.text(t(f'第{rank}名', ordinal(rank)), sx, 667, 18, MINT, 54)
                    self.kit(team, sx, 703, 42)
                else:
                    self.kit(team, sx, 690, 49)
                self.text(name(team), x, 674, 27, PLAYER[team.human], 163)
                if team.human:
                    art.player_line(self.scene, team.human, keys(team.human, solo, compact=True),
                                    (x, 707), 20, WHITE, 163)
                else:
                    self.text(profile(team), x, 707, 20, FAINT, 163)
            show_host = m.host and not hide_home(s, m)
            self.text('VS', 392, 675 if show_host else 690, 25, YELLOW)
            if show_host:
                home = t('左', 'Left') if m.host == 1 else t('右', 'Right')
                venue = home + (t('侧先主场', ' home first') if m.two_legs else t('侧主场', ' at home'))
                self.text(venue, 392, 707, 18, MINT, 122)
            label = t('开始比赛', 'Play match')
        else:
            if s.in_prelim:
                txt = t('玩家直接晋级，模拟附加赛后抽取瑞士轮对阵',
                        'Automatic qualification. Simulate the play-offs to draw league fixtures.')
            elif s.champions and not any(team.human for team in s.teams) and not s.bracket:
                txt = t('玩家止步附加赛，可继续模拟本届欧冠', 'Players eliminated in qualifying. Follow the league stage.')
            elif s.in_bronze:
                txt = t('模拟三四名决赛后进入决赛', 'Simulate the third-place match before the final')
            elif s.in_final:
                txt = t('模拟决赛，决出本届冠军', 'Simulate the final to decide the champion')
            elif not s.bracket:
                txt = t('本轮玩家轮空，模拟其他比赛', 'Bye round  /  Simulate other matches')
            elif any(game.bye and game.a.human for game in s.current):
                txt = t('首轮轮空，已直接晋级下一轮', 'First-round bye  /  You advance automatically')
            else:
                txt = t('玩家已出局，可继续查看晋级和冠军', 'Players eliminated  /  Follow the remaining teams')
            self.text(txt, 389, 689, 24, WHITE, 635)
            label = t('模拟本轮', 'Simulate round')
        self.button(874, 690, 246, 54, label, 'play', YELLOW, 27, True)

    def tooltip(self, rect, entry):
        def describe(team):
            details = []
            if self.s.champions:
                from Functions.ChampionsDraw import CODES, NATIONS
                details.append(t(*NATIONS[CODES[self.s.kits.index(team.kit)]]))
            if self.tab == 'bracket' and team in self.group_places:
                details.append(self.group_places[team])
            if team in self.pot:
                pot = self.pot[team]
                if self.s.champions and team in self.play_in and pot == 4:
                    details.append(t('附加赛晋级 · 第 4 档', 'Qualified · Pot 4'))
                else:
                    details.append(t(f'第 {pot} 档', f'Pot {pot}'))
            if not team.human:
                details.append('CPU' if self.tab == 'bracket' else profile(team))
            if (self.s.champion or self.s.champions) and not team.human:
                details.append(strength(team, self.s))
            if team in self.visible_seeds:
                details.append(t('种子队', 'Seed'))
            if isinstance(entry, Match) and entry.qualifier and team in self.s.playoff_seeds:
                details.append(prelim_name(self.s.mode) + t('上档', ' pot 1'))
            player = ch.characterlist[team.face].display_name if self.s.champions else name(team)
            kit = ch.shirts[team.kit].display_name
            labels = [player] if player == kit else [player, kit]
            if details:
                labels.append(' · '.join(details))
            return '   /   '.join(labels)

        if isinstance(entry, Match):
            m = entry
            teams = (m.a, m.b)
            lines = [describe(p) for p in teams]
            if m.scores:
                if m.forfeited_by:
                    lines.append(score(m.aggregate)+'   '+decider(m))
                else:
                    lines.extend(score_details(m))
                if m is self.s.bronze:
                    other = m.a if m.b == m.winner else m.b
                    lines.append(t('季军  ', '3rd  ')+name(m.winner)+t('     第四名  ', '     4th  ')+name(other))
            lines.extend(venue_details(self.s, m))
        else:
            teams = (entry,)
            lines = [describe(entry)]
        w, h = 520, len(lines)*27+20
        x = min(1022-w, max(28, self.mouse[0]-w//2))
        y = rect.bottom+5 if rect.bottom+h < 636 else rect.top-h-5
        panel(self.scene, (x, y, w, h), GOLD, 12, DARK)
        for i, text in enumerate(lines):
            player = teams[i].human if i < len(teams) else 0
            if player:
                art.player_tag(self.scene, player, (x+32, y+i*27+23), 22)
            offset = 42 if player else 0
            self.text(text, x+(w+offset)//2, y+i*27+23, 21, MINT if i == 2 else WHITE, w-24-offset)
