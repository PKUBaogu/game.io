"""中场和赛后共用的统计视图。中场读取独立快照，赛后读取比赛结算数据。"""
import math
from bisect import bisect_left, bisect_right
from itertools import chain
import sys
import pygame
from Functions import Character as ch, Config as f, Environment as e, Ball, Items
from Functions import Display as display, FieldArt as art, HomeBadge, Language, GoalReplay
from Functions import StatCharts as charts, Slider
from Functions.Language import tr


score1 = score2 = 0
scorelist1, scorelist2 = [], []
img1, img2 = ch.p1list[0], ch.p2list[0]
col1, col2 = ch.p1.col, ch.p2.col
ballhalf1 = ballhalf2 = playerhalf1 = playerhalf2 = 0
dist1 = dist2 = jump1 = jump2 = touch1 = touch2 = 0
att1 = att2 = headers1 = headers2 = hitbar1 = hitbar2 = 0
ic1, ic2, ict1, ict2 = [], [], [], []
pen1, pen2 = [], []
leg, leg_break, legs = 0, False, [None, None]
home_player = 0
away_winner = 0
extra_score = None
periods = ()
ball_bins, p1_bins, p2_bins = ([0.0]*100 for _ in range(3))
shots = []
penalty_shots = []

_FINAL = sys.modules[__name__]
ROUNDS = 13
LEFT, RIGHT = 293, 952
EVENT_PANEL = pygame.Rect(55,270,940,168)
EVENT_GAP = 48
PINK = (255,113,111)


def _percent(value, total):
    return min(100, max(0, int(value*100/total+0.5))) if total>0 else 0


def _header_count(data, side):
    count = getattr(data, f"headers{side}", None)
    if count is not None:
        return count
    # 兼容只有进球事件的旧统计快照。
    return sum(getattr(t, "header", False) for t in getattr(data, f"scorelist{side}", ()))


def _rows(data=_FINAL):
    if f.mode0 == "Penalty":
        n1, n2 = len(data.pen1), len(data.pen2)
        return [
            ("Kicks taken", n1, n2, ""),
            ("Scored", sum(data.pen1), sum(data.pen2), ""),
            ("Misses", n1-sum(data.pen1), n2-sum(data.pen2), ""),
            ("Conversion", _percent(sum(data.pen1),n1), _percent(sum(data.pen2),n2), "%"),
        ]
    # 使用实际记录的场上时间，抢分赛不依赖计时赛设置的时长。
    total = data.ballhalf1+data.ballhalf2
    share = _percent(data.ballhalf1, total)
    return [
        ("Ball in Opp's half", share, 100-share if total else 0, "%"),
        ("Player in Opp's half", _percent(data.playerhalf1,total), _percent(data.playerhalf2,total), "%"),
        ("Distance Covered", int(data.dist1), int(data.dist2), ""),
        ("Jumps", data.jump1, data.jump2, ""),
        ("Touches", data.touch1, data.touch2, ""),
        ("Attempts", data.att1, data.att2, ""),
        ("Headers", _header_count(data,1), _header_count(data,2), ""),
        ("Hit Bars", data.hitbar1, data.hitbar2, ""),
    ]


def _star(scene, x, y):
    points = []
    for i in range(10):
        a = i*math.pi/5-math.pi/2
        r = 9 if i%2==0 else 4
        points.append((x+math.cos(a)*r, y+math.sin(a)*r))
    pygame.draw.polygon(scene, art.GOLD, points)


def _metrics(scene, data=_FINAL, extended=False):
    rows = _rows(data)
    top = 470 if f.mode0=="Penalty" else EVENT_PANEL.bottom+11 if extended else 416
    art.panel(scene,(55,top,940,652-top))
    spacing = (646-top-6)/len(rows)
    for i,(name,a,b,suffix) in enumerate(rows):
        y = round(top+6+spacing*(i+0.5))
        if i%2:
            pygame.draw.rect(scene, (18,42,67),(64,y-int(spacing/2),922,int(spacing)),border_radius=9)
        art.label(scene,tr(name),(525,y),21,art.WHITE,302)
        peak = 100 if suffix else max(a,b,1)
        for sign,value,other,col in ((-1,a,b,data.col1),(1,b,a,data.col2)):
            ink = art.accent(col)
            art.label(scene,f"{value}{suffix}",(525+sign*398,y),25,ink,95)
            start = 525+sign*162
            full = 169
            length = round(full*value/peak)
            pygame.draw.rect(scene,(45,66,91),(min(start,start+sign*full),y-5,full,10),border_radius=5)
            if length:
                pygame.draw.rect(scene,ink,(min(start,start+sign*length),y-5,length,10),border_radius=5)
            if value>other and name not in ("Kicks taken","Misses"):
                _star(scene,525+sign*447,y)


def _seconds(value):
    return f'{int(value)}"'


def _marker_time(seconds):
    # 奇数时长的中场会落在半秒处。
    return f'{seconds:.1f}'.removesuffix('.0') + '"'


def _period_title(period):
    if period is None:
        return tr("All periods")
    return tr("Extra Time") if period.leg == 3 else tr("Leg {}",period.leg)


