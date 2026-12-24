# -*- coding: utf-8 -*-
"""常用设置、键位与名称、高级设置。"""
import sys
import pygame
from Functions import Button as u, Config as f, Display as display, Environment as e
from Functions import FieldArt as art, Language, Character
from Functions.Language import tr


_DIGITS = {getattr(pygame, "K_"+prefix+str(n)):str(n)
           for prefix in ("","KP") for n in range(10)}
_FIELDS = (("waittime",'Kickoff delay (")',418,150),
           ("stoptime",'Goal wait (")',418,190),
           ("dt","Game speed",418,310),
           ("fps","FPS limit",418,350))
_RATES = ("Very low", "Low", "Medium", "High", "Very high", "Maximum")
_ITEM_FIELDS = (("item_rate", "Item frequency", f.ITEM_RATES, 506),
                ("item_limit", "Pickup limit", tuple(range(1,11)), 549))
_SWITCHES = (("FULLSCREEN?", display, "fullscreen"), ("RESIZABLE WINDOW?", display, "resizable"),
             ("PAUSE WHEN MOUSE OUT OF PITCH?", f, "mpause"))
_HOME_AWAY = (("Swap ends in leg 2", "swap_ends", 104, 385),
              ("Swap keys in leg 2", "swap_keys", 104, 415),
              ("Away goals", "away_goals", 538, 385),
              ("Away goals in extra time", "away_goals_extra", 538, 415))
_KEY_OPTIONS = (("single_player_keys", "Single-player keys", ("NO", "YES")),
                ("solo_wad", "Move and jump", ("↑  ←  →", "W  A  D")),
                ("solo_p", "Shoot", ("Space", "P")),
                ("shirt_names", "Display names", ("Player names", "Shirt names")))


def _edit(value, key, decimal):
    if key in (pygame.K_BACKSPACE, pygame.K_DELETE):
        return value[:-1]
    if decimal and key in (pygame.K_PERIOD, pygame.K_KP_PERIOD, pygame.K_COMMA) and "." not in value:
        return (value or "0")+"."
    if key in _DIGITS and len(value)<5:
        if "." not in value or len(value.split(".")[1])<2:
            return value+_DIGITS[key]
    return value


def _font_option(pitch, lang, center, mouse, buttons):
    rect = pygame.Rect(center-197, 445, 394, 104)
    art.panel(pitch,rect)
    art.label(pitch,tr("Chinese font" if lang=="zh" else "English font"),(center,465),20,art.MINT)
    art.label(pitch,u.selected_fonts[lang],(center,496),24,art.WHITE,288)
    sample = "大头足球  进球！" if lang=="zh" else "Kick Off   2 - 1"
    art.label(pitch,sample,(center,528),23,art.GOLD,282)
    for step in (-1,1):
        button = pygame.Rect(0,0,54,80)
        button.center = x,y = (center+step*173,rect.centery)
        ink = art.YELLOW if button.collidepoint(mouse) else art.MINT
        pygame.draw.lines(pitch,ink,False,[(x-step*6,y-11),(x+step*6,y),(x-step*6,y+11)],4)
        buttons.append((button, lang, step))


def _numeric_values(source):
    return dict(fps=source.fps, waittime=source.waittime,
                dt=round(source.dt*1000), stoptime=source.stoptime,
                item_rate=source.item_rate, item_limit=source.item_limit,
                keep_items_after_goal=source.keep_items_after_goal)


