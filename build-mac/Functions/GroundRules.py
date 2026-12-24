"""场地道具与球员归位。所有倒计时使用暂停时冻结的场内秒数。"""
import random

import pymunk

from Functions import Environment as e

WIDTHS = {"Pit": 200, "Mud": 50, "Pond": 200}
ABSENCE = 5.0


def reset_body(body, position):
    body.velocity = body.force = (0, 0)
    body.angle = body.angular_velocity = body.torque = 0
    body.position = position


def place(space, parts, x, hidden=False):
    """保持当前体型和关节，避免复位时脚与身体重叠或插入坡面。"""
    player, foot = parts
    pivot = next(j for j in player.body.constraints if isinstance(j, pymunk.PivotJoint))
    delta = pivot.anchor_a - pivot.anchor_b
    y = min(e.ground_at(x, player.radius), e.ground_at(x+delta.x, foot.radius)-delta.y)
    reset_body(player.body, (x, -500 if hidden else y))
    reset_body(foot.body, player.body.position + delta)
    for part in parts:
        part.filter = pymunk.ShapeFilter(mask=0) if hidden else pymunk.ShapeFilter()
        space.reindex_shapes_for_body(part.body)


def grounded(part):
    x, y = part.body.position
    return y >= e.ground_at(x, part.radius)-2


class Terrain:
    def __init__(self):
        self.patches = {}
        self.falls = {}
        self.injured = set()
        self.contacts = {}

    def remove(self, tag):
        self.patches.pop(tag, None)
        self.contacts.pop(tag, None)
        if tag == "Mud":
            self.injured.clear()

    def clearance(self, x):
        return min((abs(center-x)-WIDTHS[tag]/2 for tag, center in self.patches.items()),
                   default=e.pitch_width)

    def available(self, tag):
        radius = WIDTHS[tag]//2
        for x in range(e.bar1+radius, e.bar2-radius+1, 5):
            # 给中点罚球和深坑后的空中开球预留落地空间。
            if tag=="Pit" and abs(x-e.pitch_width/2) < radius+60:
                continue
            if self.clearance(x) >= radius+5:
                yield x

    def spawn(self, tag, avoid):
        self.remove(tag)
        radius = WIDTHS[tag]//2
        choices = list(self.available(tag))
        # 为最后一种地块预留空间，避免再次拾取时移动其他已生效的地块。
        remaining = WIDTHS.keys() - self.patches.keys() - {tag}
        if len(remaining)==1:
            other = remaining.pop()
            candidates = list(self.available(other))
            gap = radius + WIDTHS[other]//2 + 5
            choices = [x for x in choices if any(abs(x-y)>=gap for y in candidates)]
        free = [x for x in choices if all(abs(x-pos)>radius+40 for pos in avoid)]
        self.patches[tag] = random.choice(free or choices)

    def touches(self, tag, parts):
        center = self.patches.get(tag)
        if center is None:
            return False
        radius = WIDTHS[tag]/2
        # 踩到烂地看脚和身体各自的着地点。掉入深坑、池塘需要重心进入范围。
        body_x = parts[0].body.position.x
        return any(abs((p.body.position.x if tag=="Mud" else body_x)-center) <= radius
                   and grounded(p) for p in parts)

    def observe(self, ball, groups):
        """物理子步内记下首次接触，避免同帧弹出坑口漏判或按玩家编号抢罚。"""
        if self.touches("Pit", (ball,)):
            self.contacts.setdefault("Pit", set()).add(0)
        for side, parts in groups.items():
            if side in self.falls or side in self.contacts.get("Pit", ()):
                continue
            if self.touches("Pit", parts):
                self.contacts.setdefault("Pit", set()).add(side)
                continue
            if side not in self.injured and self.touches("Mud", parts):
                self.contacts.setdefault("Mud", set()).add(side)
            if self.touches("Pond", parts):
                self.contacts.setdefault("Pond", side)
        return "Pond" in self.contacts or 0 in self.contacts.get("Pit", ())

    def fall(self, space, side, parts, now):
        self.falls[side] = self.patches["Pit"], now
        self.park(space, side, parts)

    def park(self, space, side, parts):
        if side in self.falls:
            place(space, parts, self.falls[side][0], hidden=True)

    def restore(self, space, side, groups, ball):
        self.falls.pop(side)
        other = groups[3-side][0].body.position
        home = e.bar1+95 if side == 1 else e.bar2-95

        def safe(x):
            gap = min(self.clearance(x)-45, abs(x-ball.body.position.x)-80)
            if 3-side not in self.falls:
                gap = min(gap, abs(x-other.x)-120)
            return min(0, gap), -abs(x-home)

        x = max(range(e.bar1+35, e.bar2-34, 5), key=safe)
        place(space, groups[side], x)