def _header(scene, combined, data=_FINAL, period=None, *, shootout=False, overview=True):
    interim = data is not _FINAL
    title = "First leg complete" if data.leg_break else "Half-time stats" if interim else "Statistics"
    art.label(scene,tr(title),(525,36),50,art.YELLOW,438)
    stage = getattr(f.fixture, "stage", "")
    result = winner = ""
    # 只在终场全场统计显示决胜方式，不能把中场领先或单回合比分当作晋级。
    if not interim and not data.leg_break and period is None and data.score1 != data.score2:
        winner = f.side_label(1 if data.score1 > data.score2 else 2)
        if f.mode == "Penalty":
            result = tr("{} wins on penalties", winner)
        elif f.et:
            result = tr("{} wins after extra time", winner)
    for x,text,ink,who in ((174,stage,art.MINT,""),(876,result,art.GOLD,winner)):
        if text and who in ("P1","P2"):
            art.player_line(scene, who, text.removeprefix(who).lstrip(), (x,36), 22, ink, 247)
        elif text:
            art.label(scene,text,(x,36),24,ink,247)
        else:
            pygame.draw.line(scene,art.YELLOW,(x,36),(x+116 if x<525 else x-116,36),3)
    if f.mode0=="HomeAway":
        parts = [tr("Home & Away")]
        for i, result in enumerate(data.legs, 1):
            score = f"{result[0]} - {result[1]}" if result is not None else "–"
            parts.append(f"{tr('Leg {}',i)}   {score}")
        if data.extra_score is not None:
            a,b = data.extra_score
            parts.append(f"{tr('Extra Time')}   {a} - {b}")
        mode = "   |   ".join(parts)
    elif interim:
        extra = f.extra_duration() if f.et else 0
        elapsed = f.gamespan + extra/2 if f.et else f.gamespan/2
        mode = tr("Played {} / {}", _marker_time(elapsed), _seconds(f.gamespan+extra))
        if f.et:
            mode += "  ·  "+tr("Extra Time")
    elif f.mode0=="Penalty":
        mode = tr("Penalty Shoot Out")
    elif f.mode0=="Golden":
        mode = tr("Golden Ball")
    elif f.mode0=="Free":
        mode = tr("Free Game")+"   ·   "+_marker_time(data.free_seconds)
    elif f.mode0=="Score":
        mode = tr("Score: First to {}",f.aimscore)
    else:
        mode = tr("Game Span: {}",_seconds(f.gamespan))
        if f.et:
            mode += "  "+tr("(Extra time: {})",_seconds(f.extra_duration()))
    art.label(scene,mode,(525,77),22,art.WHITE,860)
    art.panel(scene,(55,101,940,111))
    p1,p2 = getattr(data,"players",(ch.p1,ch.p2))
    shown = period if period is not None else data
    # 概览的两侧只显示球员身份。保留回合数据供客场进球判定及其他图表使用。
    home = 0 if overview and f.mode0=="HomeAway" else getattr(shown, "home_player", 0)
    for side,sign,player,img,col in ((1,-1,p1,data.img1,data.col1),(2,1,p2,data.img2,data.col2)):
        ink = art.accent(col)
        x = 525+sign*401
        art.panel(scene,(55 if side==1 else 650,101,345,111),ink,16,art.mix(art.NAVY,col,0.2))
        if player.secondary:
            art.color_bar(scene, (x + sign*53-3, 131, 6, 50), player.colors)
        pygame.draw.circle(scene,art.mix(art.NAVY,ink,0.38),(x,156),44)
        pygame.draw.circle(scene,ink,(x,156),44,3)
        art.stamp(scene,ch.portrait(img,(74,83)),x,155)
        HomeBadge.identity(scene,side,home,(525+sign*243,132),ink,size=21,limit=198,width=34)
        art.label(scene,player.display_name,(525+sign*243,172),32,art.WHITE,198)
    detail = ""
    if shootout:
        if f.mode0!="Penalty":
            detail = tr("Penalties")
    elif period is not None:
        detail = _period_title(period)
    elif combined:
        detail = tr("(P.K. {} - {})",data.score1,data.score2)
    elif f.mode0=="HomeAway":
        winner = getattr(data,"away_winner",0)
        if winner in (1,2):
            detail = tr("{} wins on away goals",(p1,p2)[winner-1].display_name)
        else:
            detail = tr("Aggregate after extra time" if f.et else "Aggregate")
    elif f.et:
        detail = tr("(R.T. {} - {})",f.tiescore,f.tiescore)
    y = 141 if detail else 155
    art.label(scene,"-",(525,y),46,art.RIM)
    for sign,value,col in ((-1,shown.score1,data.col1),(1,shown.score2,data.col2)):
        art.label(scene,f.tiescore if combined else value,(525+sign*66,y),58,art.accent(col),85)
    if detail:
        art.label(scene,detail,(525,187),21,art.GOLD,228)


