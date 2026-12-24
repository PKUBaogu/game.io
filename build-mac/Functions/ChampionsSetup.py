"""欧冠配置、选队和狂野模式的独立换脸表。所有选择只在抽签时写入新赛事。"""
from random import sample

import pygame

from Functions import Character as ch, Config, Environment, Obstacles, Trophies, Tactics
from Functions import ChampionsTheme as blue
from Functions.ChampionsDraw import CODES, NATIONS, ORDER, english
from Functions.ChampionsEngine import classic_choices
from Functions.TournamentBoard import STRENGTHS
from Functions.ChampionsRoster import ROWS, PLAYERS, STAR_KEYS
from Functions.TournamentUI import Page, t, stamp, panel, difficulty_name, WHITE, MINT, FAINT, YELLOW, LINE, DARK
from Functions.TournamentVenue import draw_venue


def club(i):
    return t(ROWS[i][0], PLAYERS[i][2])


def mode_names():
    return (t('经典模式', 'Classic'), t('黑马模式', 'Dark horse'), t('狂野模式', 'Wild'))


def star_name(i):
    return t(ROWS[i][1].split('（')[0], PLAYERS[i][0])


class ChampionsSetup(Page):
    europe = True
    modes = ('classic', 'dark', 'wild')
    mode = 'swiss'
    sizes = {'swiss': 40}

    def __init__(self, faces):
        super().__init__()
        self.faces = list(faces)
        self.available = {p.key:i for i,p in enumerate(ch.characterlist)}
        self.original = [self.available.get(key,-1) for key in STAR_KEYS]
        ordered = sorted(self.faces, key=lambda i: english(ch.characterlist[i].name))
        self.custom = [i for i in ordered if not ch.characterlist[i].key.startswith(('star-', 'reserve-', 'club-'))]
        self.stars = sorted((i for i,p in enumerate(ch.characterlist) if p.key.startswith('star-')),
                            key=lambda i: english(ch.characterlist[i].name))
        self.face_group = 0 if self.custom else 1
        uniforms = {s.key:i for i,s in enumerate(ch.shirts)}
        self.kits = [uniforms.get(r[3],-1) for r in PLAYERS]
        self.edits = self.original.copy()
        self.choice = 0
        self.seconds = Config.gamespan if Config.gamespan in Config.MATCH_LENGTHS else 60
        self.difficulty = 3
        # 只在显示时按英文名排序，选队、换脸和存档仍使用原名单行号。
        self.players, self.side, self.picks = 1, 0, list(ORDER[:2])
        self.page, self.face_page, self.editing = 0, 0, None
        self.notice = ''
        self.home_left = self.home_advantage = True
        self.avoid_country = True
        self.custom_fields = self.venue_view = False
        self.venues = [list(Config.home_field(i, Environment.bgnum)) for i in (1, 2)]
        self.away_goals = self.away_goals_extra = False

    @property
    def wild(self):
        return self.choice == 2

    @property
    def lineup(self):
        return self.edits if self.wild else self.original

    @property
    def face_pool(self):
        return self.stars if self.face_group else self.custom

    def _shuffle_faces(self):
        """不重复抽取形象，再交换撞上本队原形象或当前形象的位置。"""
        drawn = sample(self.custom + self.stars, len(self.original))
        excluded = list(zip(self.original, self.edits))
        for i, face in enumerate(drawn):
            if face in excluded[i]:
                # 每张脸和每个位置至多各排除两种搭配，50 队中一定有可交换的位置。
                j = next(j for j, other in enumerate(drawn)
                         if other not in excluded[i] and face not in excluded[j])
                drawn[i], drawn[j] = drawn[j], drawn[i]
        self.edits = drawn

    def resource_error(self):
        for i,(f,k) in enumerate(zip(self.original,self.kits)):
            if f<0 or k<0:
                return t(f'缺少{club(i)}的球员或球衣，请恢复资源', f'Restore missing assets for {club(i)}')
        return ''

    def entries(self):
        problem = self.resource_error()
        if problem:
            raise ValueError(problem)
        options = dict(champions=self.modes[self.choice], mode='swiss', size=36, seconds=self.seconds,
                       home_left=self.home_left, home_advantage=self.home_advantage,
                       avoid_country=self.avoid_country, custom_fields=self.custom_fields,
                       venues=[v.copy() for v in self.venues[:self.players]],
                       away_goals=self.away_goals, away_goals_extra=self.away_goals_extra,
                       difficulty=self.difficulty, trophy=1, player_seeded=False)
        humans = [(self.lineup[i],self.kits[i]) for i in self.picks[:self.players]]
        return options, humans, self.lineup.copy(), self.kits.copy()

    def change(self, action):
        self.notice = ''
        if action in ('home_left','home_advantage','avoid_country','away_goals','away_goals_extra','venue_view'):
            setattr(self, action, not getattr(self,action))
            return
        if action == 'custom_fields':
            self.venue_view = self.custom_fields = not self.custom_fields
            return
        if action == 'shuffle_faces' and self.wild:
            self._shuffle_faces()
            return
        if action == 'restore_all':
            self.edits = self.original.copy()
            return
        if action == 'cancel_face':
            self.editing = None
            return
        key, value = action
        if key == 'choice':
            self.choice = value
        elif key == 'players':
            self.players = value
            if self.picks[0] == self.picks[1]:
                self.picks[1] = ORDER[(ORDER.index(self.picks[0])+1)%len(ORDER)]
            self.change(('side',value-1))
        elif key == 'side':
            self.side = value
            self.page = ORDER.index(self.picks[self.side])//10
        elif key == 'stadium':
            venue = self.venues[self.side]
            venue[0] = (venue[0]-1+value) % Environment.bgtotal + 1
        elif key == 'layout':
            venue = self.venues[self.side]
            venue[1] = (venue[1]+value) % len(Obstacles.NAMES)
        elif key == 'time':
            self.seconds = value
        elif key == 'difficulty':
            self.difficulty = value
        elif key == 'team':
            if self.players == 2 and self.picks[1-self.side] == value:
                self.picks.reverse()
            self.picks[self.side] = value
        elif key == 'teams':
            self.page = (self.page+value) % 5
        elif key == 'change_face' and self.wild:
            self.editing = value
            self.face_page = 0
        elif key == 'face_group':
            self.face_group = value
            self.face_page = 0
        elif key == 'face_page':
            self.face_page = (self.face_page+value) % max(1,(len(self.face_pool)+17)//18)
        elif key == 'custom' and self.wild and self.editing is not None:
            if value is None:
                value = self.original[self.editing]
            elif value not in self.custom and value not in self.stars:
                return
            if value in self.edits:
                old = self.edits.index(value)
                self.edits[old] = self.edits[self.editing]
            self.edits[self.editing] = value
            self.editing = None

    def get_action(self):
        result = super().get_action()
        if self.editing is not None and result == 'back':
            return 'cancel_face'
        return result

    def _header(self,rules):
        stamp(self.scene,Trophies.icon(70,1),54,43)
        self.text(t('锦标赛','Tournament') if rules else t('欧冠','Champions League'),172,42,33,WHITE,184)
        if rules:
            self.competition_switch(True)
            self.button(902,43,231,45,t('自定义锦标赛  ›','Custom tournament  >'),'competition',font=22)
        else:
            self.text(t('选择球队','Choose a club'),524,43,35,WHITE,332)
            for n in (1,2):
                self.button(647+n*144,43,136,46,(t('单人','1 player'),t('双人','2 players'))[n-1],
                            ('players',n),MINT if self.players==n else None)

    def _rules(self):
        for j, caption in enumerate(mode_names()):
            self.button(193+332*j,120,322,56,caption,('choice',j),YELLOW if self.choice==j else None,27)
        panel(self.scene,(32,165,329,470),blue.RIM,17,blue.INK)
        stamp(self.scene,blue.arena(322,327),197,338)
        stamp(self.scene,Trophies.cup(243,1),197,334)
        self.text('CHAMPIONS',197,506,38,WHITE,270)
        self.text('L E A G U E',197,543,25,blue.ICE,253)
        self.text(t('50 队候选    ·    每届 40 队','50 clubs    ·    40 places'),197,596,22,FAINT,284)
        panel(self.scene,(376,165,642,470),LINE,17)
        lines = (
            t('按各队设定抽取电脑强度、打法和档位','Draw from club-specific strengths, styles and pots'),
            t('所有球队的电脑强度、打法和档位均随机','Random CPU strength, style and pot for every club'),
            t('沿用黑马模式的随机抽签，可单独换脸或一键换脸','Dark horse draw with individual or mass face swaps'))
        self.text(lines[self.choice],697,191,25,WHITE,590)
        for yy in (216,276,336,482):
            pygame.draw.line(self.scene,blue.RIM,(402,yy),(992,yy))
        self.text(t('时长','Time'),424,246,23,WHITE,72)
        self.slider(246,'time',self.seconds,Config.MATCH_LENGTHS,'″')
        self.text(t('难度','Level'),424,306,23,WHITE,72)
        self.slider(306,'difficulty',self.difficulty,range(7),formatter=difficulty_name)
        checks = (
            ('home_left',t('瑞士轮主队在左侧','League home team left')),
            ('home_advantage',t('启用主场优势','Home advantage')),
            ('custom_fields',t('自定义主场障碍','Custom home obstacles')),
            ('avoid_country',t('淘汰赛之前同国回避','Separate countries before KO')),
            ('away_goals',t('客场进球规则','Away goals')),
            ('away_goals_extra',t('加时赛客场进球规则','Away goals in extra time')))
        for j,(key,label) in enumerate(checks):
            self.check((400+306*(j%2),342+47*(j//2),290,40),label,getattr(self,key),key,size=25)
        facts = ((t('附加赛','Qualifying'),t('32 队直通，另 8 队主客场争 4 席','32 direct, 8 play two legs for 4 places')),
                 (t('瑞士轮','League'),t('36 队共 8 轮，每档 1 主 1 客','36 clubs, 8 games, home and away per pot')),
                 (t('淘汰赛','Knockout'),t('前 8 直通，9–24 名争 8 席，决赛前均为两回合','1–8 qualify, 9–24 play off. Two legs until final.')),
                 (t('决赛','Final'),t('中立场单回合','One leg on neutral ground')))
        for j,(label,detail) in enumerate(facts):
            y = 505+35*j
            self.text(label,468,y,21,blue.CYAN,121)
            self.text(detail,755,y,21,WHITE,466)
        hint = t('仅第一档为种子队，玩家按抽签入档。第五档须踢附加赛。','Pot 1 is seeded. Players enter the draw. Pot 5 plays in qualifying.')
        if self.custom_fields:
            hint = t('下一步可为每位玩家设置主场和障碍，电脑主场随机分配。','Choose each player’s stadium and obstacles next. CPU grounds are random.')
        self.text(hint,525,651,19,FAINT,960)

    def _head(self, i, size, side=0):
        f = self.lineup[i]
        return ch.portrait(ch.characterlist[f].sides[side][0],(round(size*8/9),size))

    def _preview(self,i):
        panel(self.scene,(32,90,327,544),blue.RIM,18,blue.INK)
        for j in range(self.players):
            self.button(195 if self.players==1 else 121+148*j,130,275 if self.players==1 else 137,43,
                        t('玩家一' if j==0 else '玩家二',f'Player {j+1}'),('side',j),
                        MINT if j==self.side else None,23)
        if self.custom_fields and self.venue_view:
            draw_venue(self, ch.characterlist[self.lineup[i]], ch.shirts[self.kits[i]],
                       self.players == 2 and Config.single_player_keys)
            return
        stamp(self.scene,blue.arena(295,232),195,274)
        custom = self.lineup[i]!=self.original[i]
        kit = ch.shirts[self.kits[i]]
        x = 95 if self.side else 295
        stamp(self.scene,self._head(i,212,self.side),237 if self.side else 153,276)
        stamp(self.scene,ch.match_kit(kit,1.21,1.21),x,315)
        pygame.draw.circle(self.scene, WHITE, (x,225), 19)
        pygame.draw.circle(self.scene, kit.colors[0], (x,225), 17)
        self.text(club(i),195,395,29,WHITE,295)
        self.text(ch.characterlist[self.lineup[i]].display_name if custom else star_name(i),195,427,23,blue.ICE,288)
        self.text(t(*NATIONS[CODES[i]]),195,456,19,blue.CYAN,288)
        pygame.draw.line(self.scene,blue.RIM,(51,475),(339,475))
        _,_,strength,style,pots = ROWS[i]
        any_value = t('随机','Random')
        if self.choice!=0:
            style = any_value
            pots = '12345'
        else:
            styles = {'拦截':0,'争顶':1,'反击':2,'高压':3,'劲射':4}
            style = t(*Tactics.LABELS[styles[style]]) if style in styles else any_value
        level = any_value
        if self.choice==0:
            level = ' / '.join(t(*STRENGTHS[k-1]) for k in classic_choices(strength, self.difficulty))
        for j,(label,value) in enumerate(((t('可选档位','Pots'),' · '.join(pots)),(t('电脑打法','CPU style'),style),
                                          (t('电脑强度','CPU level'),level))):
            self.text(label,103,507+35*j,20,FAINT,110)
            self.text(value,244,507+35*j,21,WHITE,171)
        self.text(t('第 5 档须踢附加赛','Pot 5 plays in qualifying') if '5' in pots else t('直接晋级正赛','Direct entry'),
                  195,611,20,blue.CYAN,290)

    def _teams(self):
        self.wheel = 'teams'
        self._preview(self.picks[self.side])
        panel(self.scene,(375,90,643,544),LINE,18)
        self.text(mode_names()[self.choice]+'   A–Z',459,124,22,WHITE,141)
        if self.wild:
            self.button(604,124,128,39,t('一键换脸','Shuffle all'),'shuffle_faces',MINT,20)
            self.button(742,124,128,39,t('全部还原','Reset all'),'restore_all',font=20)
        else:
            self.text(t('球队  /  球员  /  所属国家','Club  /  Player  /  Country'),671,124,20,FAINT,250)
        self.pager(905,124,self.page,5,'teams',span=68,size=37)
        for j,i in enumerate(ORDER[self.page*10:(self.page+1)*10]):
            x,y = 390+311*(j%2),158+93*(j//2)
            rect = pygame.Rect(x,y,302,84)
            over = self.hit((x,y,225,84) if self.wild else rect,('team',i))
            selected = i in self.picks[:self.players]
            edge = WHITE if over else blue.CYAN if selected else None
            panel(self.scene,rect,edge,11,blue.BRIGHT if selected else blue.SELECT if over else blue.BLUE)
            stamp(self.scene,ch.match_kit(ch.shirts[self.kits[i]],.85,.85),x+43,y+44)
            if selected:
                panel(self.scene,(x+5,y+4,32,22),None,5,DARK)
                self.text(f'P{self.picks.index(i)+1}',x+21,y+15,16,WHITE)
            mid = x+150 if self.wild else x+160
            width = 144 if self.wild else 166
            self.text(club(i),mid,y+18,22,WHITE,width)
            label = star_name(i) if self.lineup[i]==self.original[i] else ch.characterlist[self.lineup[i]].display_name
            self.text(label,mid,y+43,19,blue.ICE,width)
            self.text(t(*NATIONS[CODES[i]]),mid,y+66,17,blue.CYAN,width)
            if self.wild:
                self.button(x+261,y+42,67,46,t('换脸','Change'),('change_face',i),MINT if self.lineup[i]!=self.original[i] else None,19)
            else:
                side = self.picks.index(i) if selected else self.side
                stamp(self.scene,self._head(i,48,side),x+271,y+43)
        summary = mode_names()[self.choice]+'   ·   '+difficulty_name(self.difficulty)+f'   ·   {self.seconds}″'
        if self.custom_fields:
            caption = t('球队资料','Club details') if self.venue_view else t('主场设置','Home ground')
            self.button(320,695,193,52,caption,'venue_view',font=23)
            self.text(summary,579,695,20,FAINT,294)
        else:
            self.text(t('按球队分档抽签，玩家不自动成为种子队','Seeding follows the club draw, with no player protection'),
                      474,678,21,WHITE,505)
            self.text(summary,474,708,20,FAINT,484)

    def _picker(self):
        dim = pygame.Surface(self.scene.get_size(),pygame.SRCALPHA)
        dim.fill((0,6,44,191))
        self.scene.blit(dim,(0,0))
        self.hits.clear()
        self.default = None
        self.wheel = 'face_page'
        panel(self.scene,(78,86,894,582),blue.CYAN,20)
        self.text(t('换脸  ·  ','Change face  ·  ')+club(self.editing),525,119,30,WHITE,774)
        for j,caption in enumerate((t('自定义球员','Custom players'),t('世界球星','World stars'))):
            self.button(246+291*j,165,276,39,caption,('face_group',j),MINT if self.face_group==j else None,22)
        pages = max(1,(len(self.face_pool)+17)//18)
        self.pager(822,165,self.face_page,pages,'face_page',span=85,size=39)
        for slot,f in enumerate(self.face_pool[18*self.face_page:18*(self.face_page+1)]):
            player = ch.characterlist[f]
            x,y = 173+141*(slot%6),252+115*(slot//6)
            over = self.hit((x-66,y-54,132,108),('custom',f))
            used = f in self.edits
            selected = f == self.edits[self.editing]
            panel(self.scene,(x-66,y-54,132,108),WHITE if over else blue.CYAN if selected else None,10,
                  blue.BRIGHT if selected or over else blue.BLUE)
            stamp(self.scene,ch.portrait(player.sides[0][0],(60,67)),x-10 if used else x,y-14)
            self.text(player.display_name,x,y+34,20,WHITE,119)
            if used:
                self.text(t('当前','Active') if selected else t('交换','Swap'),x+42,y-34,16,blue.CYAN,42)
        hint = t('选择已被其他球队使用的形象时，两队将交换形象。','Selecting a face in use swaps the two clubs’ faces.')
        if not self.face_pool:
            self.text(t('暂无自定义球员，请选择世界球星','No custom players yet. Choose a world star.'),525,361,25,WHITE,774)
        self.text(hint,525,562,20,FAINT,810)
        self.button(310,614,330,52,t('取消','Cancel'),'cancel_face')
        self.button(740,614,330,52,t('还原这支球队','Restore this club'),('custom',None),MINT)

    def draw(self,rules,saved=False):
        self.begin()
        self.can_switch = False
        self._header(rules)
        if rules:
            self._rules()
            caption = t(f'已选存档 {saved} · 更换',f'Slot {saved} · Change') if type(saved) is int else t('赛事存档','Saved tournaments')
            self.button(389,695,328,52,caption,'resume')
        else:
            self._teams()
        self.button(114,695,162,52,t('返回','Back'),'back')
        draw = t(f'抽签至存档 {saved}',f'Draw · Slot {saved}') if type(saved) is int else t('随机抽签','Draw teams')
        self.button(881,695,270,54,t('下一步','Next') if rules else draw,'players' if rules else 'draw',YELLOW,28,True)
        if self.editing is not None:
            self._picker()
