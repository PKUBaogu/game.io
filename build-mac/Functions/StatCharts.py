"""统计窗口里的横向分布和射门落点。只读比赛快照。"""
import math
from collections import defaultdict
from functools import lru_cache
from itertools import chain
from typing import NamedTuple

import pygame

from Functions import Button as u, Character as ch, Config as f, Environment as e, FieldArt as art, Obstacles
from Functions.Language import tr
from Functions.GroundRules import WIDTHS
from Functions.MatchData import PitchState


VIEWS = ("Overview", "Ball's position", "Players' position", "Shot map")
PENALTY_MAP = "Penalty shot map"
GRID = (45, 70, 94)
SUBTLE = (178, 205, 222)
MISS_GRAY = (193, 197, 202)
HEADER_RADIUS = 4
HEADER_RING = HEADER_RADIUS + 3


def _brightness(color):
    # 与场上球员名牌的亮度权重一致。
    r,g,b = color[:3]
    return 0.25*r + 0.64*g + 0.11*b


def _colors(data):
    a, b = art.accent(data.col1), art.accent(data.col2)
    # 两队主色相近时，优先采用球衣上的另一种标志色区分曲线。
    if math.dist(a,b) < 65 and getattr(data, "players", None):
        for index in (1, 0):
            second = getattr(data.players[index], "secondary", ())
            if second:
                pair = (a, art.accent(second)) if index else (art.accent(second), b)
                if math.dist(*pair) >= 65:
                    return pair
    if math.dist(a,b) < 65:
        # 用球员原色判断深浅，避免深色经过名牌提亮后被当作浅色。
        # 只混入白或黑，保留球员色相，并给深蓝背景上的小圆点留足亮度。
        if _brightness(data.col1) < 145:
            b = art.mix(b,(255,255,255),0.65)
        else:
            target = max(122, _brightness(a)-70)
            b = art.mix(b,(0,0,0),1-target/_brightness(b))
    return a,b


def _goal_name(side):
    return tr(f"P{side} goal").replace(f"P{side}", f.side_label(side))


