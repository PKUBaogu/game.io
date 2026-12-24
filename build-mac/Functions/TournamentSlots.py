"""赛事存档预览与分页。仅进入选档页时读盘，浏览不会回写存档。"""
from datetime import datetime
from functools import lru_cache
from pathlib import Path

import pygame

from Functions import Character as ch, ChampionsTheme as blue
from Functions.ChampionsRoster import PLAYERS, ROWS
from Functions.FieldArt import player_tag
from Functions.TournamentBoard import champions_mode, knockout_title, matchday
from Functions.TournamentSave import SLOTS, Progress, slot_path
from Functions.TournamentUI import (Page, t, name, title, phase_name, difficulty_name, stamp, cup, panel,
                                    GOLD, YELLOW, NAVY, MINT, FAINT, WHITE, LINE, ROW, HOVER, DARK, PINK, PLAYER)


_CLUB_NAMES = {row[3]: (ROWS[i][0], row[2]) for i, row in enumerate(PLAYERS)}


def _club(team):
    # 存档列表也沿用欧冠的固定队名，不受衣柜重命名或主菜单的显示选项影响。
    kit = ch.shirts[team.kit]
    names = _CLUB_NAMES.get(kit.key)
    return t(*names) if names else kit.display_name


@lru_cache(maxsize=4)
def _europe_row(size, active):
    """仅为当前欧冠存档绘制星纹蓝底。在读档页和覆盖页各缓存两种状态。"""
    w, h = size
    strip = pygame.Surface((6, 2))
    colors = (blue.BRIGHT, blue.SELECT, blue.BLUE, blue.SELECT, blue.BRIGHT, blue.BLUE) if active else (
        blue.SELECT, blue.BLUE, blue.DEEP, blue.BLUE, blue.SELECT, blue.DEEP)
    for x, color in enumerate(colors):
        # 渐变只沿水平方向变化，纵向插值也提供两行完整像素。
        strip.fill(color, (x, 0, 1, 2))
    row = pygame.Surface(size, pygame.SRCALPHA)
    row.blit(pygame.transform.smoothscale(strip, size), (0, 0))
    foil = pygame.Surface((w*2, h*2), pygame.SRCALPHA)
    for x, y, r, angle in ((90, .5, 54, -.47), (464, .83, 39, -.17), (777, .16, 65, -.73)):
        blue.star(foil, x*2, h*y*2, r*2, angle, (*blue.ICE, 33))
    row.blit(pygame.transform.smoothscale(foil, size), (0, 0))
    edge = pygame.Surface(size, pygame.SRCALPHA)
    pygame.draw.rect(edge, 'white', edge.get_rect(), border_radius=15)
    row.blit(edge, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    pygame.draw.rect(row, WHITE if active else blue.RIM, row.get_rect(), 2, border_radius=15)
    return row


def previews(faces):
    entries = {}
    for slot in SLOTS:
        path = slot_path(slot)
        try:
            modified = path.stat().st_mtime
            date = datetime.fromtimestamp(modified).strftime('%Y-%m-%d  %H:%M')
            entries[slot] = Progress.load(faces, slot), date
        except FileNotFoundError:
            if path.exists():
                entries[slot] = None, ''
        except (OSError, ValueError, TypeError, KeyError, IndexError, OverflowError, AttributeError, RecursionError):
            # 损坏的存档仍占用原位置，不能在未经确认时覆盖。
            entries[slot] = None, ''
    return entries


def completed(season):
    played = sum(bool(m.scores) for day in season.days for m in day)
    total = (len(season.prelim) + 36*season.swiss_games//2 if season.champions
             else sum(len(day) for day in season.rounds))
    if season.mode != 'league':
        total += season.qualified_count - 1 + int(season.third_place)
    return played, total


def stage_info(season):
    """每个存档以当前赛程为准。提前夺冠后的联赛仍显示待踢轮次。"""
    if season.champion:
        winner = _club(season.champion) if season.champions else name(season.champion)
        return t('已完赛', 'Finished'), t('冠军  ', 'Champion  ') + winner
    if season.in_prelim:
        return t('附加赛', 'Qualifying'), t('8 队争夺 4 个席位', '8 teams for 4 places')
    if season.bracket:
        return t('淘汰赛', 'Knockout'), knockout_title(season.current, season)
    phase = phase_name(season.mode)
    if season.clinched:
        phase = t('提前夺冠', 'Clinched')
    if season.mode == 'swiss':
        if season.round_index >= season.swiss_games:
            return phase, t('补赛', 'Make-up')
        return phase, matchday(season.round_index, season.swiss_games)
    return phase, matchday(season.round_index, len(season.rounds))


def text_dialog(slot, exporting):
    import sys
    if sys.platform == "darwin":
        from Functions.MacDialogs import file_dialog
        return file_dialog(slot, exporting)
    return _file_dialog(slot, exporting)


def _file_dialog(slot, exporting):
    """使用系统的打开或另存为对话框。仅在主动操作导入、导出按钮时创建窗口。"""
    import tkinter as tk
    from tkinter import filedialog

    try:
        root = tk.Tk()
        root.withdraw()
        try:
            root.attributes('-topmost', True)
            opts = dict(parent=root, filetypes=[(t('赛事文本', 'Tournament text'), '*.txt')],
                        defaultextension='.txt')
            if exporting:
                filename = f'BigHead-{slot}-{datetime.now():%Y%m%d-%H%M%S}.txt'
                return filedialog.asksaveasfilename(
                    title=t(f'导出存档 {slot}', f'Export slot {slot}'), initialfile=filename,
                    confirmoverwrite=True, **opts)
            return filedialog.askopenfilename(
                title=t(f'导入到存档 {slot}', f'Import into slot {slot}'), **opts)
        finally:
            root.destroy()
            if pygame.display.get_init():
                pygame.event.clear([pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.KEYDOWN])
    except tk.TclError as exc:
        raise OSError('Could not open file picker') from exc


class Slots(Page):
    PAGE_SIZE = 5
    PAGES = (len(SLOTS) + PAGE_SIZE - 1) // PAGE_SIZE

    def __init__(self, entries, saving):
        super().__init__()
        self.page = 0
        self.entries = entries
        self.saving = saving
        self.counts = {slot: completed(game.season) for slot, (game, _) in entries.items() if game}
        self.notice = ''
        self.error = False

    def transfer(self, faces, action):
        """导出后保持在列表，导入时先返回已验证的赛事供覆盖确认。"""
        op, slot = action
        exporting = op == 'export'
        self.notice = ''
        self.error = False
        try:
            path = text_dialog(slot, exporting)
            if not path:
                return
            if not exporting:
                return Progress.import_txt(faces, path, slot)
            self.entries[slot][0].export_txt(path)
            self.notice = t('导出成功  ', 'Exported  ') + Path(path).name
        except (OSError, ImportError):
            self.error = True
            self.notice = t('文件操作失败，请检查文件位置和读写权限。', 'Check the file location and permissions.')
        except (ValueError, TypeError, KeyError, IndexError, OverflowError, AttributeError, RecursionError):
            self.error = True
            self.notice = (t('请使用 .txt 扩展名。', 'Choose a .txt file.') if exporting else
                           t('导入失败，请检查赛事 TXT 文件及对应的球员和球衣。',
                             'Import failed. Check the tournament TXT file, players and kits.'))

    def import_game(self, game):
        slot = game.slot
        if not game.save():
            self.error = True
            self.notice = t('无法写入存档，请检查目录权限。', 'Cannot save. Check folder permissions.')
            return
        self.entries[slot] = game, datetime.now().strftime('%Y-%m-%d  %H:%M')
        self.counts[slot] = completed(game.season)
        self.error = False
        self.notice = t(f'已导入存档 {slot}，点击该栏即可查看赛事。', f'Imported into slot {slot}. Select it to open the tournament.')

    @property
    def next_free(self):
        # 旧档打不开也不能当成空位，否则新赛事可能将它覆盖。
        return next((slot for slot in SLOTS if slot not in self.entries), None)

    def turn(self, step):
        self.page = (self.page + step) % self.PAGES
        self.notice = ''

    def delete(self, slot):
        """由确认弹窗调用。只删除该编号的自动存档，不动 TXT 或相邻档位。"""
        if slot not in self.entries:
            return
        try:
            slot_path(slot).unlink(missing_ok=True)
        except OSError:
            self.error = True
            self.notice = t('删除失败，请检查存档权限。', 'Cannot delete. Check permissions.')
            return
        del self.entries[slot]
        self.counts.pop(slot, None)
        self.error = False
        self.notice = t(f'已删除存档 {slot}。', f'Slot {slot} deleted.')

    def _new(self):
        # 新建入口独立于三十个可写位置，不占用旧档的编号。
        row = pygame.Rect(32, 84, 986, 54)
        over = self.hit(row, 'new')
        self.default = 'new'
        ink = WHITE if self.europe else NAVY
        fill = (blue.SELECT if over else blue.BRIGHT) if self.europe else WHITE if over else YELLOW
        panel(self.scene, row, blue.CYAN if self.europe else None, 13, fill)
        pygame.draw.circle(self.scene, NAVY, (64,111), 16)
        for dx,dy in ((8,0), (0,8)):
            pygame.draw.line(self.scene, WHITE, (64-dx,111-dy), (64+dx,111+dy), 3)
        self.text(t('开始新的锦标赛', 'Start a new tournament'), 292,111,27,ink,394)
        n = self.next_free
        note = (t(f'预选存档 {n:02d}', f'Next free slot  {n:02d}') if n else
                t('存档已满，抽签前选择覆盖', 'Full · Choose a slot before the draw'))
        self.text(note, 711,111,20,ink,367)
        panel(self.scene, (907,94,95,34), NAVY, 8, NAVY)
        self.text(t('回车', 'Enter'), 954,111,20,WHITE,82)

    def _summary(self, slot, game, y):
        s = game.season
        ucl = bool(s.champions)
        count = len(s.entrants)
        teams = t(f'{count} 队', f'{count} teams')
        mode = t('欧冠 ', 'UCL ') + champions_mode(s) if s.champions else title(s.mode, compact=True)
        self.text(' · '.join((mode, teams, difficulty_name(s.difficulty))),
                  323, y-28, 21, WHITE, 342)
        stamp(self.scene, cup(61, s.trophy), 123, y)
        phase, detail = stage_info(s)
        accent = WHITE if ucl else GOLD if s.champion or s.clinched else MINT
        panel(self.scene, (164, y-14, 99, 28), None, 8, blue.BRIGHT if ucl or self.europe else accent)
        self.text(phase, 213, y, 19, WHITE if ucl or self.europe else NAVY, 91)
        self.text(detail, 380, y, 21, accent, 214)
        played, total = self.counts[slot]
        pygame.draw.rect(self.scene, blue.INK if ucl else DARK, (164, y+24, 172, 7), border_radius=4)
        if played:
            pygame.draw.rect(self.scene, blue.CYAN if ucl or self.europe else GOLD if s.champion else MINT,
                             (164, y+24, max(5, round(172*played/total)), 7), border_radius=4)
        self.text(t(f'已赛 {played} / {total}', f'Played {played} / {total}'), 417, y+27, 17,
                  blue.ICE if ucl else FAINT, 144)
        players = sorted((p for p in s.entrants if p.human), key=lambda x: x.human)
        for i, team in enumerate(players):
            x = 577 + (2*i+1-len(players))*40
            if ucl:
                panel(self.scene, (x-36, y-20, 30, 20), None, 5, blue.BRIGHT)
                self.text(f'P{team.human}', x-21, y-10, 17, WHITE, 26)
            else:
                player_tag(self.scene, team.human, (x-21,y-10), 20, 28)
            self.kit(team, x+14, y+5, 26)
            self.avatar(team, x+14, y-18, 41, team.human-1 if ucl else 0)
            label = _club(team) if ucl else name(team)
            self.text(label, x, y+29, 18, WHITE if ucl else PLAYER[team.human], 75 if len(players)>1 else 151)

    def _file_button(self, x, y, caption, action, ucl):
        if not ucl:
            return self.button(x, y, 112, 34, caption, action, font=18)
        box = pygame.Rect(x-56, y-17, 112, 34)
        over = self.hit(box, action)
        panel(self.scene, box, WHITE if over else blue.RIM, 10, blue.BRIGHT if over else blue.BLUE)
        self.text(caption, x, y, 18, WHITE, 96)

    def _delete_button(self, slot, y, ucl):
        box = pygame.Rect(948, y-37, 58, 74)
        over = self.hit(box, ('delete',slot))
        if ucl:
            ink = WHITE
            panel(self.scene, box, WHITE if over else blue.RIM, 9, blue.BRIGHT if over else blue.BLUE)
        else:
            ink = NAVY if over else PINK
            panel(self.scene, box, PINK if over else LINE, 9, PINK if over else ROW)
        x = box.centerx
        pygame.draw.rect(self.scene, ink, (x-8,y-16,17,19), 2, border_radius=3)
        for dx in (-3,3):
            pygame.draw.line(self.scene, ink, (x+dx,y-12), (x+dx,y-2), 2)
        pygame.draw.line(self.scene, ink, (x-11,y-19), (x+11,y-19), 2)
        pygame.draw.line(self.scene, ink, (x-4,y-22), (x+4,y-22), 2)
        self.text(t('删除','Delete'), x, y+19, 17, ink, 49)

    def draw(self):
        self.begin()
        heading = t('选择存档', 'Choose save slot') if self.saving else t('赛事存档', 'Saved tournaments')
        if self.europe:
            stamp(self.scene, cup(74, 1), 49, 43)
            self.text(heading, 258, 42, 39, WHITE, 358)
        else:
            self.logo(heading, 358)
        note = (t('选择保存位置，赛后自动更新当前存档。', 'Choose a slot. Each match is saved automatically.')
                if self.saving else t('开始新的锦标赛或读取已有存档', 'Start a new tournament or load a save'))
        self.text(note, 736, 43, 23, FAINT, 533)
        if not self.saving:
            self._new()
        start = self.page*self.PAGE_SIZE
        for index, slot in enumerate(SLOTS[start:start+self.PAGE_SIZE]):
            y = 141 + 112*index if self.saving else 195 + 100*index
            game, date = self.entries.get(slot, (None, ''))
            occupied = slot in self.entries
            enabled = self.saving or game or not occupied
            h = 102 if self.saving else 92
            rect = pygame.Rect(32, y-h//2, 986, h)
            primary = rect.copy()
            if (self.saving and game) or (not self.saving and not occupied):
                primary.width = 865 - primary.left
            elif not self.saving:
                primary.width = 822 - primary.left
            over = enabled and self.hit(primary, slot)
            # 同页可混排两种赛事，按实际存档决定样式，不更改页面主题。
            ucl = bool(game and game.season.champions)
            if ucl:
                self.scene.blit(_europe_row(rect.size, over), rect)
            else:
                panel(self.scene, rect, MINT if over else LINE, 15, HOVER if over else ROW)
            self.text(t('存档', 'SLOT'), 64, y-18, 16, blue.ICE if ucl else FAINT)
            self.text(f'{slot:02d}', 64, y+13, 32, WHITE if ucl else GOLD if occupied else FAINT)
            pygame.draw.line(self.scene, blue.RIM if ucl else LINE, (95, y-33), (95, y+33), 2)
            if game:
                self._summary(slot, game, y)
                self.text(date, 739, y+26, 17, blue.ICE if ucl else FAINT, 160)
                caption = t('查看赛果', 'View results') if game.season.champion else t('继续比赛', 'Continue')
            elif occupied:
                self.text(t('无法读取存档', 'Cannot load save'), 375, y-16, 23, PINK, 485)
                self.text(t('请检查存档及对应的球员和球衣。', 'Check the save file, players and kits.'),
                          375, y+17, 20, FAINT, 485)
            else:
                self.text(t('空存档', 'Empty slot'), 375, y, 24, FAINT)
                caption = t('保存到这里', 'Save here') if self.saving else t('新建赛事', 'New tournament')
            if enabled:
                replace = self.saving and occupied
                if replace:
                    caption = t('覆盖存档', 'Replace save')
                button = pygame.Rect(0, 0, 155, 39)
                button.center = 739, y-(12 if game else 0)
                if ucl or self.europe:
                    panel(self.scene, button, WHITE if over else blue.CYAN, 10, blue.SELECT if over else blue.BRIGHT)
                    self.text(caption, *button.center, 21, WHITE, 145)
                else:
                    panel(self.scene, button, None, 10, WHITE if over else YELLOW if replace else MINT)
                    self.text(caption, *button.center, 21, NAVY, 145)
            if not self.saving:
                x = 884 if occupied else 943
                self._file_button(x, y-(20 if game else 0), t('导入 TXT', 'Import TXT'), ('import', slot), ucl)
                if occupied:
                    self._delete_button(slot, y, ucl)
            if game:
                self._file_button(943 if self.saving else 884, y+(0 if self.saving else 20),
                                  t('导出 TXT', 'Export TXT'), ('export', slot), ucl)
        self.button(114, 692, 162, 54, t('返回', 'Back'), 'back')
        self.wheel = 'slot_page'
        self.pager(900, 692, self.page, self.PAGES, self.wheel, span=92, size=46)
        tip = (t('覆盖前可先导出 TXT 备份。', 'Export a backup before replacing a save.') if self.saving else
               t('读取 TXT 需要原有的球员和球衣。', 'TXT files need the original players and kits.'))
        self.text(self.notice or tip, 490,692,20,PINK if self.notice and self.error else FAINT,554)
