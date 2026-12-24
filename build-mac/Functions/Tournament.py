"""赛事入口。菜单、赛事中心和比赛在同一 Pygame 窗口内切换。"""
from contextlib import contextmanager
from dataclasses import replace

import pygame

from Functions import Character as ch, ChampionsTheme as blue, Config, Display, Language
from Functions import MenuAudio, TournamentArt, TournamentMatch, TournamentSave, Trophies
from Functions.TournamentBoard import Board, active_stage, hide_home
from Functions.TournamentDraw import Draw
from Functions.TournamentSetup import Setup
from Functions.ChampionsSetup import ChampionsSetup
from Functions.ChampionsRoster import ROWS, PLAYERS
from Functions.TournamentSlots import Slots, previews
from Functions.TournamentUI import t, title, panel, difficulty_name, DARK, GOLD, FAINT, YELLOW


def _caption():
    pygame.display.set_caption(Language.caption(Language.tr('Tournament')))


@contextmanager
def _competition(season):
    """欧冠用表内固定队名。离开时还原个人偏好和衣柜中的自定义名称。"""
    MenuAudio.enter('Champions' if season.champions else 'Tournament')
    original = Config.shirt_names
    old_shirts = ch.shirts[:]
    with Trophies.using(season.trophy):
        try:
            if season.champions:
                Config.shirt_names = True
                clubs = {row[3]:(ROWS[i][0],row[2]) for i,row in enumerate(PLAYERS)}
                for i, kit in enumerate(old_shirts):
                    if kit.key in clubs:
                        zh, en = clubs[kit.key]
                        ch.shirts[i] = replace(kit, name=en, zh_name=zh)
            yield
        finally:
            if season.champions:
                Config.shirt_names = original
                ch.shirts[:] = old_shirts
                ch.refresh_identities()


def _confirm(page, prompt, detail, ok, *, europe=False):
    """弹窗使用自己的点击区域，遮住底下的设置和比赛入口。"""
    shade = pygame.Surface((1050, 750), pygame.SRCALPHA)
    prior = page.blue
    page.blue = prior or europe
    shade.fill((*(blue.INK if page.blue else DARK), 195))
    page.scene.blit(shade, (0, 0))
    page.hits.clear()
    page.sliders.clear()
    page.wheel = page.default = None
    box = (169, 244, 712, 259)
    if page.blue:
        panel(page.scene, box, blue.CYAN, 20, blue.DEEP)
    else:
        panel(page.scene, box, GOLD, 20)
    page.text(prompt, 525, 305, 32, blue.WHITE if page.blue else GOLD, 632)
    page.text(detail, 525, 362, 23, blue.ICE if page.blue else FAINT, 650)
    if ok is None:
        page.button(525, 443, 263, 50, t('知道了', 'OK'), 'back', YELLOW, default=True)
    else:
        page.button(367, 443, 263, 50, t('取消', 'Cancel'), 'back')
        page.button(682, 443, 263, 50, ok, 'accept', YELLOW)
    page.blue = prior


def _show_draw(season, clock):
    """每次产生新签表后揭晓一次，恢复存档时直接进入赛事中心。"""
    page = Draw(season)
    while True:
        page.draw()
        Display.present()
        action = page.get_action()
        if action in ('continue', 'back'):
            return
        if action:
            page.change(action)
        clock.tick(60)


def _ceremony(season):
    winner = season.champion or season.clinched
    label = t('欧洲冠军联赛','Champions League') if season.champions else title(season.mode)
    caption = label + t('   ·   难度 ', '   ·   Difficulty  ') + difficulty_name(season.difficulty)
    if not season.champion:
        caption += t('   ·   提前夺冠', '   ·   Title secured')
    TournamentArt.celebrate(ch.characterlist[winner.face], ch.shirts[winner.kit], caption, europe=bool(season.champions))