def _item_options(pitch, mouse, values, dragging):
    """频率、上限都按档位等距显示，拖动、点击与滚轮共用同一组数值。"""
    art.panel(pitch,(104,445,408,174),art.MINT)
    art.label(pitch,tr("ITEMS"),(188,467),24,art.MINT,142)
    guide = art.button(pitch,(381,467),(228,30),tr("Enable / disable items"),21,mouse,art.MINT)
    sliders, arrows = [], []
    for name, title, options, y in _ITEM_FIELDS:
        art.label(pitch,tr(title),(188,y),21,limit=146)
        index = options.index(values[name])
        text = str(values[name])
        if name=="item_rate":
            # 英文只用 ASCII，保留用户所选英文字体。
            unit = "×" if Language.current=="zh" else "x"
            text = f"{tr(_RATES[index])}  {values[name]:g}{unit}"
        box = pygame.Rect(301,y-20,160,40)
        sliders.append((box,name,options))
        ink = art.YELLOW if dragging==name or box.collidepoint(mouse) else art.MINT
        art.label(pitch,text,(box.centerx,y-9),20,art.WHITE,155)
        points = [(box.left+round(i*box.width/(len(options)-1)),y+10) for i in range(len(options))]
        pygame.draw.line(pitch,art.RIM,points[0],points[-1],3)
        pygame.draw.line(pitch,ink,points[0],points[index],3)
        for i,point in enumerate(points):
            pygame.draw.circle(pitch,ink if i<=index else art.RIM,point,3)
        pygame.draw.circle(pitch,ink,points[index],8)
        pygame.draw.circle(pitch,art.NAVY,points[index],3)
        for direction in (-1,1):
            rect = pygame.Rect(0,0,34,40)
            x = box.centerx+direction*102
            rect.center = x,y
            enabled = 0<=index+direction<len(options)
            color = (art.YELLOW if rect.collidepoint(mouse) else art.MINT) if enabled else art.RIM
            pygame.draw.lines(pitch,color,False,[(x-4*direction,y-8),(x+4*direction,y),
                                                (x-4*direction,y+8)],4)
            arrows.append((rect,name,options,direction))
    return guide,sliders,arrows


def _keep_pickups_option(pitch, mouse, enabled):
    row = pygame.Rect(116,577,384,34)
    ink = art.GOLD if row.collidepoint(mouse) else art.WHITE
    art.label(pitch,tr("Keep pickups after goals"),(259,594),20,ink,270)
    art.button(pitch,(451,594),(86,28),tr("YES" if enabled else "NO"),20,mouse,
               art.MINT if enabled else art.RIM)
    return row


def _switch_row(pitch, mouse, x, y, title, enabled):
    row = pygame.Rect(x+11,y-13,386,26)
    ink = art.GOLD if row.collidepoint(mouse) else art.WHITE
    art.label(pitch,tr(title),(x+143,y),20,ink,253)
    art.button(pitch,(x+333,y),(101,23),tr("YES" if enabled else "NO"),19,mouse,
               art.MINT if enabled else art.RIM)
    return row


def _home_away_options(pitch, mouse):
    art.panel(pitch,(104,334,842,99),art.MINT)
    art.label(pitch,tr("Home & Away"),(525,355),23,art.MINT)
    return [(_switch_row(pitch,mouse,x,y,title,getattr(f,attr)),f,attr)
            for title,attr,x,y in _HOME_AWAY]


def _restore_defaults():
    defaults = f.DEFAULTS
    if display.fullscreen != defaults.fullscreen:
        display.toggle()
    if display.resizable != defaults.resizable:
        display.toggle_resize()
    f.halftime, f.stoppage, f.mpause = defaults.halftime, defaults.stoppage, defaults.mpause
    for _,attr,_,_ in _HOME_AWAY:
        setattr(f,attr,getattr(defaults,attr))
    u.all_caps = defaults.all_caps
    u.selected_fonts = u.default_fonts()
    return _numeric_values(defaults), _animation_values(defaults)


def _animation_values(source):
    return dict(goal_popup=source.goal_popup, end_popup=source.end_popup, goal_replay=source.goal_replay,
                single_player_keys=source.single_player_keys, solo_wad=source.solo_wad,
                solo_p=source.solo_p, shirt_names=source.shirt_names,
                music_enabled=source.music_enabled, sfx_enabled=source.sfx_enabled)


def _solo_hint(styles):
    if not styles['single_player_keys']:
        return tr("Vs CPU   P1   A D W Space     P2   ← → ↑ P")
    move, jump = ("A D", "W") if styles['solo_wad'] else ("← →", "↑")
    shoot = "P" if styles['solo_p'] else tr("Space")
    return tr("Vs CPU   {} Move   {} Jump   {} Shoot", move, jump, shoot)


