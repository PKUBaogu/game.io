# -*- coding: utf-8 -*-
"""
Created on Fri Mar 31 20:47:54 2023

@author: YuQirui
"""

import sys
import platform
from functools import lru_cache
import pygame
from Functions import Language
from Functions.Language import tr
from Functions import Display as display
from pygame.locals import *
from Functions import Character as ch
from Functions import Color
from Functions import Button as u
from Functions import Environment as e
from Functions import Config as f
from Functions import FieldArt as art
from Functions import PlayerArt
from Functions import Items as it
from Functions.Items import ITEM_GROUPS as _ITEM_GROUPS
from Functions import Tactics, Trophies, WorldStars


def _group_labels(kind):
    if kind:
        return (("国家队", "俱乐部", "自定义球衣") if Language.current == "zh"
                else ("National", "Clubs", "Custom kits"))
    return ("自定义球员", "世界球星") if Language.current == "zh" else ("Customs", "World Stars")


def _outfits(category):
    return [kit for kit in ch.shirts if kit.category == category]


def _group_tab(scene, rect, label, selected, hover, size):
    color = (92, 239, 187) if selected else art.WHITE if hover else (28, 57, 89)
    pygame.draw.rect(scene, color, rect, border_radius=9)
    art.label(scene, label, rect.center, size, (10, 29, 51) if selected or hover else art.WHITE, rect.w-10)


