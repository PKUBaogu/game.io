"""道具说明页的循环演示。只读取当前阵容、球场和贴图，不改动比赛物理空间。"""
import math

import pygame

from Functions import Ball, Character as ch, Config as f, Environment as e, Items, Moonwalk, Slope
from Functions import FieldArt as art, GroundArt, GroundIcons
from Functions.Language import tr

WIDTH, HEIGHT = 916, 218
GROUND = 175
MID = WIDTH // 2
HOME = (228, WIDTH-228)
LANDING = 1.05
POND_WAIT = 1.0


def _patch_x(side):
    return MID + (-90 if side == 1 else 90)


def _goals():
    # 预览中的球门保留模式设置的相对高度，另存升高后的版本。
    factor = min(0.62, (GROUND-4)/(224*max(f.goal_scales)*1.25))
    result = {}
    for side, (front, back) in enumerate(((e.g1f, e.g1b), (e.g2f, e.g2b)), 1):
        for enlarged in (False, True):
            scale = factor*f.goal_scales[side-1]*(1.25 if enlarged else 1)
            bar = e.PREVIEW_POST if side == 1 else WIDTH-e.PREVIEW_POST
            parts = []
            for is_front, original in ((True, front), (False, back)):
                img = pygame.transform.smoothscale_by(original, scale)
                pos = e.goal_position(side, is_front, img, bar, GROUND-210*scale, scale)
                parts.append((img, pos))
            result[side, enlarged] = parts
    return result


def _moon_arc(t, speed):
    # 预览场比比赛场矮，以同一比例缩放重力和起跳速度。
    gravity = 250 * Moonwalk.GRAVITY_SCALE
    elapsed = t % (2*speed/gravity + 0.35)
    return max(0, speed*elapsed - gravity*elapsed**2/2)