def _time_x(seconds,total):
    width = RIGHT-LEFT
    regular = 2*f.gamespan
    # 两回合时长较短时，加时向下取整，仍需留出两个半场的进球图标和文字。
    if f.mode0=="HomeAway" and f.et and 0<regular<total:
        extra_width = max(94,round(width*(total-regular)/total))
        if seconds>regular:
            return RIGHT-round(extra_width*(total-seconds)/(total-regular))
        width, total = width-extra_width, regular
    return LEFT+round(width*seconds/total)


def _timeline_layout(data=_FINAL):
    """每个半场、回合单独分配宽度，图标不跨过中场或加时赛起点。"""
    single = hasattr(data,"duration")
    extra = f.et and not single
    home = f.mode0=="HomeAway" and not single
    # 各段共用一套时间坐标，实线分开回合及加时，虚线标记段内的中场。
    if home:
        periods = [(0,f.gamespan,tr("Leg {}",1)),(f.gamespan,2*f.gamespan,tr("Leg {}",2))]
    elif f.mode0=="Free":
        periods = [(0,max(1,data.free_seconds),tr("Free Game"))]
    else:
        periods = [(0,data.duration if single else f.gamespan,tr("Regular Time"))]
    if extra:
        start = periods[-1][1]
        periods.append((start,start+f.extra_duration(),tr("Extra Time")))
    total = max(1,periods[-1][1])
    halves = []
    if f.halftime and f.mode0 in ("Time","HomeAway"):
        for i,(start,end,_) in enumerate(periods):
            if end>start:
                is_extra = data.leg==3 if single else extra and i==len(periods)-1
                halves.append(((start+end)/2,is_extra))
    cuts = [end for _,end,_ in periods[:-1] if end>0]+[sec for sec,_ in halves]
    spans = []
    start = LEFT-22
    for end in sorted(cuts)+[math.inf]:
        stop = _time_x(end,total) if end<math.inf else RIGHT+22
        margin = min(22,(stop-start)//2)
        spans.append((end,start+margin,stop-margin))
        start = stop
    return total,periods,halves,spans


class _OverviewHits(list):
    """事件及点球标记与射门图共用进球预览。保留普通提示和可回放记录的对应关系。"""
    def __init__(self, *, shootout=False):
        super().__init__()
        self.goals = {}
        self.caption = ""
        self.shootout = shootout

    def add(self, rect, text, record=None):
        self.append((rect,text))
        if record is not None:
            self.goals[rect.center] = record

    def goal_at(self, pos, scroll=None):
        hit = _nearest(self,pos)
        return self.goals.get(hit[0].center) if hit is not None else None


def _events(data=_FINAL):
    # 保留时间相同的每个事件和实际拾取的图标，避免按时间反查时归错队。
    entries = []
    icons = dict(zip(Items.itempic,Items.itemlist))
    for side,goals,times,images in ((1,data.scorelist1,data.ict1,data.ic1),(2,data.scorelist2,data.ict2,data.ic2)):
        # 按得分队、回合和未取整的时间逐球配对。乌龙球的 player 也指得分方。
        # 避免同一秒的多个进球或不同回合相同时间的进球共用录像。
        shots = chain(getattr(data,"shots",()),getattr(data,"other_goals",()))
        records = sorted((s for s in shots if s.player == side and s.goal is not None),
                         key=lambda s:(s.leg,s.goal))
        for i,sec in enumerate(goals):
            record = records[i] if len(records)==len(goals) else None
            entries.append((sec,side,Ball.bimg,"GOAL",record))
        for sec,image in zip(times,images):
            name = icons.get(image)
            label = Items.effect(name,side)[1] if name else "ITEMS"
            entries.append((sec,side,image,label,None))
    entries.sort(key=lambda event:event[0])
    return entries


class _EventStrip:
    """两队共用一条连续时间轴。只扩展拥挤的时段，长比赛只画可见的图标。"""
    def __init__(self, entries, data):
        self.entries = entries
        self.total,self.periods,self.halves,self.spans = _timeline_layout(data)
        self.positions = []
        self.offset = self.limit = 0
        self.boundaries = {}
        times = [event[0] for event in entries]
        first = 0
        for end,left,right in self.spans:
            last = bisect_right(times,end,lo=first)
            # 相邻事件分属两队时允许错开半格，同一队的图标与标签至少隔一整格。
            gaps = [0]
            for i in range(first+1,last):
                gaps.append(EVENT_GAP if entries[i][1]==entries[i-1][1] else EVENT_GAP//2)
            remaining = sum(gaps)
            width = max(right-left,remaining)
            start = left+self.limit
            x = start
            for i in range(first,last):
                gap = gaps[i-first]
                remaining -= gap
                if f.mode0 in ("Score","Golden"):
                    ideal = start+round((i-first+0.5)*width/(last-first))
                else:
                    ideal = _time_x(times[i],self.total)+self.limit
                x = max(x+gap,min(ideal,start+width-remaining))
                self.positions.append(x)
            self.limit += width-(right-left)
            self.boundaries[end] = self.limit
            first = last
        self.boundaries[self.total] = self.limit

    def move(self, offset):
        self.offset = min(self.limit,max(0,offset))

    def window(self):
        first = bisect_left(self.positions,LEFT+self.offset)
        last = bisect_right(self.positions,RIGHT+self.offset)
        return range(first,last)

    def visible(self):
        for i in self.window():
            yield self.positions[i]-self.offset,self.entries[i]


def _scroll_controls(pitch, mouse, slider, active, index, maximum):
    y = slider.centery
    Slider.draw(pitch, slider.left+16, slider.right-16, y, index, maximum+1,
                hover=slider.collidepoint(mouse), active=active)
    buttons = []
    for step,x in ((-1,236),(1,962)):
        rect = pygame.Rect(x-16,y-15,32,30)
        enabled = index>0 if step<0 else index<maximum
        color = art.WHITE if rect.collidepoint(mouse) else art.MINT
        art.panel(pitch,rect,None,10,color if enabled else (42,69,92))
        points = [(x-step*3,y-6),(x+step*3,y),(x-step*3,y+6)]
        pygame.draw.lines(pitch,art.NAVY if enabled else art.RIM,False,points,3)
        if enabled:
            buttons.append((rect,step))
    return buttons


def _timeline(scene, entries, data=_FINAL):
    strip = entries if isinstance(entries,_EventStrip) else _EventStrip(entries,data)
    periods,halves,spans = strip.periods,strip.halves,strip.spans
    hover = _OverviewHits()
    empty_time = not strip.entries and f.mode0 in ("Time","Free")
    # 空场时以两条轨道的中点为基准。有阶段文字时，标题和提示各占一行。
    center_y = round((295+368)/2)
    phase_y = center_y-12 if empty_time else 338

    def at(seconds):
        return _time_x(seconds,strip.total)+strip.boundaries.get(seconds,0)-strip.offset

    end = RIGHT+14+strip.limit-strip.offset
    if hasattr(data,"duration"):
        if data.halftime:
            end = at(data.duration/2)
    elif data is not _FINAL:
        if data.leg_break:
            end = at(f.gamespan)
        elif halves:
            index = data.leg-1 if f.mode0=="HomeAway" else -1
            end = at(halves[index][0])
    lanes = {1:(295,art.accent(data.col1)),2:(368,art.accent(data.col2))}
    end = max(LEFT-14,min(end,RIGHT+14))
    for side,(y,ink) in lanes.items():
        art.player_tag(scene, f.side_label(side), (242,y), 25, ink=ink)
        if end<RIGHT:
            pygame.draw.line(scene,(53,74,99),(end,y),(RIGHT+14,y),2)
        pygame.draw.line(scene,art.mix(art.NAVY,ink,0.52),(LEFT-14,y),(end,y),3)
    for x,event in strip.visible():
        sec,side,img,title = event[:4]
        record = event[4] if len(event)>4 else None
        y,ink = lanes[side]
        size = 26 if title=="GOAL" else 32
        art.stamp(scene,pygame.transform.smoothscale(img,(size,size)),x,y)
        if title=="GOAL":
            # 进球时间向上取整，恰在分界上的进球仍属于刚结束的回合。
            offset = 0
            if f.mode0=="HomeAway":
                offset = max((start for start,_,_ in periods if start<sec), default=0)
            when = _marker_time(sec-offset)
            if getattr(sec,"penalty",False):
                when += "(P)"
                ink = art.YELLOW
            elif getattr(sec,"header",False):
                title = "Header"
            elif getattr(sec,"shot",False):
                title = "Shot goal"
            art.label(scene,when,(x,y+21),15,ink,38)
        else:
            when = _seconds(sec)
        hover.add(pygame.Rect(x-19,y-17,38,46), f"{f.side_label(side)}   {tr(title)}   {when}", record)

    # 中场标记的空隙让出文字行，两条轨道上的黄虚线始终可见。
    for seconds,is_extra in halves:
        x = at(seconds)
        if not LEFT<=x<=RIGHT:
            continue
        for y in range(278,397,9):
            if y<phase_y-18 or y>=(center_y+24 if empty_time else 350):
                pygame.draw.line(scene,art.YELLOW,(x,y),(x,y+4),2)
        name = tr("Extra time break" if is_extra else "Half-time break")
        hover.append((pygame.Rect(x-8,278,17,119),name+"  "+_marker_time(seconds)))
        if len(periods)==1:
            art.label(scene,tr("ET HT" if is_extra else "HT"),(x,phase_y),19,art.YELLOW)
    if len(periods)>1:
        for i,(start,stop,name) in enumerate(periods):
            if stop<=start:
                continue
            a,b = at(start),at(stop)
            if i and start>0 and LEFT<=a<=RIGHT:
                pygame.draw.line(scene,art.YELLOW,(a,278),(a,397),3)
                hover.append((pygame.Rect(a-6,278,13,119),name+"  "+_marker_time(start)))
            a,b = max(LEFT,a),min(RIGHT,b)
            if b-a>=64:
                art.label(scene,name,((a+b)//2,phase_y),19,art.YELLOW,b-a-8)
    if empty_time:
        y = center_y+12 if halves or len(periods)>1 else center_y
        art.label(scene,tr("No events yet"),((LEFT+RIGHT)//2,y),19,art.RIM,204)
    elif not strip.entries:
        x = (LEFT+at(spans[0][0]))//2 if len(spans)>1 else (LEFT+RIGHT)//2
        w = min(204,2*(x-LEFT)-12)
        art.panel(scene,(x-w//2,282,w,26),None,8)
        art.label(scene,tr("No events yet"),(x,295),18,art.RIM,w-8)
    return hover


def _shootout_pages(data):
    return max(1,math.ceil(max(len(data.pen1),len(data.pen2))/ROUNDS))


def _shootout(scene,page,data=_FINAL):
    hover = _OverviewHits(shootout=True)
    kicks = {(s.player,s.time):s for s in getattr(data,"penalty_shots",()) if s.goal is not None}
    solo = f.mode0=="Penalty"
    start = page*ROUNDS
    end = min(max(5,len(data.pen1),len(data.pen2)),start+ROUNDS)
    width = (RIGHT-LEFT+40)/max(5,end-start)
    for side,goals,y,col in ((1,data.pen1,350 if solo else 326,data.col1),(2,data.pen2,408 if solo else 372,data.col2)):
        art.player_tag(scene, f.side_label(side), (242,y), 25, ink=art.accent(col))
        for i in range(start,end):
            x = round(LEFT-20+width*(i-start+0.5))
            if side==1:
                art.label(scene,i+1,(x,301 if solo else 290),19,art.WHITE)
            if i>=len(goals):
                pygame.draw.circle(scene,art.RIM,(x,y),15,2)
                continue
            scored = goals[i]
            label = f"{f.side_label(side)}   {tr('Kick {}',i+1)}   {tr('Scored' if scored else 'Missed')}"
            hover.add(pygame.Rect(x-17,y-17,35,35),label,kicks.get((side,i+1)) if scored else None)
            pygame.draw.circle(scene, art.MINT if scored else PINK, (x,y),16)
            if scored:
                pygame.draw.lines(scene,art.NAVY,False,[(x-8,y),(x-2,y+6),(x+8,y-6)],4)
            else:
                for sign in (-1,1):
                    pygame.draw.line(scene,art.NAVY,(x-6,y-sign*6),(x+6,y+sign*6),4)
    return hover


def _board(combined, pens, page, entries, data=_FINAL, view="Overview", period=None):
    stadium = period if period is not None and view != charts.PENALTY_MAP else data
    scene = art.stands(getattr(stadium,"bgnum",e.bgnum), getattr(stadium,"crowd_colors",None),
                       getattr(stadium,"stadium_lights",True)).copy()
    shade = pygame.Surface(scene.get_size(),pygame.SRCALPHA)
    shade.fill((*art.NAVY,102))
    scene.blit(shade,(0,0))
    # 点球大战是独立的决胜阶段。在任意回合页打开它，均使用全场的点球记录及比分。
    shootout = view==charts.PENALTY_MAP
    if shootout:
        period = None
    _header(scene,combined and not shootout,data,period,shootout=shootout,overview=view=="Overview")
    if period is not None:
        data = period
    if view!="Overview":
        return scene,charts.draw(scene,view,data)
    solo = f.mode0=="Penalty"
    extended = _shootout_pages(data)>1 if pens else bool(getattr(entries,"limit",0))
    height = 189 if solo else EVENT_PANEL.height if extended else 135
    art.panel(scene,(55,270,940,height))
    pygame.draw.line(scene,(53,82,107),(204,283),(204,270+height-14),2)
    if not combined:
        y = 309 if solo else 305 if getattr(entries,"limit",0) and not pens else 316
        art.label(scene,tr("Penalties" if pens else "Events"),(130,y),23,art.MINT,132)
    if solo:
        for i,(key,color) in enumerate((("Scored",art.MINT),("Missed",PINK),("Not taken",art.RIM))):
            pygame.draw.circle(scene,color,(82,345+i*27),5)
            art.label(scene,tr(key),(140,345+i*27),16,art.WHITE,100)
    if pens:
        hover = _shootout(scene,page,data)
    else:
        hover = _timeline(scene,entries,data)
    _metrics(scene,data,extended)
    return scene,hover


def _tabs(pitch,mouse,views,index):
    buttons = []
    art.panel(pitch,(55,220,940,42),None,13)
    for delta,x in ((-1,74),(1,976)):
        rect = pygame.Rect(x-19,220,38,42)
        ink = art.WHITE if rect.collidepoint(mouse) else art.MINT
        pygame.draw.lines(pitch,ink,False,[(x-4*delta,232),(x+5*delta,241),(x-4*delta,250)],4)
        buttons.append((rect,("slide",delta)))
    widths = (856 // len(views),) * len(views)
    if len(views)==5 and Language.current=="en":
        # 五个英文页签共用一行，给较长的标题留足原字号的宽度。
        widths = (130,190,204,130,202)
    x = 97
    for i,(view,w) in enumerate(zip(views,widths)):
        rect = pygame.Rect(x,222,w,38)
        ink = art.WHITE
        if i==index:
            art.panel(pitch,rect,None,10,art.MINT)
            ink = art.NAVY
        elif rect.collidepoint(mouse):
            art.panel(pitch,rect,None,10,(40,68,92))
        if i>0 and index not in (i-1,i):
            pygame.draw.line(pitch,(63,90,113),(x,231),(x,251))
        art.label(pitch,tr(view),rect.center,19,ink,w-16)
        buttons.append((rect,("slide",i-index)))
        x += w
    return buttons


def _nearest(hits,mouse):
    return min((h for h in hits if h[0].collidepoint(mouse)),
               key=lambda h:math.dist(mouse,h[0].center), default=None)


def _hover(pitch,hits,mouse,scroll):
    # 密集射门优先选距指针最近的格点，同一格的所有记录可滚动查看。
    hit = _nearest(hits,mouse)
    trails = ()
    if isinstance(hits,charts.ShotHits) and hits.starts:
        hit,trails = hits.pick(mouse,hit)
    if hit is None:
        return None,0,0
    rect,info = hit
    if isinstance(hits,_OverviewHits):
        if getattr(hits.goals.get(rect.center),"clip",None) is not None:
            # 提示移到预览左边，不遮另一队的点球结果、比赛阶段或页签。
            hits.caption = info
            pygame.draw.circle(pitch,art.GOLD,(rect.centerx,rect.top+17),19 if hits.shootout else 15,2)
            return rect.center,0,0
        if hits.shootout:
            # 罚失没有进球录像，移到红叉上时收起上一球的预览。
            return rect.center,0,0
    shots = isinstance(info,list)
    rows = info if shots else [info]
    shared = len(rows)>1 and any(t.scored for t in trails)
    if shared:
        limit = len(rows)-1
        offset = hits.chosen_row(rows,trails,scroll.get(rect.center))
        trails = [t for t in trails if t.row is rows[offset]]
        start = min(max(0,offset-2),max(0,len(rows)-5))
    else:
        limit = max(0,len(rows)-5)
        offset = start = min(limit,max(0,scroll.get(rect.center,0)))
    visible = rows[start:start+5]
    column = rect.height>200
    w = 710 if column else 544 if shots else 335
    h = (len(visible)+bool(limit))*26+12
    x = 575 if column else min(990-w//2,max(60+w//2,rect.centerx))
    y = 300-h//2 if column else rect.top-h-5
    if y<214:
        y = rect.bottom+5
    if shots:
        if isinstance(hits,charts.ShotHits):
            hits.paint(pitch,trails,cell=rect.center)
        if not trails:
            pygame.draw.circle(pitch,art.WHITE,rect.center,10,2)
        # 单条记录使用上方图例位置，避免挡住轨迹或当时的障碍。
        x = 525
        y = 274 if len(visible)==1 or mouse[1]>274+h+12 else 611-h
    elif column:
        pygame.draw.rect(pitch,art.WHITE,rect,1)
    art.panel(pitch,(x-w//2,y,w,h),art.MINT,10)
    for i,row in enumerate(visible):
        line, ink = row if isinstance(row,tuple) else (row,art.WHITE)
        if shared and i+start == offset:
            art.panel(pitch,(x-w//2+6,y+6+i*26,w-12,26),None,6,(37,78,98))
        art.label(pitch,line,(x,y+19+i*26),18,ink,w-18)
    if limit:
        viewed = str(offset+1) if shared else f"{offset+1}–{offset+5}"
        more = f"{tr('Scroll for more')}   {viewed}/{len(rows)}"
        art.label(pitch,more,(x,y+h-19),16,art.MINT,w-18)
    return rect.center,offset,limit


def _preview_header(pitch,preview,hits,view):
    # 长比赛标题横跨预览区域。预览时把标题整行换成进球详情与操作说明。
    width = preview.rect.left-3
    left = hits.caption if isinstance(hits,_OverviewHits) else tr(view)
    for x,label,ink in ((0,left,art.GOLD),(pitch.get_width()-width,tr("Hover to replay. Click to enlarge."),art.ICE)):
        pitch.fill(art.NAVY,(x,0,width,96))
        art.label(pitch,label,(x+width//2,48),21,ink,width-26)


def _footer(pitch, mouse, actions, interim, options, selected):
    """下方箭头只切换统计范围，保留当前查看的图表。"""
    buttons = []
    center = 525
    width = 330 if interim else 215 if len(actions)==4 else 246
    spacing = 16
    if len(options)>1:
        art.panel(pitch,(55,671,286,56),art.RIM,14)
        art.label(pitch,_period_title(options[selected]),(198,699),24,art.GOLD,164)
        for step,x in ((-1,83),(1,313)):
            rect = pygame.Rect(x-24,674,48,50)
            ink = art.MINT
            if rect.collidepoint(mouse):
                art.panel(pitch,rect,None,11,(34,66,86))
                ink = art.WHITE
            pygame.draw.lines(pitch,ink,False,[(x-step*5,689),(x+step*5,699),(x-step*5,709)],4)
            buttons.append((rect,("period",step)))
        spacing = 12
        width = min(width,(630-(len(actions)-1)*spacing)//len(actions))
        center = 995-(len(actions)*width+(len(actions)-1)*spacing)/2
    for i,key in enumerate(actions):
        x = round(center+(i-(len(actions)-1)/2)*(width+spacing))
        color = art.YELLOW if key=="Replay" else art.MINT if key!="Menu" else (208,227,243)
        buttons.append((art.button(pitch,(x,699),(width,56),tr(key),28,mouse,color),key))
    return buttons


def Statistics(halftime=None):
    pygame.init()
    interim = halftime is not None
    data = halftime if interim else _FINAL
    pitch = display.open_page((e.pitch_width, e.pitch_height))
    title = "First leg complete" if data.leg_break else "Half-time stats" if interim else "Statistics"
    pygame.display.set_caption(Language.caption(tr(title)))
    clock = pygame.time.Clock()
    # 合计保留跨回合时间线和点球结果，单回合页只显示本回合的事件和图表。
    options = (None,)
    if f.mode0=="HomeAway" and len(data.periods)>1:
        options += data.periods
    selected = 0
    period = None
    combined = f.mode=="Penalty" and f.mode0!="Penalty"
    pens = f.mode=="Penalty"
    strip = _EventStrip(_events(data),data)
    rounds = _shootout_pages(data)
    page = rounds-1 if pens else 0
    tied = f.mode in ("Time","HomeAway") and score1==score2 and not getattr(data,"away_winner",0)
    back = "Back to break" if data.leg_break else "Back to half-time"
    actions = [back] if interim else ["Replay","Menu"]
    if f.fixture and not interim:
        actions = [f.fixture.action(tied)]
    elif f.draw and tied and not interim:
        if not f.et:
            actions.append("Extra Time")
        if not (f.mode=="HomeAway" and f.away_goals and not f.et and data.home_player):
            actions.append("Penalty")
    views = charts.VIEWS
    if f.mode0=="Penalty":
        views = ("Overview",charts.PENALTY_MAP)
    elif f.mode=="Penalty" and not interim:
        views += (charts.PENALTY_MAP,)
    index = 0
    section = pygame.Rect(55,270,940,382)
    scroll = {}
    cached = drag = event_drag = previous = None
    slider = pygame.Rect(258,421 if f.mode0=="Penalty" else 401,682,34)
    scrubbing = False
    preview = GoalReplay.Preview()
    while True:
        cache_key = (pens,page,index,strip.offset)
        if cached != cache_key:
            preview = GoalReplay.Preview()
            background,hits = _board(combined,pens,page,strip,data,views[index],period)
            cached = cache_key
        pitch.blit(background,(0,0))
        mouse = display.mouse_pos()
        buttons = _tabs(pitch,mouse,views,index)
        if previous is not None:
            t = min(1,(pygame.time.get_ticks()-started)/180)
            if t>=1:
                previous = None
            else:
                shift = round(direction*section.width*(1-t)**3)
                pitch.set_clip(section)
                pitch.blit(previous,section.move(shift-direction*section.width,0),section)
                pitch.blit(background,section.move(shift,0),section)
                pitch.set_clip(None)
        if index==0 and combined and previous is None:
            for kind,y in (("Events",299),("Penalties",340)):
                fill = art.MINT if (kind=="Penalties")==pens else (183,204,223)
                buttons.append((art.button(pitch,(130,y),(130,34),tr(kind),19,mouse,fill),kind))
        maximum = rounds-1 if pens else strip.limit
        show_slider = index==0 and maximum>0 and previous is None
        sliding = show_slider and not pens
        if show_slider:
            buttons.extend(_scroll_controls(pitch,mouse,slider,scrubbing,page if pens else strip.offset,maximum))
            if pens:
                caption = f"{page+1}/{rounds}"
                y = 429 if f.mode0=="Penalty" else 390
            else:
                window = strip.window()
                caption = f"{window.start+1}–{window.stop}/{len(strip.entries)}"
                y = 390 if combined else 350
                if not combined:
                    art.label(pitch,tr("Scroll for more"),(130,397),16,art.ICE,128)
            art.label(pitch,caption,(130,y),19,art.WHITE,128)
        # 切回常规图表后恢复之前选择的回合。
        ranges = () if views[index]==charts.PENALTY_MAP else options
        buttons.extend(_footer(pitch,mouse,actions,interim,ranges,selected))
        hovering = previous is None and event_drag is None and not scrubbing
        cell,offset,limit = _hover(pitch,hits if hovering else [],mouse,scroll)
        can_preview = hovering and isinstance(hits,(charts.ShotHits,_OverviewHits))
        if can_preview:
            preview.draw(pitch,hits.goal_at(mouse,scroll),mouse,over_shot=cell is not None)
            if preview.player:
                _preview_header(pitch,preview,hits,views[index])
        for event in display.events():
            action = None
            if event.type==pygame.QUIT:
                if f.fixture:
                    pygame.event.post(event)
                    return
                pygame.quit()
                sys.exit()
            if event.type==pygame.WINDOWFOCUSLOST:
                scrubbing = False
                drag = event_drag = None
            if show_slider and (event.type==pygame.MOUSEMOTION and scrubbing or
                                event.type in (pygame.MOUSEBUTTONDOWN,pygame.MOUSEBUTTONUP) and event.button==1):
                pos = display.canvas_pos(event.pos)
                if scrubbing or event.type==pygame.MOUSEBUTTONDOWN and slider.collidepoint(pos):
                    # 普通事件连续定位，超长的点球大战按整页定位。
                    scrubbing = event.type!=pygame.MOUSEBUTTONUP
                    drag = event_drag = None
                    value = Slider.index_at(pos[0], slider.left+16, slider.right-16, maximum+1)
                    if pens:
                        page = value
                    else:
                        strip.move(value)
                    continue
            if event.type==pygame.KEYDOWN:
                action = {pygame.K_ESCAPE:back if interim else "Menu",
                          pygame.K_LEFT:("slide",-1),pygame.K_RIGHT:("slide",1),
                          pygame.K_UP:-1,pygame.K_DOWN:1}.get(event.key)
                if show_slider and (EVENT_PANEL.collidepoint(mouse) or slider.collidepoint(mouse)):
                    action = {pygame.K_LEFT:-1,pygame.K_RIGHT:1}.get(event.key,action)
            elif event.type==pygame.MOUSEWHEEL:
                if limit and event.y:
                    scroll[cell] = min(limit,max(0,offset-event.y))
                elif sliding and EVENT_PANEL.collidepoint(mouse):
                    steps = getattr(event,"x",0) or -event.y
                    strip.move(strip.offset+steps*EVENT_GAP*3)
                elif index==0 and pens and rounds>1 and event.y:
                    action = -event.y
                else:
                    action = ("slide",getattr(event,"x",0) or -event.y)
            elif event.type==pygame.MOUSEBUTTONDOWN and event.button==1:
                pos = display.canvas_pos(event.pos)
                if can_preview and preview.click(pitch,pos):
                    drag = None
                    continue
                action = next((name for rect,name in buttons if rect.collidepoint(pos)),None)
                clip = getattr(hits.goal_at(pos,scroll),"clip",None) if can_preview else None
                if sliding and action is None and EVENT_PANEL.collidepoint(pos):
                    # 允许按住进球图标直接拖动。松开且没有拖动才放大回放。
                    event_drag = pos,strip.offset,clip
                    drag = None
                    continue
                if clip:
                    GoalReplay.show(pitch,clip,repeat=True)
                    drag = None
                    continue
                drag = pos if action is None and section.collidepoint(pos) else None
            elif event_drag and (event.type==pygame.MOUSEMOTION or
                                 event.type==pygame.MOUSEBUTTONUP and event.button==1):
                origin,start,clip = event_drag
                pos = display.canvas_pos(event.pos)
                if math.dist(pos,origin)>5:
                    event_drag = origin,start,None
                    strip.move(start+origin[0]-pos[0])
                    clip = None
                if event.type==pygame.MOUSEBUTTONUP:
                    event_drag = None
                    if clip:
                        GoalReplay.show(pitch,clip,repeat=True)
            elif event.type==pygame.MOUSEBUTTONUP and event.button==1 and drag:
                x,y = display.canvas_pos(event.pos)
                dx,dy = x-drag[0],y-drag[1]
                drag = None
                if abs(dx)>max(48,abs(dy)):
                    action = ("slide",1 if dx<0 else -1)
            if action == back:
                return
            if f.fixture and not interim:
                if action in ("Menu", actions[0]) or (event.type == pygame.KEYDOWN
                        and event.key in (pygame.K_RETURN, pygame.K_KP_ENTER)):
                    return
            if action in ("Replay","Menu"):
                f.et = f.draw = False
                f.mode = f.mode0
                return "Menu" if action=="Menu" else "Game"
            if action in ("Extra Time","Penalty"):
                f.draw = False
                if action=="Extra Time":
                    f.et = True
                else:
                    f.mode = "Penalty"
                return "Game"
            if isinstance(action,tuple) and action[0]=="period":
                selected = (selected+action[1])%len(options)
                period = options[selected]
                combined = f.mode=="Penalty" and period is None
                pens = combined
                shown = data if period is None else period
                strip = _EventStrip(_events(shown),shown)
                page = rounds-1 if pens else 0
                scroll.clear()
                cached = previous = drag = event_drag = None
                scrubbing = False
                break
            if action in ("Events","Penalties"):
                pens = action=="Penalties"
                page = rounds-1 if pens else 0
                event_drag = None
                scrubbing = False
                break
            if isinstance(action,tuple) and action[0]=="slide" and action[1]:
                event_drag = None
                scrubbing = False
                index = (index+action[1])%len(views)
                scroll.clear()
                previous = background
                started = pygame.time.get_ticks()
                direction = 1 if action[1]>0 else -1
            elif isinstance(action,int) and sliding:
                strip.move(strip.offset+action*(RIGHT-LEFT-EVENT_GAP))
            elif isinstance(action,int) and index==0 and pens:
                page = max(0,min(page+action,rounds-1))
        display.present()
        clock.tick(60)

