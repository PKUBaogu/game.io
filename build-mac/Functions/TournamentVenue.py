"""锦标赛中立场障碍选择和个人主场预览，不改变普通比赛的场地设置。"""
from functools import lru_cache

import pygame

from Functions import Config, Environment as e, FieldArt as art, Menu, Obstacles
from Functions.Language import tr
from Functions.TournamentUI import (WHITE, FAINT, MINT, LINE, PLAYER, ROW, HOVER, DARK, GOLD, YELLOW,
                                    keys, panel, stamp, t)


@lru_cache(maxsize=8)
def _stadium(bg, opened, zoom, colors=None):
    scene = art.stadium(bg, open_ceiling=opened, colors=colors).copy()
    # 使用模式页的球场倍率，不读取上一局可能被道具修改的球门倍率。
    for side, front, back in ((1, e.g1f, e.g1b), (2, e.g2f, e.g2b)):
        bar = e.goal_posts(zoom)[side-1]
        for layer, image in ((True, front), (False, back)):
            part = pygame.transform.smoothscale_by(image, zoom)
            scene.blit(part, e.goal_position(side, layer, part, bar, e.ground-210*zoom, zoom))
    return pygame.transform.smoothscale(scene, (270, 177))


@lru_cache(maxsize=32)
def _preview(bg, layout, zoom, size=(270, 177), colors=None):
    stadium = _stadium(bg, Obstacles.is_open(layout), zoom, colors)
    image = stadium.copy() if stadium.get_size() == size else pygame.transform.smoothscale(stadium, size)
    # 障碍取自同一份碰撞布局，细亮边能在夜间球场上区分深色挡板。
    layer = Obstacles.scaled_layer(Obstacles.layout(layout), Obstacles.boards(layout),
                                   Obstacles.ceiling_drop(layout), Obstacles.is_open(layout),
                                   (size[0], round(e.ground*size[1]/e.pitch_height)))
    edge = pygame.mask.from_surface(layer).to_surface(setcolor=MINT, unsetcolor=None)
    for pos in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        image.blit(edge, pos)
    image.blit(layer, (0, 0))
    return image


def draw_neutral_controls(page, upper_y, y):
    """混合赛制上下排列，纯中立场赛制并排显示。"""
    if upper_y is None:
        rect = pygame.Rect(92, y-21, 369, 42)
        check = (550, y-20, 392, 40)
    else:
        rect = pygame.Rect(668, upper_y-19, 318, 38)
        check = (676, y-20, 307, 40)
        pygame.draw.line(page.scene, LINE, (648, rect.top+6), (648, y+14))
    over = page.hit(rect, 'neutral_picker')
    panel(page.scene, rect, MINT if over else LINE, 9, HOVER if over else ROW)
    layout = page.neutral_layout
    if page.random_neutral:
        panel(page.scene, (rect.x+6, rect.centery-15, 50, 30), None, 6, DARK)
        page.text('?', rect.x+31, rect.centery, 25, GOLD)
        label = t('中立场地障碍', 'Neutral obstacles')
    else:
        Obstacles.preview(page.scene, (rect.x+6, rect.centery-15, 50, 30), layout)
        label = t('中立场地障碍', 'Neutral obstacles') + f'  {layout:02d}'
    page.text(label, rect.centerx+16, rect.centery, 23, WHITE, rect.width-96)
    x, cy = rect.right-16, rect.centery
    pygame.draw.lines(page.scene, MINT, False, [(x-3, cy-6), (x+3, cy), (x-3, cy+6)], 3)
    page.check(check, t('每场随机障碍', 'Random each match'), page.random_neutral, 'random_neutral')


def draw_neutral(page):
    """全部布局使用与选人页相同的预览，点选后返回赛制页。"""
    page.logo(t('锦标赛', 'Tournament'), 230)
    page.text(t('中立场地障碍', 'Neutral obstacles'), 525, 42, 32, WHITE)
    active = None if page.random_neutral else page.neutral_layout
    current = t('每场随机', 'Random') if active is None else t(f'已选  {active:02d}', f'Selected  {active:02d}')
    page.text(current, 907, 42, 23, MINT, 203)
    for i, name in enumerate(Obstacles.NAMES):
        rect = pygame.Rect(32+249*(i%4), 83+143*(i//4), 239, 136)
        over = page.hit(rect, ('neutral_layout', i))
        selected = i == active
        accent = GOLD if over else MINT if selected else LINE
        panel(page.scene, rect, accent, 11, HOVER if over else ROW)
        stamp(page.scene, _preview(e.bgnum, i, Config.pitch_zoom(), (162, 106)), rect.centerx, rect.y+58)
        page.text(f'{i:02d}', rect.x+21, rect.y+20, 18, accent if selected or over else FAINT)
        page.text(tr(name), rect.centerx, rect.y+122, 20, accent if selected or over else WHITE, 219)
        if selected:
            x, y = rect.right-21, rect.y+20
            pygame.draw.circle(page.scene, MINT, (x, y), 11)
            pygame.draw.lines(page.scene, DARK, False, [(x-5, y), (x-1, y+5), (x+6, y-5)], 3)
    page.button(114, 695, 162, 54, t('返回', 'Back'), 'neutral_picker', YELLOW, 25, True)
    page.text(t('点选固定障碍会关闭每场随机。', 'Picking a layout turns off random selection.'),
              454, 695, 22, FAINT, 478)
    page.check((723, 672, 290, 46), t('每场随机障碍', 'Random each match'), page.random_neutral, 'random_neutral')


def draw_venue(page, player, shirt, cpu_hint):
    side = page.side+1
    theme = PLAYER[side]
    bg, layout = page.venues[page.side]
    scene = page.scene
    figure = pygame.Surface((176, 228), pygame.SRCALPHA)
    Menu.lineup_player(figure, side, 88, 217, player, shirt)
    stamp(scene, pygame.transform.smoothscale(figure, (108, 140)), 105, 240)
    primary, secondary = (shirt, player) if Config.shirt_names else (player, shirt)
    page.text(primary.display_name, 244, 197, 28, WHITE, 175)
    page.text(secondary.display_name, 244, 234, 23, theme, 175)
    page.text(keys(side, page.players == 1, compact=True), 244, 269 if cpu_hint else 278, 20, FAINT, 179)
    if cpu_hint:
        page.text('CPU  '+keys(side, True, compact=True), 244, 294, 17, MINT, 179)
    pygame.draw.line(scene, LINE, (54, 317), (336, 317))
    page.text(tr('P{} home', side), 195, 337, 23, theme, 272)
    colors = primary.colors if page.home_advantage else None
    stamp(scene, _preview(bg, layout, Config.pitch_zoom(), colors=colors), 195, 444)
    pygame.draw.rect(scene, LINE, (59, 355, 272, 179), 2, border_radius=3)
    rows = (('stadium', 558, tr('Stadium'), tr('Day {}' if bg%2 else 'Night {}', (bg+1)//2)),
            ('layout', 606, tr('Obstacles')+f'  {layout}/{len(Obstacles.NAMES)-1}', tr(Obstacles.NAMES[layout])))
    for key, y, label, value in rows:
        for step in (-1, 1):
            page.arrow(195+119*step, y, step, (key, step), 38)
        page.text(label, 195, y-11, 16, FAINT, 193)
        page.text(value, 195, y+9, 21, MINT, 193)
    if page.mouse[0] < 360:
        page.wheel = ('layout' if page.mouse[1] >= 582 else 'stadium') if page.mouse[1] >= 317 else None