def _key_options(pitch, mouse, styles, top):
    """同一个选项控制所有单人对局。"""
    art.panel(pitch, (104, top, 842, 246), art.MINT)
    art.label(pitch, tr("Keys & names"), (525, top+24), 28, art.MINT, 420)
    buttons = []
    for i, (key, title, labels) in enumerate(_KEY_OPTIONS):
        y = top+63+i*42
        enabled = key not in ('solo_wad', 'solo_p') or styles['single_player_keys']
        art.label(pitch, tr(title), (278, y), 23, art.WHITE if enabled else art.RIM, 310)
        for value, label in enumerate(labels):
            selected = value == styles[key] and enabled
            box = pygame.Rect(0, 0, 215, 35)
            box.center = 566+value*236, y
            edge = art.YELLOW if box.collidepoint(mouse) else art.MINT if selected else art.RIM
            art.panel(pitch, box, edge, 10, art.MINT if selected else (20,45,73))
            ink = art.NAVY if selected else art.WHITE if enabled else art.RIM
            caption = label if key == 'solo_wad' or label == 'P' else tr(label)
            art.label(pitch, caption, box.center, 22, ink, 196)
            buttons.append((box, key, bool(value)))
    if any(key == 'shirt_names' and box.collidepoint(mouse) for box,key,_ in buttons):
        hint = tr("Full names, short names and colors follow your choice.")
    elif not styles['single_player_keys']:
        hint = tr("Choose a key to turn single-player controls back on.")
    else:
        hint = _solo_hint(styles)
    art.label(pitch, hint, (525,top+226), 19, art.ICE, 784)
    return buttons


def _choose_keys(styles, buttons, pos):
    for box, key, value in buttons:
        if box.collidepoint(pos):
            styles[key] = value
            if key in ('solo_wad', 'solo_p'):
                styles['single_player_keys'] = True
            return


def _advanced(pitch, mouse, values, styles, focus, edit):
    art.panel(pitch, (104,76,408,305), art.MINT)
    art.label(pitch, tr("Match settings"), (308,107), 26, art.MINT, 376)
    fields = {}
    for name, label, x, y in _FIELDS:
        art.label(pitch,tr(label),(225,y-6 if name=="dt" else y),21,limit=204)
        if name=="dt":
            art.label(pitch,tr("Recommended 10–50"),(225,y+11),14,art.RIM,204)
        rect = pygame.Rect(0,0,78 if name=="stoptime" else 104,31)
        rect.center = x,y
        border = art.YELLOW if focus==name else art.MINT if rect.collidepoint(mouse) else art.RIM
        art.panel(pitch,rect,border,9,(22,49,77))
        text = edit if focus==name else f"{values[name]:g}"
        if focus==name and pygame.time.get_ticks()%1000<550:
            text += "|"
        art.label(pitch,text,rect.center,23,art.GOLD if focus==name else art.WHITE,rect.width-10)
        fields[name] = rect
    steps = []
    for step in (-1,1):
        button = art.button(pitch,(418+step*61,190),(34,29),"-" if step<0 else "+",24,mouse,art.MINT)
        steps.append((button,step))
    switches = []
    for y,title,key in ((230,"Half-time break","halftime"), (270,"STOP TIMING WHEN GOAL?","stoppage")):
        row = _switch_row(pitch,mouse,104,y,title,getattr(f,key))
        switches.append((row,f,key))

    art.panel(pitch, (538,76,408,180), art.MINT)
    art.label(pitch, tr("Animations"), (742,107), 26, art.MINT, 376)
    style_buttons = []
    for name,title,y in (("goal_popup","Goal animation",149),("end_popup","End animation",189)):
        art.label(pitch,tr(title),(634,y),21,limit=162)
        for popup,label in ((False,"Banner"),(True,"Popup")):
            button = pygame.Rect(0,0,96,32)
            button.center = (878 if popup else 775),y
            selected = styles[name]==popup
            rim = art.YELLOW if button.collidepoint(mouse) else art.MINT if selected else art.RIM
            art.panel(pitch,button,rim,11,art.MINT if selected else art.NAVY)
            art.label(pitch,tr(label),button.center,21,art.NAVY if selected else art.WHITE,86)
            style_buttons.append((button,name,popup))
    art.panel(pitch, (538,266,408,115), art.MINT)
    art.label(pitch, tr("Audio"), (742,289), 24, art.MINT)
    rows = []
    for title, key, y in (("Goal replay","goal_replay",229), ("Background music","music_enabled",322),
                          ("Sound effects","sfx_enabled",359)):
        rows.append((_switch_row(pitch,mouse,538,y,title,styles[key]),key))

    art.panel(pitch, (104,395,842,222), art.MINT)
    art.label(pitch, tr("Fonts"), (525,420), 26, art.MINT)
    font_buttons = []
    _font_option(pitch,"zh",318,mouse,font_buttons)
    _font_option(pitch,"en",732,mouse,font_buttons)
    row = _switch_row(pitch,mouse,325,580,"English all caps",u.all_caps)
    switches.append((row,u,"all_caps"))
    return fields, steps, switches, style_buttons, rows, font_buttons


