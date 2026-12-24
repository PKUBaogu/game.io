"""赛事各页共用的画布、图标、选项和点击区域。"""
from functools import lru_cache

import pygame

from Functions import Character as ch, Config, Display, Environment, FieldArt as art, Language, Slider, Tactics
from Functions.FieldArt import GOLD, MINT, NAVY, WHITE, YELLOW, stamp
from Functions import ChampionsTheme as blue
from Functions.Trophies import icon as cup
from Functions.TournamentEngine import STAGED

FAINT = (160, 189, 212)
LINE = (50, 79, 106)
ROW = (19, 44, 70)
HOVER = (37, 74, 101)
DARK = (7, 22, 41)
PLAYER = art.PLAYER_COLORS
PINK = PLAYER[2]


def panel(scene, rect, border=art.RIM, radius=16, fill=NAVY):
    """仅赛事页面使用蓝色面板。普通模式及场上设置沿用原版。"""
    if scene is Page.blue_scene:
        border = {LINE: blue.RIM, GOLD: blue.CYAN, MINT: blue.CYAN,
                  art.RIM: blue.RIM}.get(border, border)
        fill = {NAVY: blue.DEEP, ROW: blue.BLUE, DARK: blue.INK, HOVER: blue.SELECT,
                (15,92,86): (13,92,174)}.get(fill, fill)
        if fill not in (blue.DEEP, blue.INK, blue.BLUE, blue.SELECT) and max(fill)<158:
            fill = art.mix(fill, blue.BLUE, .69)
    art.panel(scene, rect, border, radius, fill)


def t(zh, en):
    return zh if Language.current == 'zh' else en


def prelim_name(mode):
    """瑞士轮出线后的附加赛与其他赛制的资格赛共用同一套晋级规则。"""
    return t('附加赛', 'Play-off') if mode == 'swiss' else t('资格赛', 'Qualifying')


def phase_name(mode):
    return {'cup': t('杯赛', 'Cup'), 'league': t('联赛', 'League'),
            'groups': t('小组赛', 'Groups'), 'league_ko': t('联赛', 'League'),
            'swiss': t('瑞士轮', 'Swiss')}[mode]


def title(mode, *, compact=False):
    label = phase_name(mode)
    if mode == 'groups' or mode in STAGED:
        label += t(' + 淘汰赛', ' + KO' if compact else ' + Knockout')
    return label


def name_heading():
    return t('球队', 'Team') if Config.shirt_names else t('球员', 'Player')


def difficulty_name(value):
    if value is None:
        return t('原版', 'Classic')
    return (t('傻瓜', 'Idiot'), t('非常简单', 'Very easy'), t('简单', 'Easy'), t('中等', 'Medium'),
            t('困难', 'Hard'), t('非常困难', 'Very hard'), t('专家', 'Expert'))[value]


def stage(n):
    return {32: t('1/32 决赛', 'Round of 64'), 16: t('1/16 决赛', 'Round of 32'),
            8: t('1/8 决赛', 'Round of 16'), 4: t('1/4 决赛', 'Quarter-finals'),
            2: t('半决赛', 'Semi-finals'), 1: t('决赛', 'Final')}[n]


def name(team):
    if Config.shirt_names:
        return ch.shirts[team.kit].display_name
    return ch.characterlist[team.face].display_name


def short_name(team):
    if Config.shirt_names:
        return ch.shirts[team.kit].nick
    return ch.characterlist[team.face].display_nick


def profile(team):
    if team.human:
        return f'P{team.human}'
    return 'CPU · ' + t(*Tactics.LABELS[team.style-1])


def keys(human, solo, compact=False):
    solo = solo and Config.single_player_keys
    wad = Config.solo_wad if solo else human == 1
    use_p = Config.solo_p if solo else human == 2
    move, jump = ('A D', 'W') if wad else ('← →', '↑')
    shoot = 'P' if use_p else t('空格', 'Space')
    if compact:
        return f'{move} {jump}  {shoot}'
    return t(f'{move} 移动 · {jump} 跳 · {shoot}射门', f'{move}   {jump}   {shoot}')


