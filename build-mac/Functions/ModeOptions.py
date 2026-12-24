"""比赛模式中的主客场横条、优势开关和场地预览。"""
import pygame

from Functions import Config as f, Environment as e, FieldArt as art, Obstacles
from Functions.Language import tr


def arrows(pitch, mouse, left, right, y):
    """左右箭头共用同一套鼠标热区与样式。"""
    result = []
    for x, direction in ((left, -1), (right, 1)):
        rect = pygame.Rect(x-22, y-23, 44, 46)
        shade = art.YELLOW if rect.collidepoint(mouse) else art.MINT
        pygame.draw.lines(pitch, shade, False, [(x-5*direction,y-10),
                          (x+5*direction,y),(x-5*direction,y+10)], 4)
        result.append((rect, direction))
    return result


def _switch(pitch, rect, enabled, hover):
    fill = art.MINT if enabled else (63,91,116)
    ink = art.NAVY if enabled else art.WHITE
    art.panel(pitch, rect, art.YELLOW if hover else None, 20, fill)
    x, y = rect.center
    pygame.draw.circle(pitch, ink, (x+(26 if enabled else -26),y), 13)
    art.label(pitch, tr("YES" if enabled else "NO"), (x+(-14 if enabled else 14),y), 21, ink, 47)


class PitchOptions:
    venue_row = pygame.Rect(170, 94, 710, 76)
    bar = pygame.Rect(332, 109, 206, 46)
    switch = pygame.Rect(767, 112, 94, 40)
    pitch_card = pygame.Rect(170, 316, 710, 148)
    preview = pygame.Rect(678, 322, 196, 136)

    def __init__(self):
        self.drag = None
        self.editor = None
        self.first_host = 0
        self.tabs = []
        self.rows = []
        self.venues = (1, 0, 2)

    def view(self, mode):
        """只有分配了主场的两回合比赛才使用两套场地。"""
        first = f.first_host() if mode=="HomeAway" else 0
        if first != self.first_host:
            # 切换先主场的球队时预览新的首回合，已选的场地始终跟随球员。
            self.first_host = first
            self.editor = first or None
        if self.editor:
            return f.home_field(self.editor,e.bgnum)
        return e.bgnum, f.obstacle_layout

    def _home_tabs(self,pitch,mouse,duration):
        art.panel(pitch,(170,256,710,52),art.RIM,16)
        art.label(pitch,f'2 × {duration or f.gamespan}"',(525,282),23,art.ICE,115)
        for leg,player in enumerate((self.first_host,3-self.first_host),1):
            x = 321 if leg==1 else 729
            rect = pygame.Rect(x-141,262,282,40)
            selected = player == self.editor
            hover = rect.collidepoint(mouse)
            fill = art.MINT if selected else (34,63,89)
            ink = art.NAVY if selected else art.WHITE
            edge = art.GOLD if hover else None if selected else art.RIM
            art.panel(pitch,rect,edge,11,fill)
            # 圆点表示正在编辑的主场，右侧标明所属回合。
            pygame.draw.circle(pitch,ink,(x-117,282),9,2)
            if selected:
                pygame.draw.circle(pitch,ink,(x-117,282),5)
            art.label(pitch,tr("P{} home",player),(x-34,282),24,ink,124)
            pygame.draw.line(pitch,art.NAVY if selected else art.RIM,(x+34,271),(x+34,293))
            art.label(pitch,tr("Leg {}",leg),(x+86,282),19,ink,87)
            self.tabs.append((rect,player))

    def draw(self, pitch, mouse, mode=None, duration=None):
        bg, index = self.view(mode)
        home = self.first_host or f.home_side
        self.venues = (1, 2) if self.editor and (f.away_goals or f.away_goals_extra) else (1, 0, 2)
        art.panel(pitch, self.venue_row, art.RIM, 18)
        y = self.venue_row.centery
        art.label(pitch, tr("Leg {}",1) if self.editor else tr("Venue"), (232,y), 26, art.WHITE, 104)
        self.venue_arrows = arrows(pitch, mouse, 307, 563, y)
        art.panel(pitch, self.bar, None, 11, (26,53,81))
        if home:
            for side, x in ((1,385), (2,485)):
                host = side == home
                role = tr("Home" if host else "Away")
                art.label(pitch, f"P{side} {role}", (x,y), 22, art.GOLD if host else art.ICE, 93)
            pygame.draw.line(pitch,art.RIM,(435,y-11),(435,y+11))
        else:
            art.label(pitch, tr("Neutral"), self.bar.center, 24, art.MINT, 190)
        pygame.draw.line(pitch, (54,82,108), (590,y-21), (590,y+21), 2)
        art.label(pitch, tr("Home advantage"), (679,y), 25, art.WHITE, 153)
        _switch(pitch, self.switch, f.home_advantage, self.switch.collidepoint(mouse))

        self.tabs = []
        self.rows = []
        art.panel(pitch, self.pitch_card, art.RIM, 18)
        if self.editor:
            self._home_tabs(pitch,mouse,duration)
            self._row(pitch,mouse,"Stadium",389,tr("Day {}" if bg%2 else "Night {}",(bg+1)//2))
            size_y, obstacle_y = 342, 436
        else:
            size_y, obstacle_y = 353, 425

        label = tr(("Small","Standard","Large")[f.pitch_sizes.index(f.pitch_scale)])
        self._row(pitch,mouse,"Pitch size",size_y,f"{label}  {f.pitch_scale:.0%}")
        hint = None
        if Obstacles.is_open(index):
            hint = tr("Out of play counts as a miss" if mode=="Penalty" else "Kick off if the ball goes out")
        self._row(pitch,mouse,"Obstacles",obstacle_y,tr(Obstacles.NAMES[index]),hint,index)
        for y in ((365,412) if self.editor else (389,)):
            pygame.draw.line(pitch,(54,82,108),(192,y),(657,y))
        pygame.draw.line(pitch,(54,82,108),(673,333),(673,447))
        mini = pygame.Rect(0,0,round(150*f.pitch_scale),round(93*f.pitch_scale))
        mini.center = self.preview.center
        Obstacles.preview(pitch,mini,index)

    def _row(self,pitch,mouse,kind,y,value,hint=None,index=0):
        art.label(pitch,tr(kind),(260,y-9 if index else y),23,art.WHITE,154)
        if index:
            art.label(pitch,f"{index} / {len(Obstacles.NAMES)-1}",(260,y+12),16,art.ICE)
        art.label(pitch,value,(503,y-10 if hint else y),23,art.GOLD,220)
        if hint:
            art.label(pitch,hint,(503,y+12),16,art.ICE,226)
        bounds = pygame.Rect(171,y-23 if self.editor else y-35,500,46 if self.editor else 70)
        self.rows.append((kind,bounds,arrows(pitch,mouse,366,639,y)))

    def _venue_index(self):
        return self.venues.index(f.first_host() if self.editor else f.home_side)

    def select_venue(self, x):
        start, index = self.drag
        index = max(0, min(len(self.venues)-1, index + round((x-start)/64)))
        f.home_side = self.venues[index]

    def step(self, point, delta):
        if self.venue_row.collidepoint(point):
            f.home_side = self.venues[(self._venue_index()+delta) % len(self.venues)]
            return True
        if any(rect.collidepoint(point) for rect,_ in self.tabs):
            if delta:
                self.editor = 3-self.editor
            return True
        for kind, bounds, _ in self.rows:
            if not bounds.collidepoint(point) and not (kind=="Obstacles" and self.preview.collidepoint(point)):
                continue
            if kind == "Pitch size":
                i = f.pitch_sizes.index(f.pitch_scale)
                f.pitch_scale = f.pitch_sizes[(i+delta) % len(f.pitch_sizes)]
            elif self.editor:
                bg,index = f.home_field(self.editor,e.bgnum)
                if kind == "Stadium":
                    f.home_backgrounds[self.editor-1] = (bg-1+delta) % e.bgtotal + 1
                else:
                    f.home_layouts[self.editor-1] = (index+delta) % len(Obstacles.NAMES)
            else:
                f.obstacle_layout = (f.obstacle_layout+delta) % len(Obstacles.NAMES)
            return True
        return False

    def click(self, point):
        self.drag = None
        if self.bar.collidepoint(point):
            self.drag = point[0], self._venue_index()
        elif self.switch.collidepoint(point):
            f.home_advantage = not f.home_advantage
        else:
            for rect,player in self.tabs:
                if rect.collidepoint(point):
                    self.editor = player
                    return
            for controls in (self.venue_arrows, *(row[2] for row in self.rows)):
                for rect,delta in controls:
                    if rect.collidepoint(point):
                        self.step(point,delta)
                        return