class QuickPick:
    """两方共用的悬停选人窗，头像与衣服单独翻页。"""
    def __init__(self):
        self.side = None
        self.candidate = None
        self.since = self.leave = 0
        self.targets = [pygame.Rect(x-63, 367, 126, 222) for x in (205, 845)]
        self.panel = pygame.Rect(0, 10, 476, 353)
        # 菜单内名单固定。筛选与分页使用视图下标，交给对战的仍是总名单下标。
        players = {player.key: i for i, player in enumerate(ch.characterlist)}
        self.groups = (
            [[players[player.key] for player in group] for group in (ch.personal_players(), WorldStars.players())],
            [[i for i, item in enumerate(ch.shirts) if item.category == group] for group in range(3)],
        )
        self.group = [0, 0]
        self.pages = [0, 0]
        self.tabs = []
        self.tiles = []
        self.arrows = []
        self.thumbs = {}

    def update(self, pos, players, shirts):
        now = pygame.time.get_ticks()
        side = next((i for i, r in enumerate(self.targets) if r.collidepoint(pos)), None)
        if side != self.candidate:
            self.candidate, self.since = side, now
        if side is not None and now-self.since >= 140 and side != self.side:
            self.side = side
            # 完整覆盖该方的控制方式箭头，避免半个按钮露在选人窗外。
            self.panel.x = 34 if side == 0 else e.pitch_width - 34 - self.panel.width
            for kind, (index, count) in enumerate(((players[side], 12), (shirts[side], 6))):
                for number, group in enumerate(self.groups[kind]):
                    if index in group:
                        self.group[kind] = number
                        self.pages[kind] = group.index(index) // count
                        break
        if self.side is None:
            return
        if self.panel.inflate(8, 18).collidepoint(pos) or side == self.side:
            self.leave = now + 180
        elif now >= self.leave:
            self.side = None

    def layout(self):
        self.tabs.clear()
        self.tiles.clear()
        self.arrows.clear()
        if self.side is None:
            return
        x, y = self.panel.topleft
        for kind, (count, top) in enumerate(((12, 82), (6, 260))):
            items = self.groups[kind][self.group[kind]]
            width = 312 // len(self.groups[kind])
            for number, label in enumerate(_group_labels(kind)):
                rect = pygame.Rect(x+15+number*width, y+top-38, width-6, 32)
                self.tabs.append((rect, kind, number, label))
            pages = (len(items)+count-1)//count
            if pages > 1:
                for step in (-1, 1):
                    arrow = pygame.Rect(x+399+step*48-20, y+top-37, 40, 34)
                    self.arrows.append((arrow, kind, step))
            base = self.pages[kind]*count
            for slot in range(min(count, len(items)-base)):
                tile = pygame.Rect(x+15+75*(slot%6), y+top+70*(slot//6), 70, 65)
                self.tiles.append((tile, kind, items[base+slot]))

    def flip(self, kind, direction):
        n = len(self.groups[kind][self.group[kind]])
        if not n:
            return
        count = 6 if kind else 12
        self.pages[kind] = (self.pages[kind]+direction) % ((n+count-1)//count)
        self.layout()

    def event(self, event):
        if self.side is None:
            return None
        if event.type == pygame.WINDOWFOCUSLOST or (event.type == KEYDOWN and event.key == K_ESCAPE):
            self.side = None
            self.since = pygame.time.get_ticks()
            return ()
        if event.type == MOUSEWHEEL and self.panel.collidepoint(display.mouse_pos()):
            self.flip(int(display.mouse_pos()[1] >= self.panel.y+220), -event.y)
            return ()
        if event.type != MOUSEBUTTONDOWN or event.button != 1:
            return None
        pos = display.canvas_pos(event.pos)
        if not self.panel.collidepoint(pos):
            return None
        for rect, kind, number, _ in self.tabs:
            if rect.collidepoint(pos):
                if self.group[kind] != number:
                    self.group[kind] = number
                    self.pages[kind] = 0
                    self.layout()
                return ()
        for rect, kind, step in self.arrows:
            if rect.collidepoint(pos):
                self.flip(kind, step)
                return ()
        for rect, kind, index in self.tiles:
            if rect.collidepoint(pos):
                return (self.side, kind, index)
        return ()

    def draw(self, pitch, players, shirts):
        if self.side is None:
            return
        pos = display.mouse_pos()
        x, y = self.panel.topleft
        mint, gold, white = (92,239,187), (255,217,73), (245,250,255)
        pygame.draw.rect(pitch, (10,29,51), self.panel, border_radius=18)
        pygame.draw.rect(pitch, mint, self.panel, 2, border_radius=18)
        cx = self.targets[self.side].centerx
        pygame.draw.polygon(pitch, mint, [(cx-10,self.panel.bottom-1),
                            (cx+10,self.panel.bottom-1),(cx,self.panel.bottom+9)])
        title = tr("Player 1" if self.side == 0 else "Player 2")
        u.context(f.font, 24, title, mint, True, x+80-525, y+10, pitch, max_width=132)
        hint = tr("Quick pick")
        for tile, kind, index in self.tiles:
            entry = (ch.shirts if kind else ch.characterlist)[index]
            selected = (shirts if kind else players)[self.side] == index
            hover = tile.collidepoint(pos)
            if hover:
                hint = entry.display_name
            bg = (244,247,252) if hover else (198,244,231) if selected else (206,220,237)
            pygame.draw.rect(pitch, bg, tile, border_radius=11)
            key = (kind, index, self.side)
            if key not in self.thumbs:
                img = entry.image if kind else entry.sides[self.side][0]
                factor = min(58/img.get_width(), 57/img.get_height())
                self.thumbs[key] = (pygame.transform.smoothscale_by(img, factor) if kind else
                                    ch.portrait(img, (round(img.get_width()*factor), round(img.get_height()*factor))))
            image = self.thumbs[key]
            pitch.blit(image, image.get_rect(center=tile.center))
            if selected or hover:
                pygame.draw.rect(pitch, gold if hover else mint, tile, 3, border_radius=11)
            if selected:
                pygame.draw.circle(pitch, (0,115,80), (tile.right-10,tile.bottom-10), 8)
                pygame.draw.lines(pitch, white, False, [(tile.right-14,tile.bottom-10),
                                  (tile.right-11,tile.bottom-7),(tile.right-6,tile.bottom-13)], 2)
        u.context(f.font, 23, hint, gold, True, x+315-525, y+10, pitch, max_width=270)
        for rect, kind, number, label in self.tabs:
            _group_tab(pitch, rect, label, self.group[kind] == number, rect.collidepoint(pos), 19)
        for kind, (offset, count) in enumerate(((49, 12), (227, 6))):
            n = len(self.groups[kind][self.group[kind]])
            page = f"{self.pages[kind]+1}/{(n+count-1)//count}" if n else "0/0"
            u.context(f.font, 20, page, mint, True, x+399-525, y+offset, pitch, max_width=58)
        for rect, kind, step in self.arrows:
            ax, ay = rect.center
            pygame.draw.lines(pitch, gold if rect.collidepoint(pos) else white, False,
                              [(ax-step*4,ay-7),(ax+step*4,ay),(ax-step*4,ay+7)], 3)


#初始化游戏界面
@lru_cache(maxsize=16)
def _figure_part(image, scale=1.5):
    return pygame.transform.smoothscale_by(image, scale)


def lineup_player(scene, side, x, ground, player, outfit):
    """绘制主页选人区的静态球员和球衣。"""
    theme = art.accent(player.col)
    shadow = (x-70, ground-7, 140, 15)
    pygame.draw.ellipse(scene, art.NAVY, shadow)
    pygame.draw.ellipse(scene, theme, shadow, 2)
    head = ch.portrait(player.sides[side-1][0], (120,135))
    kit = _figure_part(outfit.preview, .75) if outfit.preview is not None else _figure_part(outfit.image)
    PlayerArt.neck(scene, head, kit, (x, ground-42), 100)
    for scaled, y in ((head,ground-142), (kit,ground-42)):
        scene.blit(scaled, (x-scaled.get_width()/2, y-scaled.get_height()/2))


def Menu():
    pygame.init()
    pygame.font.init()
    pitch = display.open_page((e.pitch_width, e.pitch_height))
    
    p1num = ch.p1num
    p2num = ch.p2num
    bgnum = e.bgnum
    shirtnum1 = ch.shirtnum1
    shirtnum2 = ch.shirtnum2
    charac = ch.characterlist
    picker = QuickPick()
    arrow_held = False
    pygame.display.set_caption(Language.caption(tr("Menu")))
    
    def init():
        e.bgnum = bgnum
        ch.select_lineup((p1num, p2num), (shirtnum1, shirtnum2))

    # 用四倍分辨率绘制圆头图标，缩小后边缘更平滑。
    def corner_icon(label):
        image = pygame.Surface((144, 144), pygame.SRCALPHA)
        if label == "EXIT":
            paths = [[(8, 8), (28, 28)], [(28, 8), (8, 28)]]
            color = (255, 48, 45)
        else:
            paths = [[(10, 11), (11, 8), (14, 6), (18, 5), (22, 6), (25, 8),
                      (26, 11), (25, 14), (22, 17), (19, 19), (18, 21), (18, 22)]]
            color = (255, 220, 0)
        for ink, radius in [((46, 29, 15), 16), (color, 11)]:
            for path in paths:
                points = [(4*x, 4*y) for x, y in path]
                pygame.draw.lines(image, ink, False, points, 2*radius)
                for point in points:
                    pygame.draw.circle(image, ink, point, radius)
            if label == "HELP":
                pygame.draw.circle(image, ink, (72, 120), radius)
        return pygame.transform.smoothscale(image, (36, 36))

    icons = {name: corner_icon(name) for name in ("EXIT", "HELP")}
    corner_font = u.GameFont(f.font, 42)
    translate = u.language_icon()
    day_icon = u.day_night_icon()
    toggle_font = u.GameFont(f.font, 30)
    scenes = [pygame.Rect(80+16*i,116,16,16) for i in range(e.bgtotal)]

    def toggle_button(icon, label, y):
        icon_rect = icon.get_rect(center=(50, y))
        text_rect = pygame.Rect((0, 0), toggle_font.size(label))
        text_rect.midleft = (83, y)
        hit = icon_rect.union(text_rect).inflate(18, 10)
        hover = hit.collidepoint(display.mouse_pos())
        pygame.draw.circle(pitch, (33, 77, 130) if hover else (14, 34, 59), (50, y), 22)
        pitch.blit(icon, icon_rect)
        color = art.YELLOW if hover else art.WHITE
        pitch.blit(u.outlined(toggle_font, label, color), text_rect)
        return hit

    def corner_button(label, y):
        # 和左上角按钮保持 28 像素外边距，图标按最长标签对齐。
        edge = e.pitch_width - 28
        width = max(corner_font.size(tr(key))[0] for key in icons)
        icon_rect = icons[label].get_rect(center=(edge-width-31, y))
        text_rect = pygame.Rect((0, 0), corner_font.size(tr(label)))
        text_rect.midright = (edge, y)
        hit = icon_rect.union(text_rect).inflate(16, 6)
        color = art.YELLOW if hit.collidepoint(display.mouse_pos()) else art.WHITE
        pitch.blit(icons[label], icon_rect)
        pitch.blit(u.outlined(corner_font, tr(label), color), text_rect)
        return hit

    def selector(cx, y, direction):
        rect = pygame.Rect(0,0,54,46)
        rect.center = cx, y
        hover = rect.collidepoint(mouse)
        art.panel(pitch,rect,art.MINT if hover else art.RIM,12)
        pygame.draw.lines(pitch,art.YELLOW if hover else art.WHITE,False,
                          [(cx-5*direction,y-10),(cx+5*direction,y),(cx-5*direction,y+10)],5)
        return rect

    while True:
        mouse = display.mouse_pos()
        pitch.blit(art.stands(bgnum),(0,0))
        # 奖杯和切换箭头在版本牌与首个按钮之间居中。
        trophy_y = 354
        art.stamp(pitch, Trophies.cup(212), 525, trophy_y)
        trophy_arrows = []
        for step in (-1, 1):
            cx = 525 + 106*step
            rect = pygame.Rect(cx-22, trophy_y-22, 44, 44)
            trophy_arrows.append((rect, step))
            over = rect.collidepoint(mouse)
            pygame.draw.circle(pitch, art.NAVY, rect.center, 20)
            pygame.draw.circle(pitch, art.MINT if over else art.RIM, rect.center, 20, 2)
            pygame.draw.lines(pitch, art.YELLOW if over else art.WHITE, False,
                              [(cx-3*step,trophy_y-8),(cx+4*step,trophy_y),(cx-3*step,trophy_y+8)], 4)
        art.label(pitch,tr("A DJ YuQirui Product"),(525,61),29,art.WHITE,423)
        u.context(f.font,74,tr("Big Head Football"),art.YELLOW,True,0,113,pitch,
                  max_width=755,outline=True)
        for x in (381,592):
            pygame.draw.line(pitch,art.YELLOW,(x,219),(x+77,219),3)
        art.panel(pitch,(461,197,128,44),None,12)
        art.label(pitch,tr("V7.2"),(525,219),30,art.WHITE,116)

        language_button = toggle_button(translate, tr("Language"), 46)
        freshbg = toggle_button(day_icon, tr("Day / Night"), 100)
        for i, rect in enumerate(scenes,1):
            ink = art.GOLD if i==bgnum else art.MINT if rect.collidepoint(mouse) else art.RIM
            pygame.draw.circle(pitch,ink,rect.center,5 if i==bgnum else 3)
        p1, p2 = charac[p1num], charac[p2num]
        shirt1, shirt2 = ch.shirts[shirtnum1], ch.shirts[shirtnum2]
        controller_arrows = []
        for side, cx, face, outfit in ((1,205,p1,shirt1),(2,845,p2,shirt2)):
            player = ch.identity(face, outfit)
            theme = art.accent(player.col)
            art.stamp(pitch,art.spotlight(player.col),cx,474)
            for step in (-1, 1):
                controller_arrows.append((selector(cx+137*step,327,step), side-1, step))
            art.panel(pitch,(cx-102,300,204,54),theme,15,art.mix(art.NAVY,player.col,0.21))
            controller = f.controllers[side-1]
            if controller:
                chinese = Language.current == "zh"
                tactic = Tactics.LABELS[controller-1][0 if chinese else 1]
                art.panel(pitch,(cx-91,310,60,34),None,9,theme)
                art.label(pitch,"电脑" if chinese else "CPU",(cx-61,327),24,art.NAVY,52)
                art.label(pitch,tactic,(cx+34,327),31 if chinese else 27,art.WHITE,113)
            else:
                art.label(pitch,tr("Player 1" if side==1 else "Player 2"),(cx,327),31,theme,184)
            lineup_player(pitch,side,cx,582,player,outfit)
            art.panel(pitch,(cx-164,603,328,99),theme,17,art.mix(art.NAVY,player.col,0.13))
            art.color_bar(pitch, (cx-148,620,7,34), player.colors)
            art.label(pitch,player.display_name,(cx,634),38,art.WHITE,265)
            other = face if f.shirt_names else outfit
            art.label(pitch,other.display_name,(cx,676),23,theme,300)
        left1,right1 = selector(105,430,-1),selector(305,430,1)
        left2,right2 = selector(745,430,-1),selector(945,430,1)
        left3,right3 = selector(105,520,-1),selector(305,520,1)
        left4,right4 = selector(745,520,-1),selector(945,520,1)
        # 各按钮间距 8 像素，设置按钮底边与两侧名牌对齐。
        single = art.button(pitch,(525,496),(246,60),tr("Single game"),40,mouse)
        tournament = art.button(pitch,(525,564),(246,60),tr("Tournament"),40,mouse)
        customs = art.button(pitch,(525,625),(246,46),tr("CUSTOMS"),34,mouse,art.MINT)
        settings = art.button(pitch,(525,679),(246,46),tr("SETTINGS"),34,mouse,art.MINT)
        exitbutton = corner_button("EXIT", 46)
        helpbutton = corner_button("HELP", 100)

        picker.update(display.mouse_pos(), (p1num,p2num), (shirtnum1,shirtnum2))
        picker.layout()
        for event in display.events():
            # 一次按压只切换一格。松开时即使光标已经移出箭头，也允许下一次点击。
            if event.type == pygame.WINDOWFOCUSLOST or (event.type == MOUSEBUTTONUP and event.button == 1):
                arrow_held = False
            elif arrow_held and event.type == MOUSEBUTTONDOWN and event.button == 1:
                continue
            selection = picker.event(event)
            if selection is not None:
                if selection:
                    side, kind, index = selection
                    if kind:
                        if side == 0:
                            shirtnum1 = index
                        else:
                            shirtnum2 = index
                    elif side == 0:
                        p1num = index
                    else:
                        p2num = index
                    init()
                continue
            if event.type == QUIT:
                pygame.quit()
                sys.exit()
            if event.type == KEYDOWN and event.key in (K_LEFT, K_RIGHT) and not getattr(event, 'repeat', False):
                Trophies.cycle(1 if event.key == K_RIGHT else -1)
                continue
            if event.type != MOUSEBUTTONDOWN or event.button != 1:
                continue
            pos = display.canvas_pos(event.pos)
            change = next((step for rect, step in trophy_arrows if rect.collidepoint(pos)), None)
            if change:
                Trophies.cycle(change)
                arrow_held = True
                continue
            hit = next(((index,step) for rect,index,step in controller_arrows if rect.collidepoint(pos)), None)
            if hit:
                index, step = hit
                f.controllers[index] = (f.controllers[index] + step) % (1 + len(Tactics.LABELS))
                arrow_held = True
                continue
            if exitbutton.collidepoint(pos):
                pygame.quit()
                sys.exit()
            if language_button.collidepoint(pos):
                Language.toggle()
                pygame.display.set_caption(Language.caption(tr("Menu")))
            elif left1.collidepoint(pos) or right1.collidepoint(pos):
                arrow_held = True
                p1num = (p1num + (1 if right1.collidepoint(pos) else -1)) % len(charac)
            elif left2.collidepoint(pos) or right2.collidepoint(pos):
                arrow_held = True
                p2num = (p2num + (1 if right2.collidepoint(pos) else -1)) % len(charac)
            elif left3.collidepoint(pos) or right3.collidepoint(pos):
                arrow_held = True
                shirtnum1 = (shirtnum1 + (1 if right3.collidepoint(pos) else -1)) % len(ch.shirts)
            elif left4.collidepoint(pos) or right4.collidepoint(pos):
                arrow_held = True
                shirtnum2 = (shirtnum2 + (1 if right4.collidepoint(pos) else -1)) % len(ch.shirts)
            elif (index := next((i for i,r in enumerate(scenes,1) if r.collidepoint(pos)),None)):
                bgnum = index
            elif freshbg.collidepoint(pos):
                bgnum = bgnum % e.bgtotal + 1
            else:
                for rect, page in ((single, "Mode"), (tournament, "Tournament"), (customs, "Customs"),
                                   (settings, "Config"), (helpbutton, "Help")):
                    if rect.collidepoint(pos):
                        init()
                        return page

        picker.draw(pitch, (p1num,p2num), (shirtnum1,shirtnum2))
        display.present()

PAGE_SIZE = 15
OUTFITS_PER_PAGE = 12


def _collection_board(title, title_size=58, tabs=False, world=False, wardrobe=False):
    if world:
        from Functions.ChampionsTheme import background
        board = background().copy()
    else:
        board = e.background(e.bgnum).convert()
        shade = pygame.Surface(board.get_size(), pygame.SRCALPHA)
        shade.fill((6, 19, 40, 115))
        board.blit(shade, (0, 0))
    gold = Color.Yellow()
    if tabs:
        art.label(board, title, (415, 39), 49, gold, 305)
    elif wardrobe:
        art.label(board, title, (505, 39), title_size, gold, 290)
        for x in (274, 661):
            pygame.draw.line(board, gold, (x, 39), (x + 74, 39), 3)
    else:
        u.context(f.font, title_size, title, gold, True, 0, 4+(58-title_size)//2, board)
        for x in (274, 686):
            pygame.draw.line(board, gold, (x, 39), (x + 90, 39), 3)

    return board


def _card(size):
    tile = pygame.Surface(size, pygame.SRCALPHA)
    pygame.draw.rect(tile, (11, 30, 54, 214), tile.get_rect(), border_radius=16)
    pygame.draw.rect(tile, (255, 255, 255, 85), tile.get_rect(), 2, border_radius=16)
    return tile


def _roster_board(page, wardrobe=False, world=False, category=ch.Wardrobe.CLUB, items=None):
    title_size = 52 if wardrobe and Language.current == "en" else 58
    title = tr("Wardrobe") if wardrobe else _group_labels(0)[world]
    board = _collection_board(title, title_size, tabs=not wardrobe, world=world, wardrobe=wardrobe)
    gold = Color.Yellow()
    tile = _card((218, 160) if wardrobe else (172, 160))
    if items is None:
        items = _outfits(category) if wardrobe else WorldStars.players() if world else ch.personal_players()
    if wardrobe:
        per_page, columns = OUTFITS_PER_PAGE, 4
        kit_center = (106, 62)
        pygame.draw.circle(tile, (221, 232, 242), kit_center, 53)
        pygame.draw.circle(tile, (255, 255, 255), kit_center, 53, 2)
    else:
        per_page, columns = PAGE_SIZE, 5
        pygame.draw.circle(tile, (240, 246, 248), (86, 59), 47)
    cards = []
    start = page * per_page
    for index, player in enumerate(items[start:start+per_page], start):
        row, col = divmod(index - start, columns)
        x, y = 67 + col * (233 if wardrobe else 186), 117 + row * 174
        cards.append((tile.get_rect(topleft=(x, y)), player))
        board.blit(tile, (x, y))
        number = u.GameFont(f.font, 20).render(f"{index+1:02}", True, gold)
        board.blit(number, (x + 11, y + 6))
        if wardrobe:
            image = player.preview or player.image
            factor = min(100 / image.get_width(), 86 / image.get_height())
            preview = pygame.transform.smoothscale(image, (max(1, round(image.get_width()*factor)),
                                                            max(1, round(image.get_height()*factor))))
            board.blit(preview, preview.get_rect(center=kit_center).move(x,y))
            art.label(board, player.nick, (x+188,y+54), 19, art.WHITE, 44)
            for j, color in enumerate(player.colors):
                center = x+178+j*20, y+78
                pygame.draw.circle(board, art.ICE, center, 9)
                pygame.draw.circle(board, color, center, 7)
            art.label(board, player.display_name, (x+109,y+134), 25, art.WHITE, 196)
            continue
        pygame.draw.circle(board, player.col, (x+86, y+59), 48, 4)
        head = ch.portrait(player.sides[0][0], (72, 81))
        board.blit(head, head.get_rect(center=(x + 86, y + 59)))
        # 姓名直接叠在卡片上。深色字在笔画边缘加浅色投影，保留球员选定的原色。
        font = u.GameFont(f.font, 29)
        name = font.render(player.display_name, True, player.col)
        if sum(c*w for c,w in zip(player.col, (0.299, 0.587, 0.114))) < 130:
            shadow = font.render(player.display_name, True, Color.White())
            shadow.set_alpha(196)
            text = pygame.Surface((name.get_width()+4, name.get_height()+4),pygame.SRCALPHA)
            for offset in ((1,2),(2,1),(3,2),(2,3),(3,3)):
                text.blit(shadow,offset)
            text.blit(name,(2,2))
            name = text
        if name.get_width() > 156:
            name = pygame.transform.smoothscale(name, (156, round(name.get_height()*156/name.get_width())))
        board.blit(name, name.get_rect(center=(x + 86, y + 130)))

    return board, cards


def _collection_button(pitch, pos, rect, text, color, size, enabled=True):
    hover = rect.collidepoint(pos)
    bg = (61, 78, 93) if not enabled else (Color.White() if hover else color)
    pygame.draw.rect(pitch, bg, rect, border_radius=14)
    ink = (11, 30, 54) if enabled else (176, 188, 198)
    label = u.GameFont(f.font, size).render(text, True, ink)
    if label.get_width() > rect.width-14:
        factor = (rect.width-14)/label.get_width()
        label = pygame.transform.smoothscale(label, (rect.width-14, round(label.get_height()*factor)))
    pitch.blit(label, label.get_rect(center=rect.center))


def Customs():
    from Functions import Storage
    with Storage.player_changes(ch.CUSTOM) as history:
        return _collection(False, history)


def Wardrobe():
    return _collection(True)


def _collection(wardrobe, history=None, *, world=False, preview=None):
    from Functions.PlayerEditor import edit_player, edit_outfit
    category = ch.Wardrobe.CLUB
    if wardrobe:
        per_page, edit_item = OUTFITS_PER_PAGE, edit_outfit
    else:
        per_page, edit_item = PAGE_SIZE, edit_player
        # 球员对象不可变。保留进入时的顺序和两位玩家的选择即可恢复所有头像。
        initial = ch.characterlist.copy()
        lineup = ch.p1num, ch.p2num
    pitch = preview[0] if preview else display.open_page((e.pitch_width, e.pitch_height))
    page, board, cards, items = 0, None, [], []
    back = pygame.Rect(435, 659, 180, 62)
    undo = pygame.Rect(325, 659, 145, 62)
    if not wardrobe:
        back.x = 490
    add = pygame.Rect(721, 659, 262, 62)
    prev = pygame.Rect(67, 659, 64, 62)
    nxt = pygame.Rect(242, 659, 64, 62)
    switch = pygame.Rect(67, 16, 184, 51)
    stars = pygame.Rect(578, 16, 170, 51)
    az = pygame.Rect(760, 16, 85, 51)
    sort = pygame.Rect(857, 16, 126, 51)
    tabs = [pygame.Rect(67 + i*153, 76, 145, 33) for i in range(3)] if wardrobe else []
    earlier = pygame.Rect(693, 659, 140, 62)
    later = pygame.Rect(843, 659, 140, 62)
    mint, gold = (92, 239, 187), Color.Yellow()
    clock = pygame.time.Clock()
    sorting = False
    selected = None
    focus = None
    columns = 4 if wardrobe else 5
    steps = {K_LEFT: -1, K_RIGHT: 1, K_UP: -columns, K_DOWN: columns}
    anchor = ghost = None
    error_until = 0
    undo_notice = 0
    undo_failed = False

    def show_page(number):
        nonlocal page, board, cards, items, focus
        focus = None
        items = _outfits(category) if wardrobe else WorldStars.players() if world else ch.personal_players()
        page = max(0, min(number, (len(items) - 1) // per_page))
        board, cards = _roster_board(page, wardrobe, world, category, items)
        if not preview:
            pygame.display.set_caption(Language.caption(tr("Wardrobe") if wardrobe else _group_labels(0)[world]))

    def move(target):
        nonlocal selected, error_until
        if selected is None or not 0 <= target < len(items):
            return
        try:
            if wardrobe:
                ch.move_outfit(ch.shirts.index(items[selected]), ch.shirts.index(items[target]))
            elif world:
                WorldStars.move(selected, target)
            else:
                ch.move_player(selected, target)
        except OSError:
            error_until = pygame.time.get_ticks() + 3500
        else:
            selected = target
            error_until = 0
        show_page(selected // per_page)

    def button(rect, text, color, size, enabled=True):
        _collection_button(pitch, pos, rect, text, color, size, enabled)

    def hit(point):
        return next((i for i, (rect, _) in enumerate(cards, page * per_page)
                     if rect.collidepoint(point)), None)

    def cancel_drag():
        nonlocal anchor, ghost
        anchor = ghost = None

    show_page(preview[1]//per_page if preview else 0)
    while True:
        last = max(0, (len(items)-1) // per_page)
        pitch.blit(board, (0, 0))
        pos = preview[2] if preview else display.mouse_pos()
        now = pygame.time.get_ticks()
        error = now < error_until
        can_undo = history is not None and history.changed
        if now < undo_notice:
            error = undo_failed
            hint = tr("Could not undo. Check the player files and folder permissions." if error else
                      "All changes undone.")
        elif error:
            hint = tr("Order not saved. Check folder permissions and disk space.")
        elif can_undo and undo.collidepoint(pos) and anchor is None:
            hint = tr("Restore the players and lineup from when you opened Customs.")
        elif az.collidepoint(pos) and ghost is None:
            hint = tr("Alphabet order")
        elif ghost is not None:
            hint = tr("Drop on a card. Scroll to change pages. Esc cancels.")
        elif sorting:
            hint = tr("Drag or use Earlier / Later. Order saves automatically.")
        elif wardrobe:
            hint = ("点击球衣编辑，A-Z 按英文名排序" if Language.current == "zh"
                    else "Click to edit. A-Z sorts by English name.")
        else:
            hint = tr("Click a card to edit. Choose Reorder to drag players.")
        for i, rect in enumerate(tabs):
            _group_tab(pitch, rect, _group_labels(1)[i], category == i, rect.collidepoint(pos), 21)
        u.context(f.font, 22, hint, (255, 145, 129) if error else Color.White(), True,
                  235 if wardrobe else 0, 79, pitch, max_width=445 if wardrobe else 916, outline=True)
        if not items:
            art.label(pitch, "该分类暂无球衣" if Language.current == "zh" else "No kits in this category",
                      (525, 375), 30, art.WHITE, 720)
        for i, (rect, player) in enumerate(cards, page * per_page):
            hover = rect.collidepoint(pos) if focus is None else focus == i
            if sorting and i == selected:
                pygame.draw.rect(pitch, mint, rect.inflate(4, 4), 4, border_radius=17)
            if hover and (not sorting or i != selected):
                pygame.draw.rect(pitch, gold if sorting else mint, rect.inflate(4, 4), 3, border_radius=17)
            x, y = rect.right - 20, rect.top + 20
            if sorting:
                for dx in (-4, 4):
                    for dy in (-7, 0, 7):
                        pygame.draw.circle(pitch, mint if i == selected else (196,213,226), (x+dx, y+dy), 2)
            elif hover:
                pygame.draw.circle(pitch, mint, (x, y), 13)
                pygame.draw.line(pitch, (11, 30, 54), (x-4, y+4), (x+5, y-5), 5)
                pygame.draw.polygon(pitch, (11, 30, 54), [(x-7, y+7), (x-6, y+3), (x-3, y+6)])
        button(switch, tr("CUSTOMS" if wardrobe else "Wardrobe"), (203, 226, 249), 25)
        if not wardrobe:
            art.panel(pitch, stars, art.WHITE if stars.collidepoint(pos) else (115, 184, 255),
                      13, (29, 89, 237) if stars.collidepoint(pos) else (23, 61, 173))
            art.label(pitch, _group_labels(0)[not world], stars.center, 25, art.WHITE, stars.width-18)
        button(az, "A-Z", mint, 26, len(items)>1)
        button(sort, tr("Done") if sorting else tr("Reorder"), mint if sorting else gold, 26)
        if not wardrobe:
            button(undo, tr("Undo all"), (203, 226, 249), 25, can_undo)
        button(back, tr("Menu"), gold, 40)
        if sorting:
            button(earlier, tr("Earlier"), mint, 26, selected is not None and selected > 0)
            button(later, tr("Later"), mint, 26, selected is not None and selected+1 < len(items))
        else:
            button(add, tr("+ ADD OUTFIT" if wardrobe else "+ ADD PLAYER"), mint, 30)
        if last:
            if page:
                button(prev, "<", gold, 38)
            if page < last:
                button(nxt, ">", gold, 38)
            u.context(f.font, 28, f"{page+1}/{last+1}", Color.White(), True, -339, 672, pitch)
        if ghost is not None:
            dest = ghost.get_rect(center=(pos[0], pos[1]-18))
            pitch.blit(ghost, dest)
            pygame.draw.rect(pitch, mint, dest, 2, border_radius=12)

        if preview:
            return cards

        for event in display.events():
            if event.type == QUIT:
                pygame.quit()
                sys.exit()
            if event.type == pygame.WINDOWFOCUSLOST:
                cancel_drag()
            if event.type == KEYDOWN and event.key == K_ESCAPE:
                if anchor is not None:
                    cancel_drag()
                    show_page(selected // per_page)
                elif sorting:
                    sorting, selected = False, None
                elif world:
                    world = False
                    show_page(0)
                else:
                    return "Customs" if wardrobe else "Menu"
                continue
            if event.type == pygame.MOUSEWHEEL and last:
                show_page(page-event.y)
                continue
            if event.type == KEYDOWN and event.key in (K_PAGEUP, K_PAGEDOWN):
                show_page(page + (1 if event.key == K_PAGEDOWN else -1))
                continue
            if event.type == KEYDOWN and not sorting and items:
                index = focus if focus is not None else page*per_page
                if event.key in steps:
                    index = (index+steps[event.key]) % len(items)
                    if page != index//per_page:
                        show_page(index//per_page)
                    focus = index
                elif event.key in (K_RETURN, K_KP_ENTER) and not getattr(event, "repeat", False):
                    if edit_item(items[index]):
                        show_page(page)
                    break
                continue
            if event.type not in (MOUSEBUTTONDOWN, MOUSEBUTTONUP, MOUSEMOTION):
                continue
            focus = None
            # 鼠标按下、移动、松开可能在同一帧到达，必须分别使用事件坐标。
            point = display.canvas_pos(event.pos)
            if event.type == MOUSEMOTION:
                if anchor is not None and ghost is None and pygame.Vector2(point).distance_to(anchor) >= 6:
                    ghost = pygame.transform.smoothscale(source_card, (164, 120) if wardrobe else (129, 120))
                    ghost.set_alpha(208)
                continue
            if event.button != 1:
                continue
            if event.type == MOUSEBUTTONUP:
                if anchor is not None:
                    target = hit(point)
                    if target is not None and target != selected:
                        move(target)
                    elif target is None:
                        show_page(selected // per_page)
                    cancel_drag()
                continue
            if back.collidepoint(point):
                return "Menu"
            undo_notice = 0
            if history is not None and undo.collidepoint(point):
                if not history.changed:
                    continue
                cancel_drag()
                error_until = 0
                try:
                    history.restore()
                except OSError:
                    undo_failed = True
                else:
                    ch.characterlist[:] = initial
                    ch.select_players(*lineup)
                    sorting, selected = False, None
                    show_page(0)
                    undo_failed = False
                undo_notice = pygame.time.get_ticks() + (3500 if undo_failed else 2000)
                break
            tab = next((i for i, rect in enumerate(tabs) if rect.collidepoint(point)), None)
            if tab is not None or (not wardrobe and stars.collidepoint(point)):
                cancel_drag()
                if wardrobe:
                    category = tab
                else:
                    world = not world
                selected = None
                show_page(0)
                continue
            if switch.collidepoint(point):
                return "Customs" if wardrobe else "Wardrobe"
            if az.collidepoint(point) and len(items)>1:
                cancel_drag()
                try:
                    if world:
                        WorldStars.alphabetize()
                    else:
                        ch.alphabetize(wardrobe, items if wardrobe else None)
                except OSError:
                    error_until = pygame.time.get_ticks() + 3500
                else:
                    selected = None
                    error_until = 0
                    show_page(0)
                continue
            if sort.collidepoint(point):
                sorting, selected = not sorting, None
                cancel_drag()
                error_until = 0
            elif page and prev.collidepoint(point):
                show_page(page - 1)
            elif page < last and nxt.collidepoint(point):
                show_page(page + 1)
            elif sorting:
                if selected is not None and earlier.collidepoint(point):
                    move(selected - 1)
                elif selected is not None and later.collidepoint(point):
                    move(selected + 1)
                elif hit(point) is not None:
                    selected = hit(point)
                    anchor = point
                    source_card = board.subsurface(cards[selected % per_page][0]).copy()
            else:
                index = hit(point)
                if index is not None:
                    changed = edit_item(items[index])
                elif add.collidepoint(point):
                    changed = edit_item()
                else:
                    continue
                if changed:
                    if index is None:
                        # 新增始终属于自定义分组，直接跳到刚保存的卡片。
                        if wardrobe:
                            category = ch.Wardrobe.CUSTOM_KIT
                        world = False
                        count = len(_outfits(category)) if wardrobe else len(ch.personal_players())
                        show_page((count-1)//per_page)
                    else:
                        show_page(page)
                break
        display.present()
        clock.tick(60)


# 第一页展示十组红绿道具，第二页展示十一种全场道具。
_ITEM_ROWS = ((5,5),(5,6))
_ITEM_COLORS = (art.MINT, (255,140,132))
_OFF_INK = (206,206,206)
_OFF_TILE = (63,63,63)


def _item_board(page, descriptions, images):
    board = _collection_board(tr("ITEMS"))
    art.panel(board,(67,69,917,34),None,11)
    art.label(board,tr("Click to toggle"),(199,86),21,art.WHITE,230)
    pygame.draw.line(board,art.RIM,(332,76),(332,96),1)
    for x, key, color in zip((488,802), ("Green helps your side","Red helps your opponent"), _ITEM_COLORS):
        pygame.draw.circle(board,color,(x-121,86),6)
        art.label(board,tr(key),(x+12,86),21,color,242)
    hits = []
    enabled = it.enabled_items()
    start = sum(sum(rows) for rows in _ITEM_ROWS[:page])
    for row, columns in enumerate(_ITEM_ROWS[page]):
        width = (917-15*(columns-1))//columns
        tile = _card((width,111))
        for col in range(columns):
            index = start+col
            rect = tile.get_rect(topleft=(67+(width+15)*col,110+123*row))
            group = _ITEM_GROUPS[index]
            names = (group,) if group in images else (group+"pos", group+"neg")
            off = not any(name in enabled for name in names)
            if off:
                art.panel(board,rect,(160,160,160),16,_OFF_TILE)
            else:
                board.blit(tile, rect)
            title, detail = descriptions[index]
            for i, name in enumerate(names):
                center = (rect.centerx + (2*i-1)*36 + 8 if len(names)==2 else rect.centerx, rect.y+39)
                hit = rect.copy()
                if len(names)==2:
                    split = rect.centerx + 8
                    if i == 0:
                        hit.width = split-rect.left
                    else:
                        hit.x, hit.width = split, rect.right-split
                icon = images[name]
                if name not in enabled:
                    if not off:
                        pygame.draw.rect(board,_OFF_TILE,(center[0]-34,center[1]-34,68,68),border_radius=13)
                    icon = pygame.transform.grayscale(icon)
                board.blit(icon, icon.get_rect(center=center))
                hits.append((hit, rect, center, name, detail))
            number = u.GameFont(f.font, 19).render(f"{index+1:02}", True, _OFF_INK if off else Color.Yellow())
            board.blit(number, (rect.left+7, rect.top+4))
            art.label(board,title,(rect.centerx,rect.y+89),23,_OFF_INK if off else art.WHITE,width-20)
        start += columns
    return board, hits


def _toggle_target(hits, point):
    """圆形图标只切换该颜色，卡片名称及其余区域切换整组。"""
    for hit, rect, center, name, _ in hits:
        if hit.collidepoint(point):
            if (center[0]-point[0])**2 + (center[1]-point[1])**2 <= 32**2:
                return (name,)
            return tuple(item[3] for item in hits if item[1]==rect)
    return ()


def _effect_target(tag, side):
    if tag in ("Biggoal", "Slope"):
        return tr("P1 goal" if side == 1 else "P2 goal")
    if tag == "Wind":
        return tr("Blows right" if side == 1 else "Blows left")
    if side:
        return tr("Player 1" if side == 1 else "Player 2")
    return tr("Ball" if tag in ("Bigball", "Bouncyball", "Dullball") else "Pitch")


def _item_caption(pitch, target, detail, name):
    pygame.draw.rect(pitch, (11,30,54), (67,359,917,78), border_radius=16)
    pygame.draw.line(pitch, (72,100,130), (251,371), (251,407), 2)
    # 成对道具的说明文件用竖线分隔绿、红两行，悬停时突出本次预览。
    if "|" in detail:
        selected = int(name.endswith("neg"))
        art.label(pitch,target,(159,389),24,_ITEM_COLORS[selected],166)
        for i, (line, color) in enumerate(zip(detail.split("|"), _ITEM_COLORS)):
            y = 377+24*i
            active = i==selected
            pygame.draw.circle(pitch,color,(275,y),6,0 if active else 2)
            ink = u.GameFont(f.font,21).render(line,True,color if active else (200,218,230))
            if ink.get_width()>680:
                ink = pygame.transform.smoothscale_by(ink,680/ink.get_width())
            pitch.blit(ink,ink.get_rect(midleft=(290,y)))
        return
    art.label(pitch,target,(159,389),24,art.MINT,166)
    # 长说明自动分行，保持所有字体下的可读性。
    font = u.GameFont(f.font, 21)
    lines = [""]
    for word in detail.split():
        trial = (lines[-1]+" "+word).strip()
        if lines[-1] and font.size(trial)[0] > 691:
            lines.append(word)
        else:
            lines[-1] = trial
    for i, line in enumerate(lines):
        y = 389+round((i-(len(lines)-1)/2)*24)
        ink = font.render(line, True, Color.White())
        if ink.get_width() > 691:
            ink = pygame.transform.smoothscale_by(ink, 691/ink.get_width())
        pitch.blit(ink, ink.get_rect(midleft=(272, y)))


def Aboutitems(from_settings=False):
    from Functions.ItemPreview import ItemPreview

    pygame.init()
    pitch = display.open_page((e.pitch_width, e.pitch_height))
    pygame.display.set_caption(Language.caption(tr("About Items")))
    lang = Language.current
    filename = "Aboutitems.zh.txt" if lang == "zh" else "Aboutitems.txt"
    with open("./Resources/Items/"+filename, encoding="utf-8-sig") as source:
        descriptions = [line.strip().split("　" if lang == "zh" else " – ", 1)
                        for line in source if line.strip()]
    images = {name: pygame.transform.smoothscale(icon, (63,63))
              for name, icon in zip(it.itemlist, it.itempic)}
    pages = len(_ITEM_ROWS)
    page, owner = 0, 1
    layouts = [_item_board(i, descriptions, images) for i in range(pages)]
    preview = ItemPreview()
    enable_all = pygame.Rect(67, 15, 183, 44)
    disable_all = pygame.Rect(801, 15, 183, 44)
    prev = pygame.Rect(67, 659, 64, 62)
    nxt = pygame.Rect(242, 659, 64, 62)
    back = pygame.Rect(405, 659, 240, 62)
    owners = (pygame.Rect(833, 659, 70, 62), pygame.Rect(913, 659, 70, 62))
    mint, gold = (92,239,187), Color.Yellow()
    last = None
    notice = 0
    clock = pygame.time.Clock()
    while True:
        for event in display.events():
            change = 0
            if event.type == QUIT:
                pygame.quit()
                sys.exit()
            if event.type == KEYDOWN:
                if event.key == K_ESCAPE:
                    return "Config" if from_settings else "Help"
                if event.key in (K_LEFT, K_PAGEUP):
                    change = -1
                elif event.key in (K_RIGHT, K_PAGEDOWN):
                    change = 1
            elif event.type == pygame.MOUSEWHEEL:
                change = -1 if event.y > 0 else 1 if event.y < 0 else 0
            elif event.type == MOUSEBUTTONDOWN and event.button == 1:
                point = display.canvas_pos(event.pos)
                if back.collidepoint(point):
                    return "Config" if from_settings else "Help"
                if prev.collidepoint(point):
                    change = -1
                elif nxt.collidepoint(point):
                    change = 1
                for who, button in enumerate(owners, 1):
                    if button.collidepoint(point):
                        owner = who
                saved = None
                names = _toggle_target(layouts[page][1],point)
                if names:
                    saved = it.toggle_items(names)
                    layouts[page] = _item_board(page,descriptions,images)
                elif enable_all.collidepoint(point) or disable_all.collidepoint(point):
                    enable = enable_all.collidepoint(point)
                    if it.enabled_items() != (it.itemlist if enable else ()):
                        saved = it.set_all_items(enable)
                        layouts = [_item_board(i,descriptions,images) for i in range(pages)]
                if saved is not None:
                    notice = 0 if saved else pygame.time.get_ticks()+2200
                    last = None
            if change and 0 <= page+change < pages:
                page += change

        board, hits = layouts[page]
        pos = display.mouse_pos()
        hovered = next((item for item in hits if item[0].collidepoint(pos)), None)
        name = hovered[3] if hovered else None
        if last != (page, name, owner):
            last = page, name, owner
            started = pygame.time.get_ticks()
            # 悬停期间只更新动画，文字和高亮切换时再绘制。
            backdrop = board.copy()
            disabled = False
            if hovered:
                _, rect, center, _, description = hovered
                tag, _, target = it.effect(name, owner)
                title, detail = _effect_target(tag, target), description
                border = _ITEM_COLORS[int(name.endswith("neg"))] if target else mint
                disabled = name not in it.enabled_items()
                if disabled:
                    border = _OFF_INK
                pygame.draw.rect(backdrop, border, rect.inflate(4,4), 3, border_radius=17)
                pygame.draw.circle(backdrop, _OFF_INK if disabled else gold, center, 36, 3)
            else:
                tag, target = None, 0
                title = tr("Preview")
                detail = tr("Click a card to toggle it. Click one colored icon to toggle just that color."
                            if page==0 else "Click a card to toggle it.")
            _item_caption(backdrop, title, detail, name)
        pitch.blit(backdrop, (0,0))
        preview.draw(pitch, (67,419), tag, target, name, (pygame.time.get_ticks()-started)/1000,owner)
        pygame.draw.rect(pitch, (133,159,181), (67,359,917,278), 2, border_radius=16)
        if disabled:
            art.panel(pitch,(462,429,126,33),_OFF_INK,11,_OFF_TILE)
            art.label(pitch,tr("Off"),(525,445),20,art.WHITE,112)
        if pygame.time.get_ticks()<notice:
            art.panel(pitch,(385,17,280,36),art.GOLD,11)
            art.label(pitch,tr("Settings not saved"),(525,35),21,art.GOLD,262)
        enabled = it.enabled_items()
        _collection_button(pitch, pos, enable_all, tr("Enable all"), mint, 24, enabled != it.itemlist)
        _collection_button(pitch, pos, disable_all, tr("Disable all"), _ITEM_COLORS[1], 24, bool(enabled))
        _collection_button(pitch, pos, prev, "<", gold, 38, page>0)
        _collection_button(pitch, pos, nxt, ">", gold, 38, page+1<pages)
        u.context(f.font, 28, f"{page+1}/{pages}", Color.White(), True, -339, 672, pitch, outline=True)
        _collection_button(pitch, pos, back, tr("Back to Settings" if from_settings else "Back to Help"), gold, 28 if from_settings else 31)
        u.context(f.font, 22, tr("Picked up by"), Color.White(), True, 751-525, 677, pitch,
                  max_width=139, outline=True)
        for who, button in enumerate(owners, 1):
            _collection_button(pitch, pos, button, f"P{who}", mint if who==owner else (203,226,249), 26)
        display.present()
        clock.tick(60)