def _play(progress):
    s = progress.season
    if s.champion:
        _ceremony(s)
        return False
    match = s.next_match
    result = None
    if match is not None:
        old_time = Config.gamespan
        try:
            Config.gamespan = s.seconds
            result = TournamentMatch.play(match.a, match.b, match.host, match.knockout,
                                          match.two_legs, match.level,
                                          hide_home=hide_home(s, match),
                                          stage=active_stage(s), is_final=s.in_final,
                                          difficulty=s.difficulty,
                                          away_goals=match.away_goals,
                                          away_goals_extra=match.away_goals_extra,
                                          champions=bool(s.champions),
                                          home_advantage=s.home_advantage,
                                          venues=s.match_venues(match),
                                          neutral_layout=match.neutral_layout,
                                          keep_order=len(s.bracket)>1, classic=s.difficulty is None)
        finally:
            Config.gamespan = old_time
            _caption()
        if result is None:
            result = {'forfeit': match.a.human or match.b.human}
    progress.update(result)
    return True


def _hub(progress, clock, saved):
    page = Board(progress.season)
    page.slot = progress.slot
    confirm = None
    while True:
        page.notice = '' if saved else t('未能保存进度，请检查目录写入权限。', 'Could not save. Check folder permissions.')
        page.draw()
        if confirm:
            _confirm(page, t('离开这届赛事？', 'Leave tournament?'),
                     t('当前进度未能保存，离开后将丢失。', 'Unsaved progress will be lost.'),
                     t('离开', 'Leave'))
        Display.present()
        action = page.get_action()
        if confirm:
            if action == 'accept':
                return confirm
            if action == 'back':
                confirm = None
        elif action in ('back', 'new'):
            if saved or progress.save():
                return action
            confirm = action
        elif action == 'home_left':
            progress.set_home_left(not progress.season.home_left)
            saved = progress.save()
        elif action == 'play':
            celebrated = progress.season.clinched
            qualifying = progress.season.in_prelim
            round_of_16 = progress.season.ucl_rules >= 2 and len(progress.season.bracket) == 1
            group_stage = bool(progress.season.rounds and not progress.season.bracket)
            if _play(progress):
                saved = progress.save()
                if qualifying and not progress.season.in_prelim:
                    _show_draw(progress.season, clock)
                    page = Board(progress.season)
                    page.slot = progress.slot
                elif group_stage and progress.season.bracket:
                    _show_draw(progress.season, clock)
                elif round_of_16 and len(progress.season.bracket) == 2:
                    _show_draw(progress.season, clock)
                page.focus_round()
                if not celebrated and (progress.season.champion or progress.season.clinched):
                    _ceremony(progress.season)
        elif action:
            page.change(action)
        clock.tick(60)


def _choose_slot(faces, clock, saving, europe=False):
    entries = previews(faces)
    page = Slots(entries, saving)
    page.europe = europe
    pending = None
    while True:
        page.draw()
        if pending:
            op, slot, game = pending
            current = entries.get(slot, (None, ''))[0]
            themed = any(saved and saved.season.champions for saved in (current, game))
            if op == 'delete':
                _confirm(page, t(f'删除存档 {slot}？', f'Delete slot {slot}?'),
                         t('该赛事的进度将永久删除，已导出的 TXT 不受影响。',
                           'This permanently deletes the save. Exported TXT files are kept.'),
                         t('确认删除', 'Delete save'), europe=themed)
            else:
                detail = (t('导入 TXT 将替换该存档中的赛程和赛果。', 'Importing this TXT will replace all progress in this slot.')
                          if op == 'import' else
                          t('本次抽签会替换该存档中的赛程和赛果。', 'The new draw will replace all progress in this slot.'))
                _confirm(page, t(f'覆盖存档 {slot}？', f'Replace slot {slot}?'),
                         detail, t('确认覆盖', 'Replace save'), europe=themed)
        Display.present()
        action = page.get_action()
        if pending:
            if action == 'back':
                pending = None
            elif action == 'accept':
                if op == 'delete':
                    page.delete(slot)
                elif op == 'import':
                    page.import_game(game)
                else:
                    return slot, None
                pending = None
        elif action == 'back':
            return None, None
        elif action == 'new':
            # 存档已满时仍允许配置赛事，抽签前再确认要覆盖的位置。
            return page.next_free or 'new', None
        elif isinstance(action, tuple):
            op, slot = action
            if op == 'slot_page':
                page.turn(slot)
            elif op == 'delete':
                pending = op, slot, None
            elif op in ('import', 'export'):
                incoming = page.transfer(faces, action)
                if incoming:
                    if slot in entries or incoming.path.exists():
                        pending = op, slot, incoming
                    else:
                        page.import_game(incoming)
        elif action in TournamentSave.SLOTS:
            if saving and (action in entries or TournamentSave.slot_path(action).exists()):
                pending = 'replace', action, None
            else:
                return action, entries.get(action, (None, ''))[0]
        clock.tick(60)


