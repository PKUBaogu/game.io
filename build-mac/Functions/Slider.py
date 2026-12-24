"""赛事设置和比赛统计共用的水平滑条，轨道两端均为可选位置。"""
import pygame

from Functions.FieldArt import GOLD, MINT, NAVY, RIM, WHITE


def index_at(x, x1, x2, count):
    if count <= 1 or x2 <= x1:
        return 0
    fraction = max(0, min(1, (x-x1)/(x2-x1)))
    return round(fraction*(count-1))


def draw(scene, x1, x2, y, index, count, hover=False, active=False):
    ink = GOLD if active else WHITE if hover else MINT
    step = (x2-x1)/max(1, count-1)
    x = x1+round(max(0, min(index, count-1))*step)
    pygame.draw.line(scene, RIM, (x1, y), (x2, y), 4)
    pygame.draw.line(scene, ink, (x1, y), (x, y), 4)
    # 统计页可精细滚动到每个像素；密集档位只标出两端。
    ticks = range(count) if count <= 50 and step >= 14 else (0, max(0, count-1))
    for i in ticks:
        pygame.draw.circle(scene, ink if i <= index else RIM, (x1+round(i*step), y), 4)
    pygame.draw.circle(scene, NAVY, (x, y), 14)
    pygame.draw.circle(scene, ink, (x, y), 12)
    for dx in (-3, 0, 3):
        pygame.draw.line(scene, NAVY, (x+dx, y-4), (x+dx, y+4), 2)