def rank_by(h2h):
    return t('胜负关系', 'Head-to-head') if h2h else t('净胜球', 'Goal difference')


@lru_cache(maxsize=4)
def backdrop(bg):
    image = art.stands(bg).copy()
    cover = pygame.Surface(image.get_size(), pygame.SRCALPHA)
    cover.fill((*DARK, 110))
    image.blit(cover, (0, 0))
    return image


class Page:
    blue_scene = None
    europe = False
    can_switch = False

    def __init__(self):
        self.scene = Display.open_page((1050, 750))
        self.hits = []
        self.sliders = {}
        self.drag = None
        self.default = None
        self.wheel = None

    def begin(self):
        self.hits.clear()
        self.sliders.clear()
        self.default = self.wheel = None
        self.mouse = Display.mouse_pos()
        self.blue = self.europe or bool(getattr(getattr(self, 's', None), 'champions', None))
        Page.blue_scene = self.scene if self.blue else None
        self.scene.blit(blue.background() if self.blue else backdrop(Environment.bgnum), (0, 0))

    def text(self, value, x, y, size=24, color=WHITE, width=0):
        if getattr(self,'blue',False):
            color = {GOLD: WHITE, YELLOW: WHITE, FAINT: blue.ICE, MINT: blue.CYAN}.get(color, color)
        art.label(self.scene, value, (x, y), size, color, width)

    def competition_switch(self, champions):
        self.can_switch = True
        for step in (-1,1):
            self.arrow(525+step*203, 43, step, 'competition', 44)
        label = (t('欧洲冠军联赛', 'Champions League') if champions
                 else t('自定义锦标赛', 'Custom tournament'))
        self.text(label, 525, 42, 35, WHITE, 342)

    def logo(self, label, width=300):
        stamp(self.scene, cup(74), 49, 43)
        self.text(label, 79+width//2, 42, 39, GOLD, width)

    def hit(self, rect, action):
        rect = pygame.Rect(rect)
        self.hits.append((rect, action))
        return rect.collidepoint(self.mouse)

    def button(self, x, y, w, h, caption, action, fill=None, font=24, default=False):
        rect = pygame.Rect(0, 0, w, h)
        rect.center = x, y
        over = self.hit(rect, action)
        if default:
            self.default = action
        if getattr(self,'blue',False):
            edge = WHITE if over else blue.CYAN if fill else blue.RIM
            bg = (36,121,247) if over else blue.BRIGHT if fill else blue.BLUE
            panel(self.scene, rect, edge, 10, bg)
            self.text(caption, x, y, font, WHITE, w-16)
        elif fill:
            panel(self.scene, rect, None, 10, WHITE if over else fill)
            self.text(caption, x, y, font, NAVY, w-16)
        else:
            panel(self.scene, rect, MINT if over else LINE, 10, HOVER if over else ROW)
            self.text(caption, x, y, font, WHITE, w-16)
        return rect

    def arrow(self, x, y, step, action, size=38):
        rect = pygame.Rect(0, 0, size, size)
        rect.center = x, y
        hover = action is not None and self.hit(rect, action)
        panel(self.scene, rect, MINT if hover else LINE, 9, HOVER if hover else ROW)
        pygame.draw.lines(self.scene, LINE if action is None else YELLOW if hover else WHITE, False,
                          [(x-4*step, y-7), (x+3*step, y), (x-4*step, y+7)], 3)

    def check(self, rect, label, value, action, *, size=28):
        rect = pygame.Rect(rect)
        over = self.hit(rect, action)
        box = pygame.Rect(0, 0, size, size)
        box.midleft = rect.midleft
        panel(self.scene, box, MINT if value or over else FAINT, 6, HOVER if over else ROW)
        if value:
            x, y = box.center
            u = size//4
            pygame.draw.lines(self.scene, MINT, False, [(x-u, y), (x-2, y+u-1), (x+u+1, y-u)], 3)
        self.text(label, (box.right+rect.right)//2+5, rect.centery, size-3,
                  MINT if value or over else FAINT, rect.width-size-16)

    def slider(self, y, key, value, choices, suffix='', formatter=str):
        """滑轨、左右微调键和滚轮都按同一组离散值选取。"""
        rect = pygame.Rect(540, y-27, 336, 54)
        active = self.drag == key
        index = Slider.index_at(self.drag_x, rect.left, rect.right, len(choices)) if active else choices.index(value)
        self.sliders[key] = rect, choices, index
        hover = rect.inflate(28, 0).collidepoint(self.mouse)
        if abs(self.mouse[1]-y) <= 28:
            self.wheel = key
        inset = 12 if formatter is not str else 0
        self.text(formatter(choices[0]), rect.left+inset, y-13, 19, FAINT, 66)
        self.text(formatter(choices[-1]), rect.right-inset, y-13, 19, FAINT, 66)
        self.text(formatter(choices[index])+suffix, rect.centerx, y-13, 27, GOLD if active else MINT, 228)
        Slider.draw(self.scene, rect.left, rect.right, y+12, index, len(choices), hover, active)
        for step in (-1, 1):
            self.arrow(rect.centerx+step*216, y, step, self._step(key, step), 44)
        return choices[index]

    def _step(self, key, delta):
        _, choices, current = self.sliders[key]
        index = max(0, min(len(choices)-1, current+delta))
        if index != current:
            return key, choices[index]

    def pager(self, x, y, index, pages, action, span=66, size=34, caption=None):
        if pages > 1:
            for step in (-1, 1):
                self.arrow(x+step*span, y, step, (action, step), size)
        self.text(caption or f'{index+1}/{pages}', x, y, 22, WHITE, 2*span-size-4)

    def avatar(self, team, x, y, height, side=0):
        img = ch.characterlist[team.face].sides[side][0]
        stamp(self.scene, ch.portrait(img, (round(height*8/9), height)), x, y)

    def kit(self, team, x, y, size):
        stamp(self.scene, ch.match_kit(ch.shirts[team.kit], size/72, size/72), x, y)

    def get_action(self):
        for event in Display.events():
            if event.type == pygame.QUIT:
                pygame.quit()
                raise SystemExit
            if event.type == pygame.WINDOWFOCUSLOST or self.drag not in self.sliders:
                self.drag = None
            if self.drag:
                if event.type == pygame.MOUSEMOTION:
                    self.drag_x = Display.canvas_pos(event.pos)[0]
                elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                    key, self.drag = self.drag, None
                    rect, choices, _ = self.sliders[key]
                    x = Display.canvas_pos(event.pos)[0]
                    return key, choices[Slider.index_at(x, rect.left, rect.right, len(choices))]
                elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    self.drag = None
                continue
            if event.type == pygame.KEYDOWN and not getattr(event, 'repeat', False):
                if self.can_switch and event.key in (pygame.K_LEFT, pygame.K_RIGHT):
                    return 'competition'
                if event.key == pygame.K_ESCAPE:
                    return 'back'
                if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    return self.default
                if self.wheel == 'slot_page' and event.key in (pygame.K_LEFT, pygame.K_RIGHT):
                    return self.wheel, 1 if event.key == pygame.K_RIGHT else -1
            if event.type == pygame.MOUSEWHEEL and self.wheel:
                if self.wheel in self.sliders:
                    return self._step(self.wheel, event.y)
                return self.wheel, -event.y
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                pos = Display.canvas_pos(event.pos)
                self.drag = next((key for key, (r, _, _) in self.sliders.items()
                                  if r.inflate(28, 0).collidepoint(pos)), None)
                if self.drag:
                    self.drag_x = pos[0]
                    continue
                return next((action for rect, action in reversed(self.hits)
                             if rect.collidepoint(pos)), None)
        return None
