# -*- coding: utf-8 -*-
"""
Created on Sat Apr  1 00:43:40 2023

@author: YuQirui

大头足球V7.2

欢迎来到大头足球！本程序是一个对喜欢了六年的游戏的拙劣模仿，但是程序员正在努力让它更真实有趣。

!!!请在游玩前阅读ReadMe文件中的内容!!!
"""
import os
import sys
from Functions import GamePaths

smoke = "--mac-smoke-test" in sys.argv
testing = "--self-test" in sys.argv or smoke
try:
    GamePaths.prepare()
except OSError as error:
    message = "Cannot open game resources / 无法打开游戏资源\n" + str(error)
    if sys.stderr:
        print(message, file=sys.stderr)
    if not testing and "--mac-dialog" not in sys.argv:
        if sys.platform == "win32":
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, message, "BigHead V7.2", 16)
        else:
            try:
                from tkinter import messagebox
                messagebox.showerror("BigHead V7.2", message)
            except Exception:
                pass
    raise SystemExit(2)

from Functions import Language
from Functions.Language import tr

if "--lang=zh" in sys.argv:
    Language.current = "zh"
elif "--lang=en" in sys.argv:
    Language.current = "en"
if sys.platform == "darwin" and "--mac-dialog" in sys.argv:
    from Functions.MacDialogs import child
    child(int(sys.argv[sys.argv.index("--mac-dialog")+1]))
    raise SystemExit(0)

import importlib
# 在 SDL 初始化输入法之前允许 Windows 显示原生拼音候选栏。
os.environ["SDL_IME_SHOW_UI"] = "1"
if testing:
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    os.environ["SDL_AUDIODRIVER"] = "dummy"
from Functions import Menu
from Functions import Game
from Functions import Settings
from Functions import Statistics
from Functions import MenuAudio
from Functions import Tournament

Platform = "Menu"

def Main(Platform):
    import pygame
    pygame.init()
    while True:
        MenuAudio.enter(Platform)
        if Platform == "Menu":
            Platform = Menu.Menu()

        elif Platform == "Tournament":
            Platform = Tournament.run()
        
        elif Platform == "Customs":
            Platform = Menu.Customs()

        elif Platform == "Wardrobe":
            Platform = Menu.Wardrobe()

        elif Platform == "Aboutitems":
            Platform = Menu.Aboutitems()

        elif Platform in ("Config", "Settings"):
            Platform = Settings.Config()
        
        elif Platform == "Help":
            Platform = Game.Help()
                                   
        elif Platform == "Mode":
            Platform = Game.Mode()
            
        elif Platform == "Game":
            Platform = Game.Game()
            importlib.reload(Game)
    
        elif Platform == "Statistics":
            Platform = Statistics.Statistics()
            importlib.reload(Game)