class ItemPreview:
    def __init__(self):
        self.scene = pygame.Surface((WIDTH, HEIGHT))
        self.field = art.stadium(e.bgnum, WIDTH, HEIGHT, GROUND)
        self.goals = _goals()
        self.veil = pygame.Surface(self.scene.get_size(), pygame.SRCALPHA)
        self.art = {}
        self.names = {}
        for side, (player, kit, foot, sx, sy) in enumerate((
                (ch.p1, ch.shirts[ch.shirtnum1], ch.foot1image0, ch.shirtscalex1, ch.shirtscaley1),
                (ch.p2, ch.shirts[ch.shirtnum2], ch.foot2image0, ch.shirtscalex2, ch.shirtscaley2)), 1):
            self.names[side] = art.nameplate(player, side)
            for scale in (1, 1.5, 0.75):
                faces = tuple(ch.portrait(img, (round(76*scale),round(81*scale)))
                              for img in player.sides[side-1])
                self.art[side, scale] = (faces, ch.match_kit(kit,sx,sy,scale), foot)
            self.art[side, "Disable"] = pygame.image.load(f"Resources/Disablefoot{side}.png")
        self.balls = {"Bigball": pygame.transform.smoothscale_by(Ball.bimg, 1.5),
                      "Bouncyball": pygame.image.load("Resources/bouncyball.png"),
                      "Dullball": pygame.image.load("Resources/dullball.png")}
        self.mask = pygame.Surface((WIDTH, HEIGHT+18), pygame.SRCALPHA)
        pygame.draw.rect(self.mask, "white", self.mask.get_rect(), border_radius=16)
        self.mask = self.mask.subsurface((0,18,WIDTH,HEIGHT))
        self.rounded = pygame.Surface(self.scene.get_size(), pygame.SRCALPHA)

    def _player(self, side, tag, target, t, ramp, expression):
        scene = self.scene
        player = ch.p1 if side==1 else ch.p2
        applied = tag if side == target else None
        direction = 1 if side == 1 else -1
        scale = {"Big": 1.5, "Small": 0.75}.get(applied, 1)
        faces, shirt, foot = self.art[side, scale]
        head = faces[expression]
        x, y = HOME[side-1], GROUND
        kick = 0
        if ramp:
            if applied:
                # 在坡顶和坡底间往返，使用与比赛相同的接地角度。
                x = MID + ramp.direction*(ramp.run/2+78*math.sin(t*2.1))
            y = ramp.rest_y(x)
        elif applied in GroundIcons.TAGS:
            center = _patch_x(side)
            elapsed = t-LANDING
            if tag == "Pit" and elapsed >= 0:
                GroundArt.fall(scene,head,shirt,foot,center,GROUND,direction,elapsed,
                               origin=(center-direction*38,GROUND-36),patch_scale=.65)
                return
            edge = center-direction*(35 if tag == "Mud" else 38)
            x += (edge-x)*min(1,t/LANDING)
            if elapsed >= 0:
                if tag == "Mud":
                    applied = "Disable"
                    x += direction*elapsed*33
                elif tag == "Pond":
                    GroundArt.pond_fall(scene,head,shirt,foot,center,GROUND,direction,
                                        elapsed,POND_WAIT,(edge,GROUND-36),patch_scale=.65)
                    art.badge(scene,self.names[side],center-direction*55,GROUND+24,True,
                              player.col, player.secondary)
                    return
        elif tag == "PondKick":
            x = MID-direction*152 if applied else 82 if side==1 else WIDTH-82
            applied = None
        elif tag == "Moonwalk":
            y -= _moon_arc(t + side*0.43, 95)
        elif tag == "Jumpaug":
            # 两人同时起跳，175/125 的初速对应 1.96 倍的最高点。
            elapsed = (t+0.19) % 1.65
            velocity = 175 if applied else 125
            y -= max(0, (velocity*elapsed-125*elapsed**2)*1.28)
        elif tag == "Speedaug":
            phase = (t+0.2)*math.pi
            travel = 1.6 if applied else 1
            x += direction*(1-math.cos(phase))*42*travel
            y -= 4*abs(math.sin(phase*travel*4))
            if applied:
                behind = -direction if math.sin(phase)>0 else direction
                art.speed_lines(scene, x, y, behind)
        elif tag == "Power" and applied:
            kick = max(0, 1-(t%1.55)/0.32)
        elif tag == "Wind":
            x += (1 if target==1 else -1)*(36+16*math.sin(t*3))
        elif tag == "Slippery":
            x += direction*115*math.sin(t*2.6)
        elif tag == "Freeze" and not applied:
            x += direction*26*(1-math.cos(t*4))

        art.shadow(scene, x, 40*scale, GROUND, moon=tag=="Moonwalk", ramp=ramp)
        if applied == "Disable":
            foot = self.art[side, "Disable"]
        foot_pos = x+direction*(34*scale+28*kick), y-7*scale-10*kick
        if ramp:
            offset = pygame.Vector2(direction*34,29).rotate(-ramp.tilt(x,36*scale))*scale
            foot_pos = pygame.Vector2(x,y-36*scale)+offset
        art.player_art(scene,head,shirt,foot,x,y,scale,direction,foot_pos,ramp=ramp,
                       powered=applied=="Power", frozen=applied=="Freeze", injured=applied=="Disable")
        base = ramp.rest_y(x) if ramp else GROUND
        art.badge(scene, self.names[side], x, base+21, applied and tag not in ("Wind","Biggoal","Slope"),
                  player.col, player.secondary)

    def _ball(self, tag, target, name, t, ramp):
        scene = self.scene
        image = self.balls.get(tag, Ball.bimg)
        x, h = MID, 0
        if ramp:
            x -= ramp.direction*142
            h = 68*abs(math.sin(t*2.1))
        elif tag in GroundIcons.TAGS:
            direction = 1 if target == 1 else -1
            x += direction*120
            if tag == "Pit":
                # 等球员落入坑内，再演示球落入坑内后在中线重新开球。
                age = t-2.36
                edge = _patch_x(target)+direction*45
                if age < 0:
                    x += (edge-x)*max(0,age+1)
                elif age < .34:
                    q = age/.34
                    image = pygame.transform.smoothscale_by(image,1-.9*q*q)
                    art.stamp(scene,image,edge-direction*42*q,GROUND-17+32*q*q)
                    return
                else:
                    x = MID
                    h = max(0,130-190*(age-.34)**2)
            else:
                h = 65*abs(math.sin(t*2.7))
        elif tag == "Moonwalk":
            x += 110*math.sin(t*1.08)
            h = _moon_arc(t+0.25, 142)
        elif tag == "Power":
            direction = 1 if target == 1 else -1
            power = Items.shot_multiplier(name)
            progress = min(1, (t%1.55)*power*0.72)
            x = HOME[target-1]+direction*(57+575*progress)
            h = 4*117*progress*(1-progress) + 30*progress
            if progress < 1:
                trail = []
                for i in range(1, 8):
                    q = progress-i*0.028
                    if q >= 0:
                        prev = (x-direction*i*0.028*575, GROUND-17-4*117*q*(1-q)-30*q)
                        trail.append(prev)
                art.fireball(scene, trail)
        elif tag in ("Bouncyball", "Dullball", "Rain"):
            # 同一落高，按比赛中的地面与球弹性乘积计算每次反弹的初速。
            rebound = {"Bouncyball": 2.4, "Dullball": 0.6, "Rain": 1.5*0.6}[tag]*e.fel
            elapsed = t%2.2
            fall = 0.48
            h = 127*(1-(elapsed/fall)**2)
            if elapsed >= fall:
                elapsed -= fall
                for _ in range(5):
                    fall *= rebound
                    if elapsed < 2*fall:
                        h = 127*(fall**2-(elapsed-fall)**2)/0.48**2
                        break
                    elapsed -= 2*fall
                else:
                    h = 0
        elif tag == "Wind":
            # 每次阵风将球从上风端吹到下风端。
            travel = (t%1.7)/1.7
            x += (1 if target == 1 else -1)*(-125+280*travel**2)
            h = 22+78*4*travel*(1-travel)
        elif tag == "Slippery":
            x += 91*math.sin(t*3.5)
        elif tag == "Streaker":
            x += 125*math.sin(t*3)
            h = 88*abs(math.sin(t*3))
        art.shadow(scene, x, image.get_width()*0.51, GROUND, moon=tag=="Moonwalk", ramp=ramp)
        rotated = art.rolling_ball(image,(x-MID)/(image.get_width()/2))
        art.stamp(scene, rotated, x, GROUND-image.get_height()/2-h)

    def draw(self, pitch, pos, tag, target, name, t, owner=1):
        scene = self.scene
        field = art.lunar_pitch(WIDTH,HEIGHT,GROUND) if tag=="Moonwalk" else self.field
        ramp = Slope.Ramp(target,WIDTH,GROUND,60) if tag=="Slope" else None
        scene.blit(Slope.field(field,ramp) if ramp else field, (0,0))
        if tag == "Slippery":
            scene.blit(art.ice_floor(WIDTH, HEIGHT-GROUND+27), (0, GROUND-27))
        elif tag in GroundIcons.TAGS:
            # 全场道具可影响任一球员，这里由当前选中的球员演示。
            target = owner
            t %= LANDING+5 if tag == "Pit" else 3.1
            if tag=="Pond" and t>=LANDING+POND_WAIT:
                # 点球准备时清空场地，双方切回正常表情，球停在中点。
                tag = "PondKick"
            else:
                GroundArt.draw(scene,tag,_patch_x(owner),GROUND,t,scale=.65)
        hurt = tag in ("Freeze","Disable") or (tag in ("Pit","Mud") and t >= LANDING)
        pond_side = target if tag == "Pond" and t >= LANDING else 0
        faces = art.expressions(pond_side, hurt and target==1, hurt and target==2)
        for side in (1,2):
            raised = tag=="Biggoal" and side==target
            lift = round(GROUND-ramp.rest_y(HOME[side-1])) if ramp else 0
            for part,(x,y) in self.goals[side, raised]:
                scene.blit(part, (x,y-lift))
            if raised:
                # 标出原横梁高度，箭头指向变高后的球门。
                old_y = self.goals[side, False][0][1][1]+8
                new_y = self.goals[side, True][0][1][1]+8
                x = 118 if side==1 else WIDTH-118
                art.raised_goal(scene, x, old_y, new_y)
            self._player(side,tag,target,t,ramp,faces[side-1])
        if tag == "Streaker":
            x = MID+166*math.sin(2.9*t)
            art.shadow(scene,x,31,GROUND)
            art.stamp(scene, ch.skrimg, x, GROUND-44-14*abs(math.sin(t*9)))
        self._ball(tag, target, name, t, ramp)
        if tag == "Pond" and t >= LANDING:
            art.panel(scene,(MID-85,49,170,41),art.GOLD,13)
            art.label(scene,tr("Penalty!"),(MID,69),29,art.GOLD,150)
        if tag in ("Rain", "Sand", "Wind"):
            art.weather(scene, self.veil, tag, target, t)
        self.rounded.blit(scene, (0,0))
        self.rounded.blit(self.mask, (0,0), special_flags=pygame.BLEND_RGBA_MULT)
        pitch.blit(self.rounded, pos)