def _main_options(pitch, mouse, values, styles, dragging):
    key_buttons = _key_options(pitch, mouse, styles, 76)
    switches = _home_away_options(pitch,mouse)
    guide,sliders,arrows = _item_options(pitch,mouse,values,dragging[1] if dragging else None)
    keep = _keep_pickups_option(pitch,mouse,values["keep_items_after_goal"])
    art.panel(pitch,(538,445,408,174),art.MINT)
    art.label(pitch,tr("Display & controls"),(742,467),24,art.MINT,372)
    for i,(title,obj,attr) in enumerate(_SWITCHES):
        row = _switch_row(pitch,mouse,538,506+i*44,title,getattr(obj,attr))
        switches.append((row,obj,attr))
    return key_buttons, switches, guide, sliders, arrows, keep


def _reset_button(pitch, mouse):
    rect = pygame.Rect(104, 16, 208, 44)
    # 矢量回转箭头在所有字体下都能显示。
    color = art.WHITE if rect.collidepoint(mouse) else art.MINT
    art.panel(pitch,rect,art.MINT,13,color)
    pygame.draw.circle(pitch,art.NAVY,(133,38),11,3)
    pygame.draw.polygon(pitch,color,[(133,38),(116,33),(116,52),(128,52)])
    pygame.draw.polygon(pitch,art.NAVY,[(120,39),(120,28),(130,36)])
    art.label(pitch,tr("Reset all"),(224,38),24,art.NAVY,148)
    return rect