def self_test():
    import pygame
    from Functions import Config, Character, Timing, Items, MatchData, StatCharts, LegStats
    from Functions import Obstacles, Environment, GoalSound, GoalReplay, Wardrobe
    pygame.init()
    class FrameReady(Exception):
        pass
    def frame_ready():
        raise FrameReady
    pygame.display.update = frame_ready
    pygame.event.get = lambda: []
    # 打包自检同时检查菜单策略、比赛输入以及镜像方向。
    from Functions import Tactics
    from types import SimpleNamespace
    import pymunk
    assert Config.controllers == [0, 0]
    assert len(Tactics.LABELS) == len(set(Tactics.LABELS)) == 5
    for index in range(1,6):
        space = pymunk.Space()
        space.gravity = 0, Environment.gravity
        Environment.rect(*Environment.floor, Environment.fel, Environment.ffr, space)
        ball = Game.Ball.newball(space)
        ball.body.velocity = (0,0)
        p, q = (Character.player(space,i,0) for i in (1,2))
        a, b = (Character.foot(space,i,0) for i in (1,2))
        Character.joint(p.body, a.body, space, 1, 0)
        Character.joint(q.body, b.body, space, 2, 0)
        bots = {i:Tactics.Bot(index) for i in (1,2)}
        controls = Game.HoldInput()
        controls.ticks = lambda running: 10 if running else 0
        visuals = SimpleNamespace(release_contacts=lambda:None)
        Game._advance(controls, space, Config.dt, 2, p, q, a, b, visuals,
                      bots=bots, ball=ball, jumps=Game.JumpInput())
        assert p.body.velocity.x > 0 > q.body.velocity.x
        assert Game._penalty_role(None, 1) == 0
        for i in (1,2):
            bots[i].reset()
            assert bots[i].plan == Tactics.PLANS[index-1]
    assert Config.dt == Config.DEFAULTS.dt == .022 and Settings._numeric_values(Config)['dt'] == 22
    assert Config.gamespan==60 and Config.aimscore==5
    assert not Config.DEFAULTS.halftime and not Config.DEFAULTS.practice_reset
    assert Config.item_rate in Config.ITEM_RATES and 1<=Config.item_limit<=10
    assert Config.DEFAULTS.item_rate == 1.0 and not Config.DEFAULTS.goal_replay
    assert Items.spawn_threshold() == max(0, 1 - 6.0 * Config.item_rate / Config.fps)
    assert Config.DEFAULTS.swap_ends and Config.DEFAULTS.music_enabled and Config.DEFAULTS.sfx_enabled
    Config.music_enabled = Config.sfx_enabled = True
    Config.swap_ends = True
    assert all(Environment.background(i).get_size()==(1050,750) for i in range(1, Environment.bgtotal+1))
    assert set(Items.enabled_items()).issubset(Items.itemlist)
    assert (Config.home_side, Config.home_advantage, Config.obstacle_layout) == (0, False, 0)
    assert not Obstacles.is_open(Config.obstacle_layout)
    assert Config.pitch_scale == 1 and Config.pitch_sizes == (.8, 1., 1.25)
    assert not Config.DEFAULTS.keep_items_after_goal
    assert not Config.DEFAULTS.away_goals and not Config.DEFAULTS.away_goals_extra
    assert Obstacles.CENTER_CIRCLE == 1 and Obstacles.layout(1) == ((525,260,90),)
    assert {"PKURed", "PKUBlack", "LiChaSheng", "ZhengXinShe", "Arsenal"} <= Wardrobe.TEAM_KITS.keys()
    assert all((Wardrobe.ROOT / (k+".png")).is_file() for k in (*Wardrobe.CLASSIC_KITS, *Wardrobe.TEAM_KITS))
    from Functions.KitAtlas import SHEETS
    assert set(Wardrobe.ATLAS_KITS) | set(Wardrobe.CHAMPIONS_KITS) == {key for keys in SHEETS.values() for key in keys}
    assert all((Wardrobe.ROOT / name).is_file() for name in SHEETS)
    assert Character.venue_factors(0, True) == Character.venue_factors(2, False) == (1., 1.)
    for home, factors in ((1, (1.1, .9)), (2, (.9, 1.1))):
        assert Character.venue_factors(home, True) == factors
        for side, factor in enumerate(factors, 1):
            normal = Character.effective_stats(side, factor)
            assert normal == (.45*factor, 125*factor, .022*factor, 125*factor)
            assert Character.effective_stats(side, factor, True) == (*normal[:3], 125)
    for index in range(1, len(Obstacles.COUNTS)):
        assert Obstacles.is_open(index) == (index == Obstacles.OPEN_CEILING)
        points = Obstacles.layout(index)
        assert len(points) == Obstacles.COUNTS[index]
        assert all(0 < y-r and y+r < Environment.ground for x,y,r in points)
        mirror = {(Environment.pitch_width-x,y,r) for x,y,r in points}
        symmetric = set(points) == mirror
        boards = Obstacles.boards(index)
        mirror = {(1050-x,y,1050-u,v,r) for x,y,u,v,r in boards}
        assert (symmetric and set(boards)==mirror) == (index not in Obstacles.ASYMMETRIC)
        assert Obstacles.ceiling_drop(index) == (192 if index==Obstacles.LOW_CEILING else 0)
    # 自检使用虚拟音频驱动，确认所有音效都能从程序目录加载。
    if pygame.mixer.get_init():
        for path in (*MenuAudio.TRACKS, MenuAudio._TOURNAMENT):
            pygame.mixer.music.load(str(path))
            pygame.mixer.music.unload()
        pygame.mixer.music.load("Resources/terraces.ogg")
        pygame.mixer.music.unload()
        for play_sound in (GoalSound.play, GoalSound.kick, GoalSound.kickoff,
                           GoalSound.halftime, GoalSound.fulltime):
            play_sound()
        GoalSound.bounce(110)
        GoalSound.post(180)
        GoalSound.fans(1, 1, "support1")
        GoalSound.fans(2, 1, "support1")
        GoalSound.fans(0, 0, "support2")
        assert set(GoalSound._sounds) == {"goal_cheer", "kick", "kickoff", "halftime", "fulltime",
                                         "bounce", "post", "support1", "support2", "boo"}
        GoalSound._sound("body")
        assert len(GoalSound.ITEMS)==21
        for name in (*GoalSound.ITEMS.values(),"drop","fall","squelch","splash"):
            GoalSound._sound("item_"+name)
        assert pygame.mixer.Sound("Resources/moonwalk.ogg").get_length()>0
        assert all(sound.get_length() > 0 for sound in GoalSound._sounds.values())
        pygame.mixer.stop()
        Config.obstacle_layout = Obstacles.LOW_CEILING
        assert GoalSound.field_gain() == 1.2
        assert all(GoalSound._sound(name).get_length()==sound.get_length()
                   for name, sound in GoalSound._sounds.items())
        Config.obstacle_layout = 0
        assert GoalSound.field_gain() == 1.0
    Config.waittime = 0
    Config.mpause = False
    assert Character.PORTRAIT_SIZE == (320, 360)
    assert Character.p1scaled[0].get_size() == Character.p2scaled[0].get_size() == (76,81)
    for player in Character.characterlist:
        for side in (1, 2):
            for portrait in player.sides[side - 1]:
                assert portrait.get_size() == Character.PORTRAIT_SIZE, (player.name, side)
    Statistics.ballhalf1 = Statistics.ballhalf2 = 30
    for page in (Menu.Menu, Menu.Customs, Menu.Wardrobe, Menu.Aboutitems, Settings.Config,
                 lambda: Settings.Config(advanced=True), Game.Mode, Game.Help, Statistics.Statistics):
        try:
            page()
        except FrameReady:
            pass
    Config.home_side, Config.home_advantage = 2, True
    for mode, Config.obstacle_layout, Config.pitch_scale in zip(
            ("Time", "Score", "Penalty", "HomeAway", "Golden", "Free"),
            (1,10,Obstacles.OPEN_CEILING,12,3,Obstacles.LOW_CEILING), Config.pitch_sizes*2):
        importlib.reload(Game)
        importlib.reload(Timing)
        Config.mode = Config.mode0 = mode
        try:
            Game.Game()
        except FrameReady:
            assert (Environment.goal1scale, Environment.goal2scale) == Config.pitch_goals()
            assert abs(Environment.goal_height1 * Config.pitch_scale - 210*Config.goal_scales[0]) < 1e-6
            assert (Environment.bar1, Environment.bar2) == Environment.goal_posts(Config.pitch_zoom())
    Config.home_side, Config.home_advantage, Config.obstacle_layout = 0, False, 0
    Config.pitch_scale = 1.0
    Items.resetphysics()
    # 用两回合的小样本校验统计归属、边界和图表渲染。
    first = SimpleNamespace(home_player=1, score1=2, score2=1)
    assert LegStats.away_winner((first,), 2, 0, 1) == 2
    assert LegStats.away_winner((first,), 2, 1, 2) == 0
    assert LegStats.away_winner((first,), 2, 2, 3) == 1
    assert LegStats.away_winner((first,), 2, 0, 0) == 0
    for owner in (1, 2):
        assert Items.effect("Slopepos",owner)[2] == owner
        assert Items.effect("Slopeneg",owner)[2] == 3-owner
        assert Items.effect("Powershootpos",owner)[2] == owner
        assert Items.effect("Powershootneg",owner)[2] == 3-owner
    assert Items.shot_multiplier("Powershootpos")==2.5 and Items.shot_multiplier("Powershootneg")==2.5
    assert Items.ITEM_GROUPS[-1] == Items.itemlist[-1] == "Streaker"
    for name in ("Pit", "Mud", "Pond"):
        assert Items.effect(name, 1)[::2] == (name, 0)
    hidden = MatchData.MatchLog(0)
    hidden.sample(5, 525, None, 610)
    assert sum(hidden.players[0]) == 0 and sum(hidden.players[1]) == 5
    legs = []
    for leg, seconds, x in ((1,1,77),(2,2,973)):
        log = MatchData.MatchLog(leg)
        left, right = (100,930) if leg == 1 else (120,950)
        log.sample(seconds,x,left,right)
        if leg==2:
            log.shoot(1,(1050,650),1.5,penalty=True)
            log.goal(1,2)
            log.header(1,(490,510),3)
            log.clear_touch()
            assert log.goal(1,4) is None and len(log.shots)==1
            log.header(2,(420,325),5)
            log.follow((130,560))
            log.follow((120,570))
            log.follow((95,590))
            assert log.goal(2,6).header
            log.shoot(1,(540,245),7)
            log.follow((920,520))
            log.follow((930,530))
            log.follow((960,545))
            assert log.goal(1,8) is log.shots[-1]
        part = SimpleNamespace(duration=60,players=(Character.p1,Character.p2),goal_scales=(0.8,1.25),
                               col1=Character.p1.col,col2=Character.p2.col)
        log.capture(part)
        for side in ("1","2"):
            for name in ("score","dist","jump","touch","att","hitbar"):
                setattr(part,name+side,0)
            for name in ("scorelist","ic","ict"):
                setattr(part,name+side,[])
        legs.append(part)
    legs[1].scorelist1 = [MatchData.HeaderTime(6)]
    legs[1].score1 = 1
    legs[1].scorelist2 = [MatchData.PenaltyTime(2), MatchData.ShotTime(8)]
    legs[1].att2 = legs[1].score2 = 2
    data = SimpleNamespace(periods=legs)
    LegStats.combine(data)
    assert data.ballhalf2 == 3 and sum(data.p1_bins) == sum(data.p2_bins) == 3
    assert (data.shots[0].player, data.shots[0].x, data.shots[0].y, data.shots[0].goal) == (2,0,49,2)
    assert [(s.x,s.y) for s in data.shots[1:]] == [(59,25),(48,18)]
    assert legs[0].ball_bins[7] == 1 and legs[1].ball_bins[7] == 2
    assert data.ball_bins[7] == data.p1_bins[9] == data.p2_bins[88] == 3
    assert data.goal_scales == (0.8,1.25)
    assert data.scorelist2 == [62,68] and legs[1].scorelist2 == [2,8] and not legs[0].shots
    assert data.scorelist2[1].shot and data.shots[2].goal == 8
    assert data.scorelist2[0].penalty and data.shots[0].penalty
    assert data.scorelist1 == [66] and data.scorelist1[0].header
    assert data.headers1 == legs[1].headers1 == 1 and data.headers2 == data.att1 == 0
    assert data.shots[1].header and data.shots[1].player == 1 and data.shots[1].goal == 6
    assert data.shots[1].path == ((630,325),(920,560),(925,565))
    assert data.shots[2].crossing == (125,525)
    Config.mode = Config.mode0 = "HomeAway"
    assert "(P)" in StatCharts._shot_label(data.shots[0], data.players)
    header_tip = StatCharts._shot_label(data.shots[1], data.players)
    assert header_tip.endswith(tr("Header") + ' 6"') and "(H)" not in header_tip
    assert tr("Shot goal") in StatCharts._shot_label(data.shots[2], data.players)
    assert [row[0] for row in Statistics._rows(data)][-3:] == ["Attempts","Headers","Hit Bars"]
    data.leg_break = False
    events = Statistics._events(data)
    hints = Statistics._timeline(pygame.Surface((1050,750)), events, data)
    assert len(hints.goals)==3 and all(hints.goal_at(pos) is record for pos,record in hints.goals.items())
    assert any("GOAL" in label and label.endswith(' 2"(P)') for _, label in hints)
    assert all("(H)" not in label for _,label in hints)
    assert any(tr("Header") in label and label.endswith(' 6"') for _,label in hints)
    assert any(tr("Shot goal") in label and label.endswith(' 8"') for _,label in hints)
    scene = pygame.Surface((1050,750))
    for view in StatCharts.VIEWS[1:]:
        hits = StatCharts.draw(scene,view,data)
        if view == "Shot map":
            assert len(hits.ends) == 2
            for end in hits.ends:
                assert Statistics._hover(scene.copy(),hits,end,{})[0] == end
    # 次回合左侧是 P2。乌龙球按最后触球者提示，原射门不再重复列出。
    own = MatchData.MatchLog(2, pitch_now=lambda: MatchData.PitchState((0.8,1.25)))
    own.shoot(1,(310,485),1)
    own.follow((95,580))
    assert own.goal(2,2.3) is None
    own.capture(data)
    event, = data.other_goals
    assert event.player == 1 and event.own_by == 2 and data.shots[0].goal is None
    hits = StatCharts.draw(scene,"Shot map",data)
    assert len(hits)==1 and len(hits[0][1])==1
    label = hits[0][1][0][0]
    assert label.startswith("P2 ") and label.endswith('3" (OG)')
    # 上角使用和障碍相同的半透明色块。
    assert scene.get_at((250,338)) != scene.get_at((550,338))
    # 换边后的决胜点球独立计数，保留原射门和乌龙球。同格提示按主罚顺序排列。
    Config.mode = "Penalty"
    shootout = MatchData.MatchLog(0, data, swapped_penalties=True)
    for side, scored in ((1, True), (2, False)):
        flight = MatchData.Flight((525,635))
        flight.follow((950 if side==1 else 410,555))
        if not scored:
            flight.follow((409,554))  # 比采样间距更短的最后一步
        shootout.record_kick(side,(525,635),1,scored,flight)
        flight.follow((525,635))  # 归位不能改写本轮轨迹
    shootout.capture(data)
    assert len(data.shots)==1 and data.shots[0].own_goal and len(data.other_goals)==1
    assert [s.player for s in data.penalty_shots]==[2,1]
    made, missed = data.penalty_shots
    assert made.crossing[0]==125 and missed.crossing is None
    assert missed.path==((525,635),(640,555),(641,554))
    kicks = StatCharts.draw(scene,StatCharts.PENALTY_MAP,data)
    texts = [text for _,rows in kicks for text,_ in rows]
    assert len(texts)==2 and tr("Scored") in texts[0] and tr("Missed") in texts[1]
    assert all(tr("Kick {}",1) in t and "(OG)" not in t for t in texts)
    assert len(kicks.ends)==len(kicks.stops)==1
    stop, = kicks.stops
    assert scene.get_at(stop)[:3]==StatCharts.MISS_GRAY
    assert Statistics._hover(scene.copy(),kicks,stop,{})[0]==stop
    assert StatCharts.draw(scene,"Shot map",data)[0][1][0][0]==label
    # 在打包程序中也验证录制、解码、同点进球选择和统计预览，不写入用户的录像目录。
    recorder = GoalReplay.Recorder()
    recorder.sample(scene, 0)
    recorder.touch(.5)
    recorder.sample(scene, .5)
    recorder.sample(scene, 1.5)
    clip = recorder.goal(scene, 2)
    recorder.after(scene, .5)
    assert len(clip.sequence)==125 and clip.fps==50
    assert (clip.sequence[0],clip.sequence[25],clip.sequence[100],clip.sequence[-1])==(0,1,3,4)
    for slow, duration in ((True,5000),(False,2500)):
        player = GoalReplay.Player(clip,slow=slow)
        assert player.duration == duration
        player.draw(scene,scene.get_rect(),duration*4//5)
        assert player.last == 3 and clip.fps == 50
    assert kicks.goal_at(next(iter(kicks.ends))) is made
    shootout.penalty_shots[0].clip = clip
    for i in (2,3):
        flight = MatchData.Flight((525,635))
        flight.follow((950,555))
        shootout.record_kick(1,(525,635),i,True,flight,clip)
    shootout.capture(data)
    kicks = StatCharts.draw(scene,StatCharts.PENALTY_MAP,data)
    end, = kicks.ends
    assert Statistics._hover(scene.copy(),kicks,end,{end:2}) == (end,2,2)
    assert kicks.goal_at(end,{end:2}) is data.penalty_shots[-1]
    data.pen1, data.pen2 = [False], [True,True,True]
    marks = Statistics._shootout(scene,0,data)
    assert len(marks.goals)==3 and all(marks.goal_at(p).clip is clip for p in marks.goals)
    preview = GoalReplay.Preview()
    preview.draw(scene,kicks.goal_at(end),end)
    assert preview.player.duration == 2500
    assert preview.rect.contains(preview.player.button)
    # 打包后也实际绘制选人、赛程、积分榜、签表、颁奖和赛事对局首帧，不写赛事存档。
    count = len(Character.characterlist)
    faces = Tournament.TournamentSave.prepare()
    # 程序版也检查欧冠素材、三种模式、换脸、晋级、决赛及读档重演，全部仅在内存中进行。
    from Functions import ChampionsPhotos, WorldStars
    assert all(ChampionsPhotos.still(i, j, (72,81)) for i in range(50) for j in range(3))
    for variant in range(3):
        cl = Tournament.ChampionsSetup(faces)
        cl.change(('choice',variant))
        cl.draw(True)
        cl.draw(False)
        if cl.wild and cl.custom:
            cl.change(('change_face', 0))
            cl.draw(False)
            cl.change(('custom',cl.custom[0]))
        cl_game = Tournament.TournamentSave.Progress(*cl.entries(), seed=721)
        cl_season = cl_game.season
        with Tournament._competition(cl_season):
            assert cl_season.in_prelim and len(cl_season.teams)==40
            Tournament.Slots({1: (cl_game, '2026-12-24  10:00')}, False).draw()
            Tournament.Draw(cl_season).draw()
            Tournament.Board(cl_season).draw()
            if cl_season.next_match:
                m = cl_season.next_match
                cl_game.update(([(2,0) if m.a.human else (0,2)]*2, None))
            else:
                cl_game.update(None)
            assert len(cl_season.rounds)==8 and [len(p) for p in cl_season.pots]==[9]*4
            Tournament.Draw(cl_season).draw()
            Tournament.Board(cl_season).draw()
            while not cl_season.champion:
                if cl_season.bracket and len(cl_season.bracket) <= 2:
                    Tournament.Draw(cl_season).draw()
                    Tournament.Board(cl_season).draw()
                m = cl_season.next_match
                if m:
                    cl_game.update(([(2,0) if m.a.human else (0,2)]*(1+m.two_legs),None))
                else:
                    cl_game.update(None)
            assert cl_season.champion.human and not cl_season.bracket[-1][0].two_legs
            assert sum(not m.bye for day in cl_season.days for m in day)==171
            import json
            loaded = Tournament.TournamentSave.Progress._restore(faces, 1, json.loads(json.dumps(cl_game.data)))
            assert loaded.season.champion == cl_season.champion
        WorldStars._draw(cl.scene, variant, (0,0))
    setup = Tournament.Setup(faces)
    setup.draw(True, False)
    assert setup.default == 'players'
    setup.change(('players', 2))
    setup.draw(False, False)
    assert setup.default == 'draw'
    assert not any(Character.characterlist[i].key.startswith('reserve-') for i in setup.faces)
    for mode, size in (('league', 36), ('league', 12), ('league_ko', 8), ('league_ko', 12),
                       ('swiss', 16), ('swiss', 9), ('swiss', 36), ('groups', 4), ('groups', 6), ('groups', 12),
                       ('groups', 16), ('groups', 18), ('groups', 36), ('cup', 6), ('cup', 12),
                       ('cup', 36), ('cup', 16), ('cup', 8)):
        Tournament.Trophies.cycle(1)
        setup.change(('mode', mode))
        setup.change(('size', size))
        if mode == 'groups' and size >= 18:
            setup.change(('group_count', 5 if size == 18 else 9))
            setup.change(('qualified_count', 16 if size == 18 else 24))
            setup.change('group_rules')
            setup.draw(True, False)
            setup.change(setup.default)
        setup.home_away = setup.final_two = True
        setup.third_place = mode != 'league'
        setup.custom_fields = True
        setup.random_neutral = True
        setup.change(('difficulty', 0 if mode == 'league' else 6))
        setup.draw(True, False)
        if size > min(len(setup.faces), len(setup.kits)):
            assert setup.resource_error()
            continue
        progress = Tournament.TournamentSave.Progress(*setup.entries(), seed=73)
        season = progress.season
        assert all(p.level == (1 if mode == 'league' else 5) for p in season.teams if not p.human)
        assert season.custom_fields
        assert len(set(season.cpu_venues.values())) == size - len(season.humans)
        assert season.seeded == (mode in ('cup','groups'))
        assert season.trophy == Tournament.Trophies.selected
        Tournament.Draw(season).draw()
        assert len({team.face for team in season.teams}) == size
        assert len({team.kit for team in season.teams}) == size
        if size >= 7:
            assert {t.style for t in season.teams if not t.human} == set(range(1, 6))
        page = Tournament.Board(season)
        page.draw()
        if mode in ('league','league_ko','swiss'):
            assert all(m.host == 1 for day in season.rounds for m in day)
            progress.set_home_left(False)
            assert any(m.host == 2 for day in season.rounds for m in day)
        if mode == 'swiss':
            assert len(season.pots) == 4
            assert sum(len(day) for day in season.rounds) == 4*size
        if mode == 'cup':
            assert sum(m.bye for m in season.bracket[0]) == {6: 2, 8: 0, 12: 4, 16: 0, 36: 28}[size]
        if season.wildcards:
            page.change(('tab', 'wildcard'))
            page.draw()
            assert len(page.advancing) == season.qualified_count
        page.change(('tab', 'games'))
        page.draw()
        while not season.champion:
            if season.in_bronze:
                assert not season.in_final and season.current == [season.bronze]
                page.focus_round()
                page.draw()
            m = season.next_match
            progress.update(([(1, 0)]*(1+m.two_legs), None) if m else None)
        if mode != 'league':
            assert season.bronze.winner and season.bronze.winner != season.champion
            assert 0 < season.bronze.neutral_layout < len(Obstacles.NAMES)
            if mode == 'groups':
                assert season.group_seeds
                assert season.knockout_seeds <= season.group_seeds
                Tournament.Draw(season).draw()
            elif mode == 'cup':
                assert season.knockout_seeds
            else:
                assert season.clinched is None and season.champion in season.qualifiers()
                Tournament.Draw(season).draw()
        page.focus_round()
        page.draw()
        Tournament.Slots({1: (progress, '2026-12-21  10:00'), 2: (None, '')}, False).draw()
        try:
            Tournament._ceremony(season)
        except FrameReady:
            pass
    from Functions import FieldArt
    for trophy in range(len(Tournament.Trophies.FILES)):
        FieldArt.stadium(Environment.FINAL_BACKGROUNDS[0], trophy=trophy)
    m = season.bracket[-1][0]
    try:
        Tournament.TournamentMatch.play(m.a, m.b, m.host, True, m.two_legs, m.level,
                                       stage=Tournament.t('杯赛 · 决赛', 'Cup · Final'), is_final=True)
    except FrameReady:
        pass
    assert Config.fixture is None
    del Character.characterlist[count:]
    pygame.quit()
    print("Self-test passed", Language.current)

if __name__ == "__main__":
    if testing:
        if smoke:
            from Functions.MacDialogs import smoke_test
            smoke_test()
        self_test()
    else:
        Main(Platform)