def _setup(faces):
    # 先选择或读取存档。只有新建时才打开赛制设置和选人页。
    page = None
    other = None
    clock = pygame.time.Clock()
    rules, reserved = True, None
    error = ''
    while True:
        if page is None:
            MenuAudio.enter('Tournament')
            action = 'resume'
        else:
            page.draw(rules, reserved)
            if error:
                n, f, k = page.sizes[page.mode], len(page.faces), len(page.kits)
                _confirm(page, error, t(f'{n} 支参赛队 · 可用形象 {f} 个 · 可用球衣 {k} 件',
                                        f'{n} teams · {f} portraits · {k} shirts available'), None)
            Display.present()
            action = page.get_action()
        if error:
            if action == 'back':
                error = ''
            clock.tick(60)
            continue
        if action in ('players', 'draw'):
            error = page.resource_error()
            if error:
                continue
        if action in ('resume', 'draw'):
            if action == 'draw' and reserved and not TournamentSave.slot_path(reserved).exists():
                slot, progress = reserved, None
            else:
                if isinstance(page, ChampionsSetup):
                    with Trophies.using(1):
                        slot, progress = _choose_slot(faces, clock, action == 'draw', True)
                else:
                    slot, progress = _choose_slot(faces, clock, action == 'draw')
            if slot is None:
                if page is None:
                    return 'Menu'
                continue
            if action == 'resume' and not progress:
                if page is None:
                    page = Setup(faces)
                reserved = slot if slot in TournamentSave.SLOTS else None
                continue
            saved = True
            if action == 'draw':
                progress = TournamentSave.Progress(*page.entries(), slot=slot)
                saved = progress.save()
            with _competition(progress.season):
                if action == 'draw' and progress.season.mode not in ('league', 'league_ko'):
                    _show_draw(progress.season, clock)
                if _hub(progress, clock, saved) == 'back':
                    MenuAudio.enter('Menu')
                    return 'Menu'
            page = ChampionsSetup(faces) if progress.season.champions else Setup(faces)
            other = None
            rules, reserved = True, None
        elif action == 'competition' and rules:
            if other is None:
                other = Setup(faces) if isinstance(page, ChampionsSetup) else ChampionsSetup(faces)
            page, other = other, page
            MenuAudio.enter('Champions' if isinstance(page, ChampionsSetup) else 'Tournament')
        elif action == 'back':
            if rules:
                page, other, reserved = None, None, None
            rules = True
        elif action == 'players':
            page.notice = ''
            rules = False
        elif action:
            page.change(action)
        clock.tick(60)


def run():
    _caption()
    normal_size = len(ch.characterlist)
    try:
        return _setup(TournamentSave.prepare())
    finally:
        # 只有读取旧档可能临时载入历史候补，离开后还原正常名单。
        del ch.characterlist[normal_size:]
