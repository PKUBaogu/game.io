"""球星的三种表情。保留原 PNG，载入时根据逐张标记生成朝向右侧的 P1 纹理。"""
from functools import lru_cache
from math import asin, cos, radians, sin
from pathlib import Path
import pygame
from Functions.ChampionsRoster import STAR_KEYS

ROOT = Path('Resources/Character/WorldStars')

# 行号与 star-01…50 对齐，依次为常态、进球、失球。L/R 标记原图方向。
# 小写是接近正面的照片，在翻至正确一侧后再让头部略向右转。
POSES = tuple("""
    lLr LRR lLR lRr LLR lLL Lrr Lrr llL RrR
    rRl RLR LLR RLL llR Rrl llL RLL RRr LLR
    rrR lRL lLR lRL rLR rrR rrr RLl rlL RrL
    RRL LRL rRr LRR rLL RLr lLL lrL lLL llR
    lRl rRl RLl LLL RRr rrR RRR rrL RLL LRL
""".split())


def _turn_right(source):
    """把近正面头像作为圆弧面纹理，按 18 度偏航角正交投影，固定轮廓的左右边界。"""
    width, height = source.get_size()
    box = source.get_bounding_rect(96)
    if box.width < 2:
        return source
    arc, yaw = radians(63), radians(18)
    # 反求相机所见的每列对应的纹理坐标，水平方向二倍采样。
    mid = box.left + box.width / 2
    radius = box.width / (2 * sin(arc))
    projected = pygame.Surface((width * 2, height), pygame.SRCALPHA)
    for x in range(width * 2):
        u = (x + .5) / 2
        if box.left < u < box.right:
            angle = asin((u - mid) * cos(yaw) / radius + cos(arc) * sin(yaw)) - yaw
            u = mid + radius * sin(angle)
        projected.blit(source, (x, 0), (int(u), 0, 1, height))
    return pygame.transform.smoothscale(projected, source.get_size())


@lru_cache(maxsize=150)
def _photo(index, number):
    path = ROOT / STAR_KEYS[index] / f'card-{number+1}.png'
    source = pygame.image.load(str(path))
    pose = POSES[index][number]
    if pose.upper() == 'L':
        source = pygame.transform.flip(source, True, False)
    return _turn_right(source) if pose.islower() else source


def sprites(index):
    """自定义照片由 Character 在此之后覆盖，已经按 P1 朝向保存。"""
    faces = []
    for number in range(3):
        try:
            faces.append(_photo(index, number))
        except (OSError, pygame.error):
            faces.append(None)
    substitute = next((pic for pic in faces if pic), None)
    if substitute is None:
        # 资源文件被移动时仍可启动并进入编辑器修复。
        from Functions import ClubMascots
        return ClubMascots.sprites(index)
    return tuple(pic or substitute for pic in faces)


@lru_cache(maxsize=225)
def still(index, number, size):
    if index not in range(len(STAR_KEYS)) or number not in range(3):
        return None
    try:
        source = _photo(index, number)
    except (OSError, pygame.error):
        return None
    target = source.get_rect().fit(pygame.Rect((0, 0), size))
    return pygame.transform.smoothscale(source, target.size)
