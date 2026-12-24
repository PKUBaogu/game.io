"""赛事抽签揭晓。只读取抽签结果，不消耗赛事随机数或推进比赛。"""
from math import ceil

import pygame

from Functions import Character as ch, Config, FieldArt as art, Trophies
from Functions import ChampionsTheme as blue
from Functions.TournamentBoard import seed_star, knockout_title, ordinal, stage_places
from Functions.TournamentEngine import STAGED
from Functions.TournamentUI import (
    Page, t, title, phase_name, name, difficulty_name, panel, stamp, cup, PLAYER, GOLD, MINT,
    WHITE, YELLOW, ROW, FAINT, LINE, DARK, prelim_name,
)


def _group_sheets(groups):
    """一页四列，每列最多六队。完整小组尽量放在同一页，超大组才按队数均分页。"""
    sheets, used = [[]], 0
    for index, group in enumerate(groups):
        count = ceil(len(group)/24)
        step = ceil(len(group)/count)
        for start in range(0, len(group), step):
            teams = group[start:start+step]
            columns = ceil(len(teams)/6)
            if used + columns > 4:
                sheets.append([])
                used = 0
            sheets[-1].append((index, start, teams, columns))
            used += columns
    return sheets


class Draw(Page):
    def __init__(self, season):
        super().__init__()
        self.s = season
        self.round16 = season.ucl_rules >= 2 and len(season.bracket) == 2
        self.seeds = season.knockout_seeds if season.bracket else season.group_seeds
        if self.round16:
            self.seeds = frozenset(m.b for m in season.current)
        self.places = stage_places(season)
        self.pairs = []
        self.halves = {}
        self.page = 0
        self.pages = 1
        if season.in_prelim:
            self.pairs = [(m.a,m.b) for m in season.prelim]
            self.pot = {team:i for i,pot in enumerate(season.pots,1) for team in pot}
        elif season.bracket:
            # 仅有两队进入争冠决赛时，也可能已经抽出季军赛。
            if len(season.bracket[0]) == 1 and season.bronze:
                self.pairs.append((season.bronze.a, season.bronze.b))
            day = season.current if self.round16 else season.bracket[0]
            self.pairs.extend((m.a, m.b) for m in day)
            if season.qualifying and not self.round16:
                # 每页先揭晓直通队，再揭晓资格赛，保留原签区。
                self.matches = [pair for pair in self.pairs if pair[1]]
                self.byes = [a for a, b in self.pairs if b is None]
                if season.ucl_rules >= 2:
                    self.byes.sort(key=lambda team: season._stage_rank[team])
                for slot, pair in enumerate(self.pairs):
                    for team in pair:
                        if team and (pair[1] is not None or season.ucl_rules < 2):
                            self.halves[team] = slot < len(self.pairs)//2
                rows = ceil(len(self.matches)/2) + ceil(len(self.byes)/4)
                self.pages = ceil(rows/5)
            else:
                self.pages = ceil(len(self.pairs)/8)
        elif season.mode in ('league', 'league_ko'):
            self.pairs = [(m.a, m.b) for m in season.rounds[0]]
            playing = {team for pair in self.pairs for team in pair}
            self.pairs.extend((team, None) for team in season.teams if team not in playing)
            self.pages = ceil(len(self.pairs)/10)
        else:
            self.draw_groups = season.pots if season.mode == 'swiss' else season.groups
            self.sheets = _group_sheets(self.draw_groups)
            self.pot = {team: i for i, pot in enumerate(self.draw_groups, 1) for team in pot}
            self.pages = 1 if season.champions else len(self.sheets)
        self.started = pygame.time.get_ticks()

    def change(self, action):
        key, step = action
        if key == 'page':
            self.page = (self.page+step) % self.pages
            self.started = pygame.time.get_ticks()

    def _header(self):
        s = self.s
        if s.in_prelim:
            mode = t('欧洲冠军联赛', 'Champions League')
            stage = t('正赛附加赛  ·  两回合', 'Qualifying  ·  Two legs')
        elif s.bracket:
            mode = title(s.mode) if s.mode == 'cup' else t('淘汰赛', 'Knockout')
            stage = knockout_title(s.current if self.round16 else s.bracket[0], s)
            if len(s.bracket[0]) == 1 and s.bronze:
                stage = t('决赛与三四名决赛', 'Final & third place')
        elif s.mode == 'groups':
            mode = t('小组赛', 'Group stage')
            sizes = [len(group) for group in s.groups]
            low, high = min(sizes), max(sizes)
            size = str(low) if low == high else f'{low}–{high}'
            stage = (t('单组循环赛', 'Single group') if len(s.groups) == 1 else
                     t(f'{len(s.groups)} 组，每组 {size} 队', f'{len(s.groups)} groups of {size}'))
        elif s.mode == 'swiss':
            mode = phase_name(s.mode)
            pots, rounds = len(s.pots), s.swiss_games
            stage = t(f'{pots} 档 · 每队 {rounds} 场', f'{pots} pots · {rounds} games each')
        else:
            mode, stage = phase_name(s.mode), t('第 1 轮', 'Round 1')
        count = sum(1 + (b is not None) for a, b in self.pairs) if self.places else s.size
        accent = Trophies.SILVER if Trophies.selected else GOLD
        stamp(self.scene, cup(106), 525, 63)
        for sign in (-1, 1):
            pygame.draw.line(self.scene, accent, (525+sign*71, 63), (525+sign*102, 63), 2)
            pygame.draw.circle(self.scene, accent, (525+sign*107, 63), 3)
        self.text(t('抽签结果', 'Draw results'), 227, 49, 43, GOLD, 352)
        self.text(mode+t(f'  ·  {count} 队', f'  ·  {count} teams'), 227, 96, 23, FAINT, 352)
        self.text(stage, 823, 50, 32, WHITE, 352)
        self.text(t('难度  ', 'Difficulty  ')+difficulty_name(s.difficulty), 823, 94, 23, MINT, 352)

    def _tile(self, team, rect, index, side=0):
        # 按抽签顺序逐个揭开，所有卡片在一秒内就位，按钮始终可用。
        tick = max(0, self.elapsed - index*27)
        slide = round(rect.height * max(0, 1-tick/290)**3)
        old_clip = self.scene.get_clip()
        self.scene.set_clip(rect)
        rect = rect.move(0, slide)
        if team is None:
            panel(self.scene, rect, LINE, 12, DARK)
            self.text(t('轮空', 'Bye'), *rect.center, 26, MINT)
        else:
            self._team(team, rect, side)
        self.scene.set_clip(old_clip)

    def _team(self, team, rect, side):
        seeded = team in self.seeds
        theme = PLAYER[team.human]
        edge = GOLD if seeded else theme if team.human else None
        fill = art.mix(ROW, GOLD, .11) if seeded else ROW
        panel(self.scene, rect, edge, 12, fill)
        details = []
        if team in self.halves:
            if self.s.ucl_rules >= 2:
                details.append(t('银区', 'Silver') if self.halves[team] else t('蓝区', 'Blue'))
            else:
                details.append(t('上半区', 'Upper') if self.halves[team] else t('下半区', 'Lower'))
        if team in self.places:
            details.append(self.places[team])
        has_detail = bool(details or team.human)
        playoff = not self.round16 and team in self.s.playoff_seeds
        tall = rect.height >= 164 and not self.halves
        wide = rect.width > 300 and rect.height >= 85
        if tall:
            size = min(135, round(rect.height*.41))
            x = tx = rect.centerx
            y = rect.centery-round(size*.52)
            ty = rect.centery+round(size*.58 if has_detail else size*.69)
            limit = rect.width-24
        elif wide:
            size = min(85, round(rect.height*.63))
            x, y = rect.left+rect.width//5, rect.centery-round(size*.24)
            tx, ty = rect.centerx+rect.width//10, rect.centery-17
            limit = rect.width//2
            details.append((ch.characterlist[team.face] if Config.shirt_names else ch.shirts[team.kit]).display_name)
        else:
            size = min(74, round(rect.height*.62))
            x = rect.right-54 if side else rect.left+54
            y = rect.centery-round(size*.24)
            tx = rect.centerx+(-41 if side else 41)
            ty = rect.centery-(13 if has_detail else 0)
            limit = rect.width-101
        if playoff:
            ty -= 13
            self.text(prelim_name(self.s.mode) + t('上档', ' pot 1'), tx, ty+53, 17, GOLD, limit)
        self.kit(team, x, y+round(size*.56), round(size*.53))
        self.avatar(team, x, y, size, side)
        if seeded:
            sx = rect.right-17 if side else rect.left+17
            seed_star(self.scene, sx, rect.top+17, 29)
        self.text(name(team), tx, ty, 28 if tall or wide else 23, GOLD if seeded else theme, limit)
        detail_y = ty+(32 if wide else 27)
        if team.human:
            art.player_tag(self.scene, team.human, (tx-limit//2+18 if details else tx, detail_y),
                           25 if tall or wide else 22, 36)
            tx += 21
            limit -= 42
        if details:
            self.text(' · '.join(details), tx, detail_y,
                      22 if tall or wide else 19, theme if team.human else FAINT, limit)

    def _groups(self):
        sheet = self.sheets[self.page]
        swiss = self.s.mode == 'swiss'
        hover = None
        total = sum(cols for _, _, _, cols in sheet)
        width = min(640, 1000//total)
        x, tile = 525-width*total//2, 0
        for i, start, teams, cols in sheet:
            panel(self.scene, (x+6, 135, width*cols-12, 485), LINE, 18)
            letter = chr(65+i)
            caption = t(f'第 {i+1} 档', f'Pot {i+1}') if swiss else t(letter+' 组', 'Group '+letter)
            n = len(self.draw_groups[i])
            counts = t(f'{n} 队', f'{n} teams')
            if len(teams) != n:
                counts = f'{start+1}–{start+len(teams)} / {n}'
            self.text(caption, x+width*cols//2, 158, 28, MINT)
            self.text(counts, x+width*cols//2, 184, 18, FAINT)
            rows = ceil(len(teams)/cols)
            step = 413//rows
            for j, team in enumerate(teams):
                row, col = divmod(j, cols)
                cells = min(cols, len(teams)-row*cols)
                left = x+16+width*col + width*(cols-cells)//2
                rect = pygame.Rect(left, 198+row*step, width-32, step-7)
                self._tile(team, rect, tile)
                if swiss and rect.collidepoint(self.mouse):
                    hover = team, rect
                tile += 1
            x += width*cols
        if hover:
            self._opponents(*hover)

    def _opponents(self, team, rect):
        """瑞士轮的悬浮卡只查已排好的比赛。轮空没有虚拟对手或积分。"""
        pygame.draw.rect(self.scene, MINT, rect, 2, border_radius=12)
        x = 775 if self.mouse[0] < 525 else 275
        height = 65+42*len(self.s.rounds)
        y = min(614-height, max(141, rect.centery-height//2))
        panel(self.scene, (x-239, y, 478, height), MINT, 15, DARK)
        art.player_line(self.scene, team.human, name(team), (x-64, y+27), 24, GOLD, 288)
        self.text(t('每轮对手', 'Opponents'), x+154, y+27, 20, MINT, 138)
        for i, day in enumerate(self.s.rounds, 1):
            cy = y+32+42*i
            if i%2:
                panel(self.scene, (x-228, cy-20, 456, 40), None, 8, ROW)
            self.text(i if i<=self.s.swiss_games else t('补','M'), x-205, cy, 20, FAINT, 31)
            match = next((m for m in day if team in (m.a, m.b)), None)
            if match is None:
                self.text(t('轮空', 'Bye'), x, cy, 21, FAINT)
                continue
            side = 1 if team == match.a else 2
            opponent = match.b if side == 1 else match.a
            home = match.host == side
            venue = (t('主', 'Home') if home else t('客', 'Away')) if match.host else t('中立','Neutral')
            self.text(venue, x-153, cy,
                      19, MINT if home else FAINT, 50)
            self.avatar(opponent, x-105, cy, 34)
            self.kit(opponent, x-71, cy, 27)
            art.player_line(self.scene, opponent.human, name(opponent), (x+48, cy), 21,
                            PLAYER[opponent.human], 194)
            pot = self.pot[opponent]
            self.text(t(f'第 {pot} 档', f'Pot {pot}'), x+185, cy, 18, FAINT, 68)

    def _pair(self, pair, x, y, height, index):
        for side, team in enumerate(pair):
            rect = pygame.Rect(x-232+side*258, y-height//2, 206, height)
            self._tile(team, rect, index*2+side, side)
        self.text('VS' if pair[1] else '—', x, y, 23, WHITE if pair[1] else LINE)

    def _qualifying(self):
        # 按行均分，24 队时每页正好一个半区，4 支直通队在上、4 场资格赛在下。
        def section(items, cols):
            count = cols*ceil(len(items)/(cols*self.pages))
            return items[self.page*count:(self.page+1)*count]
        byes = section(self.byes,4)
        matches = section(self.matches,2)
        rows = ceil(len(matches)/2) + ceil(len(byes)/4)
        step = (475-62*(bool(matches)+bool(byes)))//rows
        y = 135
        direct = t('直通十六强 · 对手待抽签', 'Through to last 16 · Draw to follow') if self.s.ucl_rules >= 2 else t('轮空 · 直通正赛', 'Byes · Main draw')
        play = t('淘汰赛附加赛', 'Knockout play-offs') if self.s.ucl_rules >= 2 else prelim_name(self.s.mode) + t('对阵', ' ties')
        for items, cols, label in ((byes, 4, direct), (matches, 2, play)):
            if not items:
                continue
            height = ceil(len(items)/cols)*step + 62
            panel(self.scene, (26, y, 998, height), LINE, 18)
            self.text(label, 525, y+26, 26, MINT)
            for i, item in enumerate(items):
                row, col = divmod(i, cols)
                cells = min(cols, len(items)-row*cols)
                x = 525 + (2*col+1-cells)*500//cols
                center = y+52+step*row+step//2
                if cols == 2:
                    self._pair(item, x, center, step-7, i+ceil(len(byes)/2))
                else:
                    rect = pygame.Rect(0, 0, 226, step-7)
                    rect.center = x, center
                    self._tile(item, rect, i)
            y += height + 10

    def _knockout(self):
        if len(self.pairs) == 1:
            labels = [t('决赛', 'Final')]
        elif self.round16:
            labels = [t('银色半区', 'Silver side'), t('蓝色半区', 'Blue side')]
        elif len(self.s.bracket[0]) == 1:
            labels = [t('三四名决赛', 'Third place'), t('决赛', 'Final')]
        else:
            labels = [t('上半区', 'Upper half'), t('下半区', 'Lower half')]
        half = len(self.pairs)//len(labels)
        rows = half//self.pages
        step = 412//rows
        for col, label in enumerate(labels):
            x = 525+250*(2*col+1-len(labels))
            panel(self.scene, (x-244, 135, 488, 485), LINE, 18)
            first = col*half+self.page*rows
            if self.pages > 1:
                label += f'  ·  {first+1}–{first+rows}'
            self.text(label, x, 169, 29, MINT)
            for row in range(rows):
                pair = self.pairs[first+row]
                self._pair(pair, x, 198+step*row+step//2, step-8, col*rows+row)

    def _champions(self):
        """一屏看完四档和附加赛。正赛悬浮可查看该队八轮对手。"""
        from Functions.ChampionsDraw import CODES
        prelim = self.s.in_prelim
        hover = None
        h = 35 if prelim else 48
        for j,pot in enumerate(self.s.pots[:4]):
            x = 25+250*j
            panel(self.scene,(x+5,134,240,50+h*9),LINE,14)
            self.text(t(f'第 {j+1} 档', f'Pot {j+1}'),x+125,158,24,blue.ICE)
            for n in range(9):
                rect = pygame.Rect(x+12,179+n*h,226,h-3)
                if n >= len(pot):
                    self.text(t(f'附加赛 {n-4} 胜者', f'Qualifier {n-4} winner'),*rect.center,18,FAINT,205)
                    continue
                team = pot[n]
                over = rect.collidepoint(self.mouse)
                if over and not prelim:
                    hover = team,rect
                panel(self.scene,rect,WHITE if over else blue.CYAN if team.human else None,7,
                      blue.BRIGHT if team.human else blue.SELECT if over else blue.BLUE)
                self.kit(team,rect.left+22,rect.centery,h-4)
                self.text(name(team),rect.centerx-14,rect.centery,21,WHITE,114)
                self.text(CODES[self.s.kits.index(team.kit)],rect.right-50,rect.centery,16,blue.ICE,35)
                if team.human:
                    self.text(f'P{team.human}',rect.right-20,rect.centery,18)
                elif not j:
                    seed_star(self.scene,rect.right-19,rect.centery,19)
        if prelim:
            for i, (a,b) in enumerate(self.pairs):
                x,y = 275+i%2*500,531+63*(i//2)
                panel(self.scene,(x-245,y-27,490,55),blue.CYAN if a.human or b.human else LINE,12)
                self.text(f'{i+1}',x-222,y,21,FAINT)
                self.text('VS',x+12,y,22,blue.CYAN)
                for team,d in ((a,-1),(b,1)):
                    self.kit(team,x+12+d*194,y,40)
                    country = CODES[self.s.kits.index(team.kit)]
                    label = (f'P{team.human}  ' if team.human else '')+name(team)+' · '+country
                    self.text(label,x+12+d*97,y,21,blue.CYAN if team.human else WHITE,146)
        if hover:
            self._opponents(*hover)

    def _league(self):
        # 36 队时均分两页，每页九场。奇数队的轮空作为独立签位显示。
        per = ceil(len(self.pairs)/self.pages)
        pairs = self.pairs[per*self.page:per*(self.page+1)]
        step = 476//ceil(len(pairs)/2)
        panel(self.scene, (26, 135, 998, 485), LINE, 18)
        for i, pair in enumerate(pairs):
            x = 525 if i%2 == 0 and i == len(pairs)-1 else 275+500*(i%2)
            self._pair(pair, x, 139+step*(i//2)+step//2, step-10, i)

    def draw(self):
        self.begin()
        self.elapsed = pygame.time.get_ticks()-self.started
        self._header()
        detail = None
        if self.s.in_prelim:
            self._champions()
            note = t('32 队直通  ·  第五档 8 队争 4 席', '32 direct  ·  8 clubs from pot 5 play for 4 places')
            detail = t('附加赛胜者进入第四档','Qualifying winners join pot 4')
        elif self.s.bracket and self.s.qualifying and not self.round16:
            self._qualifying()
            n, byes = len(self.matches), len(self.byes)
            phase = prelim_name(self.s.mode)
            note = t(f'{phase} {n} 场 · 轮空 {byes} 队',
                     f'{n} {phase.lower()} '+('tie' if n == 1 else 'ties')+
                     f' · {byes} '+('bye' if byes == 1 else 'byes'))
            detail = t(f'胜者与轮空队组成 {n+byes} 队正赛', f'{n+byes} teams in the main draw')
            if self.s.ucl_rules >= 2:
                note = t('第 9–16 名次回合主场', 'Ranks 9–16 host the return leg')
                detail = t('附加赛结束后抽取十六强对阵', 'Round of 16 draw follows the play-offs')
        elif self.s.bracket:
            self._knockout()
            note = t('胜者沿签表晋级', 'Winners advance to the next round')
            if self.round16:
                note = t('前八名次回合主场', 'Top eight host the return leg')
                detail = t('胜者继承签位与主场顺序', 'Winners inherit the bracket position')
            if len(self.s.bracket[0]) == 1:
                note = t('决赛胜者获得冠军', 'The final decides the title')
        elif self.s.mode == 'groups':
            self._groups()
            direct, extra = self.s.direct, self.s.wildcards
            if not direct:
                note = t(f'成绩最好的 {extra} 个小组第一晋级', f'Top {extra} group winners qualify')
            elif direct == 1:
                note = t('每组第一名直接晋级', 'Each group winner qualifies')
            else:
                note = t(f'每组前 {direct} 名直接晋级', f'Top {direct} in each group qualify')
            if direct and extra:
                rank = ordinal(direct+1)
                detail = t(f'另取第 {direct+1} 名中成绩最好的 {extra} 队',
                           f'Plus the best {rank}-place team' if extra == 1 else
                           f'Plus the {extra} best {rank}-place teams')
        elif self.s.mode == 'swiss':
            if self.s.champions:
                self._champions()
            else:
                self._groups()
            note = t('悬停查看每轮对手', 'Hover to see each opponent')
        else:
            self._league()
            n = len(self.s.rounds)
            note = t(f'全部 {n} 轮赛程已排定', f'All {n} rounds scheduled')
        if not self.s.in_prelim and not self.s.bracket and self.s.mode in STAGED:
            n = self.s.qualified_count
            detail = (t(f'前 {n} 名晋级，前 {n//3} 名免踢{prelim_name(self.s.mode)}', f'Top {n} qualify · Top {n//3} skip the play-off')
                      if self.s.qualifying else t(f'前 {n} 名晋级淘汰赛', f'Top {n} qualify for the knockout stage'))
        panel(self.scene, (31, 645, 988, 89), LINE, 17)
        left, right = 52, 724
        if self.seeds:
            seed_star(self.scene, 62, 690, 30)
            self.text(t('种子队', 'Seeded'), 124, 690, 22, GOLD)
            pygame.draw.line(self.scene, LINE, (184, 670), (184, 710), 2)
            left = 199
        if self.pages > 1:
            self.pager(637, 690, self.page, self.pages, 'page', span=66, size=42)
            self.wheel = 'page'
            right = 536
        x, limit = (left+right)//2, right-left
        self.text(note, x, 676 if detail else 690, 23, WHITE, limit)
        if detail:
            self.text(detail, x, 706, 20, FAINT, limit)
        self.button(872, 690, 255, 56, t('进入赛事', 'Continue'), 'continue', YELLOW, 28, True)