def _histogram(scene,view,data):
    players = view=="Players' position"
    series = (data.p1_bins,data.p2_bins) if players else (data.ball_bins,)
    colors = _colors(data) if players else (art.MINT,)
    left,top,height,step = 125,334,232,8
    right = left+100*step
    base = top+height
    peak = max(map(sum,zip(*series)))
    # 将纵轴上限向上取整到 4 个等距刻度。
    unit = 10**math.floor(math.log10(max(0.01,peak/4)))
    tick = max(unit,math.ceil(peak/4/unit)*unit)
    art.label(scene,tr('Time (")'),(150,300),20,SUBTLE)
    names = tuple(p.display_name for p in getattr(data,"players",(ch.p1,ch.p2))) if players else (tr("Ball"),)
    duplicate = players and names[0] == names[1]
    hover_names = tuple(f"{f.side_label(i)}  {name}" for i,name in enumerate(names,1)) if duplicate else names
    for side,(x,name,ink) in enumerate(zip((390,740) if players else (890,), names, colors), 1):
        width = min(240, u.GameFont(f.font,22).size(name)[0] + (46 if duplicate else 0))
        pygame.draw.rect(scene,ink,(x-width//2-20,293,14,14),border_radius=4)
        if duplicate:
            art.player_line(scene, f.side_label(side), name, (x+6,300),22,ink,240)
        else:
            art.label(scene,name,(x+6,300),22,ink,240)
    for i in range(5):
        y = base-i*height//4
        pygame.draw.line(scene,GRID,(left,y),(right,y))
        art.label(scene,f"{i*tick:g}",(93,y),16,SUBTLE,55)
    # 两门线定为 -1、+1，横轴两端仍保留门后可活动区域。
    bar1,bar2 = e.goal_posts(getattr(data,"pitch_zoom",f.pitch_zoom()))
    mid, half = (bar1+bar2)/2, (bar2-bar1)/2
    def axis(pixel):
        return left+round(pixel*(right-left)/e.pitch_width)

    for pixel,key in ((bar1,_goal_name(1)),(mid,tr("Midfield")),(bar2,_goal_name(2))):
        x = axis(pixel)
        for y in range(top,base,8):
            pygame.draw.line(scene,art.RIM,(x,y),(x,y+3))
        art.label(scene,key,(x,625),18,SUBTLE,165)
    for i in range(math.ceil(-mid*5/half), math.floor((e.pitch_width-mid)*5/half)+1):
        art.label(scene,f"{i/5:g}",(axis(mid+i*half/5),590),16,SUBTLE)
    hover = []
    for i,values in enumerate(zip(*series)):
        x,y = left+i*step,base
        # 按累计时间缩放，两人都有采样时为每层至少留一个像素。
        cumulative = 0
        for j,(seconds,ink) in enumerate(zip(values,colors)):
            if not seconds:
                continue
            cumulative += seconds
            new_y = max(top,min(y-1,base-round(height*cumulative/(4*tick))))
            if players and j==0 and values[1]:
                new_y = max(top+1,new_y)
            pygame.draw.rect(scene,ink,(x+1,new_y,step-1,y-new_y))
            y = new_y
        low = (i*e.pitch_width/100-mid)/half
        high = ((i+1)*e.pitch_width/100-mid)/half
        info = f'{low:.2f} ~ {high:.2f}'
        for name,seconds in zip(hover_names,values):
            info += f'    {name}  {seconds:.2f}"'
        hover.append((pygame.Rect(x,top,step,height),info))
    return hover


def _shot_label(shot, players, *, uncredited=False, shootout=False):
    def seconds(value):
        if f.mode0=="Free":
            return f"{value:.1f}".removesuffix(".0")
        return str(math.ceil(value))

    own_by = getattr(shot, "own_by", None)
    player = own_by or shot.player
    fields = [f"{f.side_label(player)}  {players[player-1].display_name}"]
    if shootout or getattr(shot,"shootout",False):
        fields.extend([tr("Kick {}",int(shot.time)),tr("Scored" if shot.goal is not None else "Missed")])
        return "   ".join(fields)
    if shot.leg:
        fields.append(tr("Extra Time") if shot.leg==3 else tr("Leg {}",shot.leg))
    if shot.goal is not None:
        penalty = getattr(shot,"penalty",False)
        kind = "Header" if getattr(shot,"header",False) else "Shot goal"
        if penalty or uncredited or own_by:
            kind = "Goal"
        suffix = " (OG)" if own_by else " (P)" if penalty else ""
        fields.append(f'{tr(kind)} {seconds(shot.goal)}"{suffix}')
    else:
        fields.append(f'{tr("Shot")} {seconds(shot.time)}"')
    return "   ".join(fields)


def _marker(scene,x,y,shots,headers=()):
    # 头球使用实心菱形。若同格还有脚射，将圆点放在菱形右下角，保留中心色。
    if headers:
        r = HEADER_RADIUS
        top, bottom = (x,y-r), (x,y+r)
        pygame.draw.polygon(scene,headers[0],(top,(x-r,y),bottom,(x+r,y)))
        if len(headers)>1:
            pygame.draw.polygon(scene,headers[1],(top,(x+r,y),bottom))
    if shots:
        if headers:
            x += HEADER_RADIUS
            y += HEADER_RADIUS
        r = 3 if headers else 4
        pygame.draw.circle(scene,art.NAVY,(x,y),r+1)
        pygame.draw.circle(scene,shots[0],(x,y),r)
        if len(shots)>1:
            pygame.draw.circle(scene,shots[1],(x,y),r,draw_top_right=True,draw_bottom_right=True)


SHOT_FIELD = pygame.Rect(225,315,600,300)


def _default_pitch(entries, fallback):
    """多条记录用同一场地时显示该场地，否则使用本场基础设置。"""
    states = {getattr(record, "pitch", None) or fallback for record in entries}
    return states.pop() if len(states)==1 else fallback


@lru_cache(maxsize=8)
def _pitch_image(state):
    # 遮罩与比赛共用场地几何，按射门图的横纵比例分别缩放。
    w, h = SHOT_FIELD.size
    field = pygame.Surface((w,h))
    field.fill((51,94,116))
    for i in range(100):
        pygame.draw.line(field,(75,121,141) if i%10==0 else (57,101,122),(i*6,0),(i*6,h))
    for j in range(50):
        pygame.draw.line(field,(75,121,141) if j%10==0 else (57,101,122),(0,j*6),(w,j*6))
    pygame.draw.line(field,art.RIM,(w//2,0),(w//2,h))

    def point(x,y):
        return round(x*w/e.pitch_width), round(y*h/e.ground)

    mask = pygame.Surface((w,h),pygame.SRCALPHA)
    def block(points, color):
        pygame.draw.polygon(mask,color,[point(x,y) for x,y in points])

    def circle(x,y,r, color):
        a,b = point(x-r,y-r)
        c,d = point(x+r,y+r)
        pygame.draw.ellipse(mask,color,(a,b,c-a+1,d-b+1))

    wall = Obstacles.NAVY
    for width,height,x,y in Obstacles.walls(0,state.open_ceiling):
        a,b = point(x,y)
        c,d = point(x+width,y+height)
        pygame.draw.rect(mask,wall,(a,b,c-a,d-b))

    ramp = state.slope
    if ramp:
        block(ramp.points,(76,195,157,97))
    def floor_at(x):
        return ramp.rest_y(x) if ramp else e.ground
    frames = []
    for side,scale in enumerate(state.scales,1):
        bar = e.goal_posts(state.zoom)[side-1]
        height,radius,top,_,_ = e.goal_geometry(side,scale,ramp,state.zoom)
        circle(bar,top+radius,radius,(212,230,245,176))
        x,y = point(bar,top)
        bottom = point(bar,top+height)[1]
        frames.append((0 if side==1 else x, y, x if side==1 else w-x, bottom-y))

    # 地块是地面触发区。只沿草坪画出实际宽度，不把上方的空中区域标为障碍。
    colors = {"Pit": (2,7,17,204), "Mud": (230,146,87,165), "Pond": (112,212,247,164)}
    for tag,center in state.patches:
        radius = WIDTHS[tag]/2
        xs = [center-radius+i for i in range(WIDTHS[tag]+1)]
        block([(x,floor_at(x)-15) for x in xs]+[(x,floor_at(x)) for x in reversed(xs)],colors[tag])
    if state.streaker:
        circle(*state.streaker,(191,166,240,125))
    field.blit(mask,(0,0))
    xs = [0,e.pitch_width/2,e.pitch_width]
    if ramp:
        xs.append(ramp.points[1][0])
    surface = [point(x,floor_at(x)) for x in sorted(xs)]
    pygame.draw.lines(field,art.MINT,False,[(x,y-1) for x,y in surface],2)
    for frame in frames:
        pygame.draw.rect(field, art.RIM, frame, 2)
    # 和实战一样，只显示斜板、圆形、顶棚和两个上角的色块，球门处保留门框示意线。
    obstacle_layer = Obstacles.scaled_layer(state.obstacles,state.boards,state.ceiling_drop,
                                            state.open_ceiling,(w,h))
    field.blit(obstacle_layer,(0,0))
    return field


def _endpoint(scene, point, scored=True):
    pygame.draw.circle(scene,art.NAVY,point,5 if scored else 4)
    pygame.draw.circle(scene,art.YELLOW if scored else MISS_GRAY,point,3 if scored else 2)


class _Trail(NamedTuple):
    origin: tuple | None
    points: list
    row: tuple
    pitch: PitchState
    scored: bool
    record: object = None


def _path_layer(trails, bright):
    # 先铺灰线，再画进球。灰线稍宽，重合的低平球也能看见灰色边缘。
    field = SHOT_FIELD
    layer = pygame.Surface((field.width*2,field.height*2),pygame.SRCALPHA)
    ordered = sorted(trails, key=lambda t:t.scored)
    background = art.YELLOW if ordered and ordered[0].scored else MISS_GRAY
    layer.fill((*background,0))
    for trail in ordered:
        if len(trail.points)<2:
            continue
        ink = art.YELLOW if trail.scored else MISS_GRAY
        # 常态仅留下淡线，悬停时再以原色加粗当前选中的路径。
        alpha = 255 if bright else (47 if trail.scored else 55)
        width = (6 if trail.scored else 8) if bright else (3 if trail.scored else 4)
        line = [(round((x-field.left)*2),round((y-field.top)*2)) for x,y in trail.points]
        pygame.draw.lines(layer,(*ink,alpha),False,line,width)
    return pygame.transform.smoothscale(layer,field.size)


class ShotHits(list):
    """从射门点、轨迹或终点查找对应的射门记录。罚失终点单独索引，不计作过线。"""
    TILE = 24
    REACH = 5

    def __init__(self, base, overview):
        super().__init__()
        self.base = base
        self.overview = overview
        self.cells = {}
        self.goals = {}
        self.lines = None
        self.markers = []
        self.starts = defaultdict(list)
        self.ends = defaultdict(list)
        self.stops = defaultdict(list)
        self.segments = defaultdict(list)
        self.selected = None

    def add_cell(self, rect, rows, group, *, shootout=False):
        self.append((rect,rows))
        self.cells[rect.center] = _default_pitch(group, self.base)
        for shot,row in zip(group,rows):
            scored = shot.goal is not None
            if scored:
                self.goals.setdefault(rect.center, shot)
            if (scored or shootout) and getattr(shot,"path",()):
                self.add_path(rect.center,shot.path,row,getattr(shot,"pitch",None),
                              scored=scored,record=shot)

    def add_path(self, origin, path, row, pitch, *, scored=True, record=None):
        if not path:
            return
        field = SHOT_FIELD
        points = [(field.left+x*field.width/e.pitch_width,field.top+y*field.height/e.ground)
                  for x,y in path]
        # 开顶点球要等整球出界才判罚失。原始记录保留负坐标，图上将终点标在上沿内侧，
        # 为终点高亮圈预留七像素，避免灰色轨迹和悬停命中区域跑到图例上。
        if not scored and path[-1][1]<0:
            edge = field.top+7
            x,y = points.pop()
            while points and points[-1][1]<edge:
                x,y = points.pop()
            if points:
                u,v = points[-1]
                x += (u-x)*(edge-y)/(v-y)
            points.append((x,edge))
        trail = _Trail(origin, points, row, pitch or self.base, scored, record)
        self.starts[origin].append(trail)
        ends = self.ends if scored else self.stops
        ends[tuple(map(round,points[-1]))].append(trail)
        # 分块索引在切换统计页时构建一次，鼠标移动时只查附近线段。
        for (x,y),(u,v) in zip(points,points[1:]):
            dx,dy = u-x,v-y
            length2 = dx*dx+dy*dy
            if not length2:
                continue
            segment = x,y,dx,dy,length2,trail
            for i in self._tiles(x,u):
                for j in self._tiles(y,v):
                    self.segments[i,j].append(segment)

    def _tiles(self,a,b):
        return range(math.floor((min(a,b)-self.REACH)/self.TILE),
                     math.floor((max(a,b)+self.REACH)/self.TILE)+1)

    def pick(self, mouse, hit):
        # 触球点和终点优先于线。共用起点时可沿某条线单独查看该球。
        end = min(chain(self.ends,self.stops),key=lambda p:math.dist(p,mouse),default=None)
        if end and math.dist(end,mouse)<=7 and (not hit or math.dist(end,mouse)<math.dist(hit[0].center,mouse)):
            trails = self.ends.get(end,[]) + self.stops.get(end,[])
            return (pygame.Rect(end[0]-7,end[1]-7,15,15),[t.row for t in trails]),trails
        if hit:
            return hit,self.starts.get(hit[0].center,())
        mx,my = mouse
        best = self.REACH**2
        chosen = None
        for x,y,dx,dy,length2,trail in self.segments.get((mx//self.TILE,my//self.TILE),()):
            t = min(1,max(0,((mx-x)*dx+(my-y)*dy)/length2))
            dist2 = (x+t*dx-mx)**2+(y+t*dy-my)**2
            if dist2 < best or (dist2 == best and (chosen is None or (trail.scored and not chosen.scored))):
                best,chosen = dist2,trail
        if chosen:
            return (pygame.Rect(mx,my,1,1),[chosen.row]),[chosen]
        return None,()

    @staticmethod
    def chosen_row(rows, trails, position=None):
        # 多条线汇于同一点时优先展示首个进球，滚轮允许逐个选择，包含同路的点球。
        if position is not None:
            return max(0,min(position,len(rows)-1))
        first = next((trail.row for trail in trails if trail.scored),None)
        return next((i for i,row in enumerate(rows) if row is first),0)

    def goal_at(self, pos, scroll=None):
        """与悬停高亮共用落点、终点和路径命中规则，返回原始进球记录。"""
        cell = min((hit for hit in self if hit[0].collidepoint(pos)),
                   key=lambda hit: math.dist(pos, hit[0].center), default=None)
        hit, trails = self.pick(pos, cell)
        if hit and len(hit[1])>1 and trails:
            rect, rows = hit
            choice = rows[self.chosen_row(rows,trails,(scroll or {}).get(rect.center))]
            return next((t.record for t in trails if t.scored and t.row is choice),None)
        if cell is not None and hit is cell:
            return self.goals.get(cell[0].center)
        return next((trail.record for trail in trails if trail.scored), None)

    def paint(self, scene, selected=(), cell=None):
        # 多球共享一张图时，悬停能还原该球当时的斜坡、门高和地块。
        state = self.overview
        if selected:
            states = {trail.pitch for trail in selected}
            state = states.pop() if len(states)==1 else self.overview
        elif cell is not None:
            state = self.cells.get(cell,self.overview)
            if state==self.overview:
                return
        if self.starts and self.lines is None:
            trails = (t for group in self.starts.values() for t in group)
            self.lines = _path_layer(trails,False)
        if (not selected and cell is None) or state != self.overview:
            scene.blit(_pitch_image(state),SHOT_FIELD)
            if self.lines is not None:
                scene.blit(self.lines,SHOT_FIELD)
        if selected:
            if selected!=self.selected:
                self.selected = selected
                self.bright = _path_layer(selected,True)
            scene.blit(self.bright,SHOT_FIELD)
        for point in self.stops:
            _endpoint(scene,point,False)
        for point in self.ends:
            _endpoint(scene,point)
        for x,y,shots,headers,r in self.markers:
            if r:
                pygame.draw.circle(scene,art.GOLD,(x,y),r,2)
        for x,y,shots,headers,r in self.markers:
            _marker(scene,x,y,shots,headers)
        for trail in selected:
            origin,points = trail.origin,trail.points
            end = tuple(map(round,points[-1]))
            if origin is not None:
                pygame.draw.circle(scene,art.WHITE,origin,13,2)
            elif len(points)>1:
                pygame.draw.circle(scene,art.WHITE,tuple(map(round,points[0])),6,2)
            pygame.draw.circle(scene,art.WHITE,end,7,2)
            _endpoint(scene,end,trail.scored)


def _shot_map(scene,data,*,shootout=False):
    records = data.penalty_shots if shootout else data.shots
    colors = _colors(data)
    players = getattr(data,"players",(ch.p1,ch.p2))
    # 头球仅在得分后进入落点图，单列以免改变射门次数和转化率。
    headers = [s for s in records if getattr(s,"header",False)]
    attempts = [s for s in records if not getattr(s,"header",False)]
    # 每格 6×6 像素，x 向右，y 自顶部向下，底边为地面。
    field = SHOT_FIELD
    base = PitchState(tuple(getattr(data,"goal_scales",f.pitch_goals())),
                      zoom=getattr(data,"pitch_zoom",f.pitch_zoom()),
                      obstacles=getattr(data,"obstacles",()), boards=getattr(data,"boards",()),
                      ceiling_drop=getattr(data,"ceiling_drop",0),
                      open_ceiling=getattr(data,"open_ceiling",False))
    other_goals = () if shootout else getattr(data,"other_goals",())
    show_header = bool(headers) or any(getattr(g,"header",False) for g in other_goals)
    hover = ShotHits(base, _default_pitch((*records,*other_goals),base))
    for side,ink in enumerate(colors,1):
        x = 140 if side==1 else 910
        width = round(e.goal_posts(base.zoom)[0]/e.pitch_width*field.width)
        left = field.left if side==1 else field.right-width
        art.label(scene,_goal_name(side),(left+width//2,635),18,SUBTLE,114)
        taken = [shot for shot in attempts if shot.player==side]
        goals = sum(shot.goal is not None for shot in taken)
        art.player_tag(scene,f.side_label(side),(x,317),29,ink=ink)
        art.label(scene,players[side-1].display_name,(x,346),23,ink,144)
        rate = f"{goals/len(taken):.0%}" if taken else "–"
        if shootout:
            rows = [("Kicks taken",len(taken)), ("Scored",goals),
                    ("Misses",len(taken)-goals), ("Conversion",rate)]
        else:
            rows = [("Attempts",len(taken)), ("Shot goals" if headers or other_goals else "Goals",goals),
                    ("Shot conversion",rate)]
            if headers:
                rows.append(("Headers",sum(s.player==side for s in headers)))
        compact = len(rows)==4
        for i,(key,value) in enumerate(rows):
            y = 382+i*67 if compact else 390+i*84
            art.label(scene,tr(key),(x,y),18,SUBTLE,144)
            art.label(scene,value,(x,y+(29 if compact else 35)),26 if compact else 30,ink,144)
    legend = ("Shot","Goal","Header") if show_header else ("Shot","Goal")
    for i,key in enumerate(legend):
        if shootout:
            title = tr("Missed" if key=="Shot" else "Scored")
        else:
            title = tr(key)
        width = min(158,u.GameFont(f.font,19).size(title)[0])
        cx = 525 + (2*i+1-len(legend))*(89 if show_header else 68)
        x = cx-width//2-12
        if shootout:
            ink = MISS_GRAY if key=="Shot" else art.YELLOW
            pygame.draw.line(scene,ink,(x-19,293),(x+2,293),2)
            _endpoint(scene,(x+2,293),key!="Shot")
            art.label(scene,title,(cx+12,293),19,ink,158)
            continue
        if key!="Shot":
            pygame.draw.circle(scene,art.GOLD,(x,293),HEADER_RING if key=="Header" else 8,2)
        if key=="Header":
            _marker(scene,x,293,(),(art.WHITE,))
        else:
            _marker(scene,x,293,(art.WHITE,))
        art.label(scene,title,(cx+12,293),19,art.WHITE if key=="Shot" else art.YELLOW,158)
    cells = defaultdict(list)
    for shot in records:
        # 乌龙的那一脚仍计入尝试次数，但同一落点只显示一次带进球时间的提示。
        if not getattr(shot,"own_goal",False):
            cells[shot.x,shot.y].append(shot)
    for goal in other_goals:
        if getattr(goal,"origin",None) is not None:
            cells[goal.origin].append(goal)
        else:
            row = _shot_label(goal,players,uncredited=True), art.YELLOW
            hover.add_path(None,goal.path,row,getattr(goal,"pitch",None),record=goal)
    for (i,j),group in cells.items():
        x,y = field.left+6*i+3,field.top+6*j+3
        shots = sorted({getattr(s,"own_by",None) or s.player for s in group if not getattr(s,"header",False)})
        heads = sorted({getattr(s,"own_by",None) or s.player for s in group if getattr(s,"header",False)})
        goal = any(s.goal is not None for s in group)
        radius = 11 if shots and heads else HEADER_RING if heads else 8
        hover.markers.append((x,y,[colors[p-1] for p in shots],[colors[p-1] for p in heads],
                              radius if goal else 0))
        # 点球往往从同一格罚出，提示按双方实际主罚顺序列出。
        if not shootout:
            group.sort(key=lambda s:s.goal is None)
        rows = [(_shot_label(shot,players,shootout=shootout), art.YELLOW if shot.goal is not None else art.WHITE)
                for shot in group]
        hover.add_cell(pygame.Rect(x-8,y-8,17,17),rows,group,shootout=shootout)
    hover.paint(scene)
    if not records and not hover.ends:
        art.panel(scene,(413,442,224,46),None)
        art.label(scene,tr("No kicks yet" if shootout else "No shots yet"),field.center,22,SUBTLE)
    elif shootout:
        art.label(scene,tr("Hover for kick details and goal replays."),(525,635),17,SUBTLE,394)
    elif hover.ends:
        hint = tr("Hover to replay. Click to enlarge.")
        width = min(350,u.GameFont(f.font,17).size(hint)[0])
        x = 535-width//2-12
        pygame.draw.line(scene,art.YELLOW,(x-24,635),(x,635),2)
        _endpoint(scene,(x,635))
        art.label(scene,hint,(535,635),17,SUBTLE,350)
    else:
        hint = "Hover over a marker to see its time." if headers else "Hover over a shot to see its time."
        art.label(scene,tr(hint),(525,635),17,SUBTLE,394)
    return hover


def draw(scene,view,data):
    art.panel(scene,(55,270,940,382))
    if view in ("Ball's position", "Players' position"):
        return _histogram(scene,view,data)
    return _shot_map(scene,data,shootout=view==PENALTY_MAP)