def Config(advanced=False):
    pygame.init()
    pitch = display.open_page((e.pitch_width,e.pitch_height))
    def show_caption():
        pygame.display.set_caption(Language.caption(tr("Advanced settings" if advanced else "SETTINGS")))

    show_caption()
    pygame.key.set_repeat()
    clock = pygame.time.Clock()
    values = _numeric_values(f)
    styles = _animation_values(f)
    focus = dragging = None
    edit = ""
    notice = restored_until = 0

    def commit():
        nonlocal focus
        if focus and edit:
            if focus=="stoptime":
                values[focus] = min(f.MAX_GOAL_WAIT, float(edit))
            else:
                values[focus] = max(1 if focus=="fps" else 0, int(edit))
        focus = None

    def set_slider(slider, x):
        box,name,options = slider
        fraction = min(1,max(0,(x-box.left)/box.width))
        values[name] = options[round(fraction*(len(options)-1))]

    def step_slider(name, options, delta):
        index = options.index(values[name])
        values[name] = options[min(len(options)-1,max(0,index+delta))]

    while True:
        mouse = display.mouse_pos()
        pitch.blit(art.stands(e.bgnum),(0,0))
        reset = _reset_button(pitch,mouse)
        flip = art.button(pitch,(838,38),(216,44),
                          tr("Back to settings" if advanced else "Advanced settings"),23,mouse,art.MINT)
        art.label(pitch,tr("Advanced settings" if advanced else "SETTINGS"),(525,38),43,art.YELLOW,351)
        # 每帧只注册当前页的点击区域。切页时复用同一份未提交的偏好。
        guide = keep_row = None
        fields = {}
        key_buttons = sliders = arrows = steps = style_buttons = style_rows = font_buttons = ()
        if advanced:
            fields,steps,switches,style_buttons,style_rows,font_buttons = _advanced(
                pitch, mouse, values, styles, focus, edit)
        else:
            key_buttons,switches,guide,sliders,arrows,keep_row = _main_options(
                pitch, mouse, values, styles, dragging)

        hint = ''
        if keep_row and keep_row.collidepoint(mouse):
            hint = "Uncollected items keep their remaining time."
        for row,key in style_rows:
            if row.collidepoint(mouse):
                if key == "music_enabled":
                    hint = "Menu music, stadium ambience and Moonwalk"
                elif key == "sfx_enabled":
                    hint = "Kicks, whistles, cheers and item sounds"
        if pygame.time.get_ticks()<notice:
            art.label(pitch,tr("Settings not saved"),(525,637),21,art.GOLD)
        elif pygame.time.get_ticks()<restored_until:
            art.label(pitch,tr("Defaults restored"),(525,637),21,art.MINT)
        elif hint:
            art.panel(pitch,(224,624,602,26),None,8)
            art.label(pitch,tr(hint),(525,637),19,art.ICE,582)
        apply = art.button(pitch,(525,682),(260,59),tr("APPLY"),37,mouse)

        for event in display.events():
            if event.type==pygame.QUIT:
                pygame.quit()
                sys.exit()
            if focus and event.type==pygame.KEYDOWN:
                if event.key in (pygame.K_RETURN,pygame.K_KP_ENTER,pygame.K_TAB):
                    commit()
                elif event.key==pygame.K_ESCAPE:
                    focus = None
                else:
                    edit = _edit(edit,event.key,focus=="stoptime")
            elif advanced and event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                advanced = False
                show_caption()
                break
            if event.type==pygame.WINDOWFOCUSLOST:
                dragging = None
            if dragging and event.type in (pygame.MOUSEMOTION,pygame.MOUSEBUTTONUP):
                if event.type==pygame.MOUSEMOTION or event.button==1:
                    set_slider(dragging,display.canvas_pos(event.pos)[0])
                    if event.type==pygame.MOUSEBUTTONUP:
                        dragging = None
                continue
            if event.type==pygame.MOUSEWHEEL and event.y:
                for box,name,options in sliders:
                    if box.inflate(74,0).collidepoint(mouse):
                        commit()
                        restored_until = 0
                        step_slider(name,options,event.y)
            if event.type!=pygame.MOUSEBUTTONDOWN or event.button!=1:
                continue
            dragging = None
            pos = display.canvas_pos(event.pos)
            if reset.collidepoint(pos):
                focus,edit = None,""
                values,styles = _restore_defaults()
                restored_until = pygame.time.get_ticks()+1800
                notice = 0
                continue
            restored_until = 0
            commit()
            if flip.collidepoint(pos):
                advanced = not advanced
                show_caption()
                break
            if guide and guide.collidepoint(pos):
                # 从道具图鉴返回同一页，保留尚未应用的时间、频率等设置。
                from Functions import Menu
                Menu.Aboutitems(from_settings=True)
                show_caption()
                break
            for slider in sliders:
                if slider[0].inflate(8,0).collidepoint(pos):
                    dragging = slider
                    set_slider(slider,pos[0])
            for button,name,options,step in arrows:
                if button.collidepoint(pos):
                    step_slider(name,options,step)
            for name,rect in fields.items():
                if rect.collidepoint(pos):
                    focus,edit = name,""
            for rect,obj,attr in switches:
                if rect.collidepoint(pos):
                    if attr=="fullscreen":
                        display.toggle()
                    elif attr=="resizable":
                        display.toggle_resize()
                    else:
                        setattr(obj,attr,not getattr(obj,attr))
            for button,step in steps:
                if button.collidepoint(pos):
                    values["stoptime"] = min(f.MAX_GOAL_WAIT,max(0,round(values["stoptime"]+step*0.5,2)))
            for button,name,popup in style_buttons:
                if button.collidepoint(pos):
                    styles[name] = popup
            _choose_keys(styles, key_buttons, pos)
            if keep_row and keep_row.collidepoint(pos):
                values["keep_items_after_goal"] = not values["keep_items_after_goal"]
            for row,key in style_rows:
                if row.collidepoint(pos):
                    styles[key] = not styles[key]
            for button,lang,step in font_buttons:
                if button.collidepoint(pos):
                    options = list(u.FONTS[lang])
                    if options:
                        index = options.index(u.selected_fonts[lang])
                        u.selected_fonts[lang] = options[(index+step)%len(options)]
            if apply.collidepoint(pos):
                f.waittime = values["waittime"]
                f.dt, f.fps = values["dt"]/1000,values["fps"]
                f.stoptime = values["stoptime"]
                for key, value in styles.items():
                    setattr(f, key, value)
                Character.refresh_identities()
                saved = f.save_animation()
                f.item_rate, f.item_limit = values["item_rate"],values["item_limit"]
                f.keep_items_after_goal = values["keep_items_after_goal"]
                items_saved = f.save_items_config()
                if not (u.save_fonts() and saved and items_saved) and not notice:
                    notice = pygame.time.get_ticks()+3000
                    continue
                return "Menu"
        display.present()
        clock.tick(60)
