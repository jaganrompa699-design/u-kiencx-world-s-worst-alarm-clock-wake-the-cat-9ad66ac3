#!/usr/bin/env python3
"""World's Worst Alarm Clock: Wake the Cat.

Draws one caption-free 1024x1024 cartoon with a small standard-library
raster canvas (ellipses, polygons, capsules, arcs, gradients) rendered at
2x and downsampled for anti-aliasing, then encodes it as PNG with zlib.
No text anywhere in the picture, no clock, no randomness, no network, no
files read: every run writes byte-identical output.

The gag: a frantic red twin-bell alarm clock has tried everything --
megaphone, cymbals, a spilled bucket, a broken drum -- and is sweating,
shouting and rattling itself apart, while the huge orange cat it must wake
sleeps blissfully on in earmuffs, hugging a fish, blowing sleep bubbles.

Run it outside the grader with:
    mkdir -p out && MAKEFUN_OUTPUT_DIR=out python3 -P -s main.py
"""

import math
import os
import struct
import sys
import zlib

W = H = 1024
SS = 2                      # supersample factor
SW, SH = W * SS, H * SS
BYTE_CAP = 1_048_576

# palette
INK = (43, 32, 54)
WALL_TOP = (38, 42, 92)
WALL_BOT = (74, 62, 128)
FLOOR = (96, 64, 78)
FLOOR_LINE = (78, 50, 64)
RUG = (46, 128, 138)
RUG_RING = (240, 196, 110)
CREAM = (255, 244, 214)
PILLOW = (255, 250, 238)
BLANKET = (64, 150, 160)
BLANKET_D = (46, 116, 128)
WOOD = (122, 78, 58)
WOOD_D = (94, 58, 42)
CAT = (244, 145, 52)
CAT_D = (214, 104, 30)
CAT_L = (255, 205, 140)
PINK = (248, 150, 160)
RED = (216, 54, 62)
RED_D = (172, 36, 48)
GOLD = (246, 190, 72)
GOLD_D = (214, 150, 40)
TEAL = (52, 168, 178)
WHITE = (255, 255, 255)
SKY = (24, 28, 70)
MOON = (250, 230, 160)
GREY = (168, 172, 190)
WATER = (110, 190, 235)

canvas = [bytearray(SW * 3) for _ in range(SH)]


def _blend(x, y, color, alpha):
    if 0 <= x < SW and 0 <= y < SH:
        row = canvas[y]
        i = x * 3
        if alpha >= 255:
            row[i], row[i + 1], row[i + 2] = color
        elif alpha > 0:
            a = alpha / 255.0
            row[i] = int(row[i] * (1 - a) + color[0] * a)
            row[i + 1] = int(row[i + 1] * (1 - a) + color[1] * a)
            row[i + 2] = int(row[i + 2] * (1 - a) + color[2] * a)


def _span(y, x0, x1, color, alpha=255):
    if y < 0 or y >= SH:
        return
    x0 = max(0, x0)
    x1 = min(SW - 1, x1)
    if x1 < x0:
        return
    row = canvas[y]
    if alpha >= 255:
        row[x0 * 3:(x1 + 1) * 3] = bytes(color) * (x1 - x0 + 1)
    else:
        for x in range(x0, x1 + 1):
            _blend(x, y, color, alpha)


def rect(x, y, w, h, color, alpha=255):
    for yy in range(int(y * SS), int((y + h) * SS)):
        _span(yy, int(x * SS), int((x + w) * SS) - 1, color, alpha)


def vgradient(x, y, w, h, top, bot):
    for yy in range(int(y * SS), int((y + h) * SS)):
        t = (yy / SS - y) / h
        c = tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3))
        _span(yy, int(x * SS), int((x + w) * SS) - 1, c)


def ellipse(cx, cy, rx, ry, color, alpha=255, rot=0.0):
    cos_r, sin_r = math.cos(rot), math.sin(rot)
    ext = math.hypot(rx, ry) + 2
    y0, y1 = int((cy - ext) * SS), int((cy + ext) * SS)
    x0, x1 = int((cx - ext) * SS), int((cx + ext) * SS)
    for yy in range(max(0, y0), min(SH, y1 + 1)):
        py = yy / SS - cy
        # solve the rotated-ellipse quadratic for this scanline
        # (u,v) = rotate(px,py); (u/rx)^2 + (v/ry)^2 = 1
        a = (cos_r / rx) ** 2 + (sin_r / ry) ** 2
        b = 2 * py * (cos_r * sin_r / rx ** 2 - sin_r * cos_r / ry ** 2)
        c = (py * sin_r / rx) ** 2 + (py * cos_r / ry) ** 2 - 1
        disc = b * b - 4 * a * c
        if disc < 0:
            continue
        sq = math.sqrt(disc)
        lo = cx + (-b - sq) / (2 * a)
        hi = cx + (-b + sq) / (2 * a)
        _span(yy, max(x0, int(lo * SS)), min(x1, int(hi * SS)), color, alpha)


def circle(cx, cy, r, color, alpha=255):
    ellipse(cx, cy, r, r, color, alpha)


def ring(cx, cy, r, width, color, alpha=255, a0=0.0, a1=2 * math.pi):
    ext = r + width
    for yy in range(int((cy - ext) * SS), int((cy + ext) * SS) + 1):
        py = yy / SS - cy
        for xx in range(int((cx - ext) * SS), int((cx + ext) * SS) + 1):
            px = xx / SS - cx
            d = math.hypot(px, py)
            if abs(d - r) <= width / 2:
                ang = math.atan2(py, px)
                if a0 <= ang <= a1 or a0 <= ang + 2 * math.pi <= a1:
                    _blend(xx, yy, color, alpha)


def polygon(points, color, alpha=255):
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    for yy in range(max(0, int(min(ys))), min(SH, int(max(ys)) + 1)):
        nodes = []
        n = len(pts)
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            if (y1 <= yy < y2) or (y2 <= yy < y1):
                nodes.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            _span(yy, int(nodes[i]), int(nodes[i + 1]), color, alpha)


def capsule(x1, y1, x2, y2, width, color, alpha=255):
    ext = width / 2 + 2
    lo_x, hi_x = min(x1, x2) - ext, max(x1, x2) + ext
    lo_y, hi_y = min(y1, y2) - ext, max(y1, y2) + ext
    dx, dy = x2 - x1, y2 - y1
    length2 = dx * dx + dy * dy or 1.0
    for yy in range(int(lo_y * SS), int(hi_y * SS) + 1):
        py = yy / SS
        for xx in range(int(lo_x * SS), int(hi_x * SS) + 1):
            px = xx / SS
            t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / length2))
            if math.hypot(px - (x1 + t * dx), py - (y1 + t * dy)) <= width / 2:
                _blend(xx, yy, color, alpha)


def polyline(points, width, color, alpha=255):
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        capsule(x1, y1, x2, y2, width, color, alpha)


def rounded_rect(x, y, w, h, r, color, alpha=255):
    rect(x + r, y, w - 2 * r, h, color, alpha)
    rect(x, y + r, w, h - 2 * r, color, alpha)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)):
        circle(cx, cy, r, color, alpha)


def soft_shadow(cx, cy, rx, ry, alpha=110):
    for i in range(6, 0, -1):
        ellipse(cx, cy, rx * i / 6, ry * i / 6, (20, 14, 34),
                alpha=int(alpha * (7 - i) / 6))


def star(cx, cy, r, color):
    pts = []
    for i in range(8):
        ang = i * math.pi / 4
        rad = r if i % 2 == 0 else r * 0.38
        pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
    polygon(pts, color)


def drop(cx, cy, r, color, alpha=255):
    circle(cx, cy + r * 0.4, r, color, alpha)
    polygon([(cx - r * 0.85, cy + r * 0.55), (cx + r * 0.85, cy + r * 0.55),
             (cx, cy - r * 1.7)], color, alpha)


# ---------------------------------------------------------------- scene ---

def draw_room():
    vgradient(0, 0, W, 800, WALL_TOP, WALL_BOT)
    rect(0, 800, W, H - 800, FLOOR)
    for i in range(6):
        rect(0, 800 + i * 38, W, 4, FLOOR_LINE)
    for x in (140, 420, 700, 940):
        rect(x, 800, 4, H - 800, FLOOR_LINE)
    # rug
    ellipse(560, 905, 470, 92, RUG)
    ellipse(560, 905, 436, 80, RUG_RING)
    ellipse(560, 905, 424, 74, RUG)
    ellipse(560, 905, 330, 54, (56, 142, 150))
    # window with moon and stars (top centre-left, behind the clock's bells)
    rounded_rect(330, 56, 250, 300, 18, WOOD_D)
    rounded_rect(346, 72, 218, 268, 12, SKY)
    for sx, sy, sr in ((390, 120, 9), (520, 105, 7), (470, 180, 6),
                       (380, 250, 6), (535, 285, 8), (430, 305, 5)):
        star(sx, sy, sr, (255, 240, 190))
    circle(492, 150, 40, MOON)
    circle(472, 138, 36, SKY)          # crescent bite
    rect(448, 72, 10, 268, WOOD_D)
    rect(346, 200, 218, 10, WOOD_D)
    # curtains
    polygon([(330, 56), (382, 56), (368, 300), (330, 356)], (150, 52, 84))
    polygon([(580, 56), (528, 56), (542, 300), (580, 356)], (150, 52, 84))
    # crooked picture, shaken askew (no text, just a fish portrait)
    cx, cy, ang = 820, 170, 0.16
    def rot(px, py):
        return (cx + px * math.cos(ang) - py * math.sin(ang),
                cy + px * math.sin(ang) + py * math.cos(ang))
    polygon([rot(-95, -70), rot(95, -70), rot(95, 70), rot(-95, 70)], GOLD_D)
    polygon([rot(-80, -55), rot(80, -55), rot(80, 55), rot(-80, 55)], (170, 216, 228))
    fx, fy = rot(-8, 0)
    ellipse(fx, fy, 46, 24, (240, 120, 80), rot=ang)
    polygon([rot(34, 0), rot(66, -24), rot(66, 24)], (240, 120, 80))
    ex, ey = rot(-30, -6)
    circle(ex, ey, 5, INK)


def draw_bed():
    soft_shadow(720, 852, 300, 26, alpha=55)
    # headboard + frame
    rounded_rect(408, 470, 66, 330, 22, WOOD)
    rounded_rect(408, 470, 66, 60, 22, WOOD_D)
    rounded_rect(408, 712, 580, 96, 20, WOOD)
    rect(428, 800, 26, 62, WOOD_D)
    rect(936, 800, 26, 62, WOOD_D)
    # mattress + blanket
    rounded_rect(420, 648, 568, 92, 30, CREAM)
    polygon([(560, 660), (988, 660), (988, 800), (600, 800), (548, 726)],
            BLANKET)
    polygon([(560, 660), (988, 660), (988, 692), (572, 692), (556, 676)],
            BLANKET_D)
    for bx, by in ((680, 730), (800, 756), (905, 722), (745, 700)):
        star(bx, by, 13, (255, 226, 150))
    # pillow
    ellipse(545, 648, 118, 52, PILLOW, rot=-0.08)
    ellipse(545, 640, 104, 42, WHITE, rot=-0.08)


def draw_cat():
    # tail curled around the blanket edge, striped
    polyline([(918, 676), (968, 700), (976, 756), (938, 792)], 42, CAT)
    circle(938, 792, 21, CAT_L)
    for tx, ty in ((962, 724), (962, 762)):
        capsule(tx - 16, ty - 8, tx + 14, ty + 12, 14, CAT_D)
    # body sprawled on its side, huge and unbothered
    ellipse(745, 612, 238, 128, INK, rot=-0.06)          # outline
    ellipse(745, 606, 230, 121, CAT, rot=-0.06)
    ellipse(770, 648, 168, 82, CAT_L, rot=-0.06)        # belly
    # back stripes
    for sx, sy, a in ((640, 512, 0.5), (720, 496, 0.25), (805, 500, -0.05),
                      (880, 528, -0.35)):
        capsule(sx, sy, sx + 26 * math.sin(a), sy + 52, 17, CAT_D)
    # hind paw kicked out over the blanket, toe beans up
    ellipse(888, 668, 66, 40, INK, rot=0.5)
    ellipse(888, 664, 59, 34, CAT, rot=0.5)
    ellipse(906, 652, 22, 15, PINK, rot=0.5)
    for tx, ty in ((878, 630), (900, 622), (922, 632)):
        circle(tx, ty, 8, PINK)
    # head on the pillow
    hx, hy = 545, 566
    polygon([(hx - 88, hy - 52), (hx - 104, hy - 142), (hx - 28, hy - 92)], INK)
    polygon([(hx + 88, hy - 52), (hx + 104, hy - 142), (hx + 28, hy - 92)], INK)
    polygon([(hx - 80, hy - 60), (hx - 94, hy - 128), (hx - 36, hy - 86)], CAT)
    polygon([(hx + 80, hy - 60), (hx + 94, hy - 128), (hx + 36, hy - 86)], CAT)
    polygon([(hx - 72, hy - 68), (hx - 76, hy - 100), (hx - 46, hy - 82)], PINK)
    polygon([(hx + 72, hy - 68), (hx + 76, hy - 100), (hx + 46, hy - 82)], PINK)
    circle(hx, hy, 104, INK)
    circle(hx, hy - 6, 97, CAT)
    ellipse(hx, hy + 44, 62, 44, CAT_L)                  # muzzle
    for sx in (-34, 0, 34):                              # forehead stripes
        capsule(hx + sx, hy - 96, hx + sx, hy - 66, 13, CAT_D)
    # earmuffs: the refusal, worn proudly
    ring(hx, hy - 6, 108, 17, TEAL, a0=math.pi * 1.08, a1=math.pi * 1.92)
    ellipse(hx - 102, hy - 2, 30, 42, INK)
    ellipse(hx - 102, hy - 6, 24, 36, TEAL)
    ellipse(hx + 102, hy - 2, 30, 42, INK)
    ellipse(hx + 102, hy - 6, 24, 36, TEAL)
    circle(hx - 102, hy - 6, 11, (140, 220, 228))
    circle(hx + 102, hy - 6, 11, (140, 220, 228))
    # blissful closed eyes, nose, tiny open mouth, drool
    ring(hx - 42, hy + 2, 19, 8, INK, a0=0.15 * math.pi, a1=0.85 * math.pi)
    ring(hx + 42, hy + 2, 19, 8, INK, a0=0.15 * math.pi, a1=0.85 * math.pi)
    polygon([(hx - 13, hy + 30), (hx + 13, hy + 30), (hx, hy + 46)], (232, 96, 116))
    ellipse(hx, hy + 66, 15, 11, (150, 60, 70))
    ellipse(hx, hy + 70, 9, 6, PINK)
    drop(hx + 30, hy + 92, 8, WATER, alpha=220)
    circle(hx - 66, hy + 42, 15, PINK, alpha=130)        # blush
    circle(hx + 66, hy + 42, 15, PINK, alpha=130)
    for sgn in (-1, 1):                                  # whiskers
        for dy, tilt in ((-6, -14), (8, 2), (22, 16)):
            capsule(hx + sgn * 58, hy + 34 + dy,
                    hx + sgn * 128, hy + 34 + dy + tilt, 5, (255, 240, 220))
    # front paw draped over a plush fish it is hugging
    ellipse(596, 742, 68, 35, INK, rot=0.3)
    ellipse(596, 738, 62, 30, (92, 168, 220), rot=0.3)
    polygon([(648, 716), (698, 688), (690, 756)], (92, 168, 220))
    polygon([(586, 712), (614, 688), (626, 718)], (64, 132, 190))
    circle(560, 728, 7, INK)
    ring(580, 736, 16, 5, (64, 132, 190), a0=-1.1, a1=1.1)
    capsule(560, 668, 622, 706, 46, CAT)
    capsule(560, 668, 622, 706, 46, CAT)
    ellipse(630, 712, 30, 24, CAT_L, rot=0.5)
    for tx in (-12, 2, 16):
        capsule(630 + tx, 694, 630 + tx + 4, 712, 5, CAT_D)
    # sleep bubbles rising
    for bx, by, br in ((486, 428, 14), (448, 382, 20), (404, 326, 27)):
        circle(bx, by, br, (190, 225, 250), alpha=90)
        ring(bx, by, br - 2, 4, (220, 242, 255), alpha=200)
        circle(bx - br * 0.35, by - br * 0.35, br * 0.22, WHITE, alpha=220)


def draw_clock():
    cx, cy, r = 238, 588, 148
    soft_shadow(cx, 856, 160, 24, alpha=60)
    # motion arcs: it is rattling itself apart
    for rr in (182, 212):
        ring(cx, cy, rr, 10, (255, 214, 120), alpha=200,
             a0=math.pi * 0.78, a1=math.pi * 1.22)
    # legs and shoes, braced and leaning toward the cat
    capsule(cx - 62, cy + 128, cx - 88, 812, 30, RED_D)
    capsule(cx + 66, cy + 128, cx + 96, 812, 30, RED_D)
    ellipse(cx - 98, 826, 52, 22, INK)
    ellipse(cx - 98, 820, 46, 18, (70, 52, 96))
    ellipse(cx + 106, 826, 52, 22, INK)
    ellipse(cx + 106, 820, 46, 18, (70, 52, 96))
    # bells: left one ringing, right one cracked and drooping
    capsule(cx - 78, cy - 118, cx - 118, cy - 168, 20, GOLD_D)
    ellipse(cx - 128, cy - 186, 62, 46, INK, rot=-0.6)
    ellipse(cx - 128, cy - 190, 55, 40, GOLD, rot=-0.6)
    ellipse(cx - 142, cy - 204, 26, 14, (255, 232, 160), rot=-0.6)
    capsule(cx + 78, cy - 118, cx + 112, cy - 150, 20, GOLD_D)
    ellipse(cx + 128, cy - 158, 58, 42, INK, rot=0.95)
    ellipse(cx + 128, cy - 162, 51, 36, GOLD, rot=0.95)
    polyline([(cx + 104, cy - 186), (cx + 126, cy - 164), (cx + 112, cy - 142),
              (cx + 134, cy - 124)], 6, INK)             # the crack
    # hammer mid-swing
    capsule(cx, cy - 140, cx - 34, cy - 196, 14, GREY)
    circle(cx - 38, cy - 202, 17, INK)
    circle(cx - 38, cy - 202, 13, RED)
    # body and face
    circle(cx, cy, r + 7, INK)
    circle(cx, cy, r, RED)
    circle(cx, cy, r - 26, CREAM)
    ring(cx, cy, r - 26, 6, RED_D)
    for i in range(12):                                  # ticks, no numerals
        ang = i * math.pi / 6
        big = i % 3 == 0
        capsule(cx + (r - 52) * math.cos(ang), cy + (r - 52) * math.sin(ang),
                cx + (r - 36) * math.cos(ang), cy + (r - 36) * math.sin(ang),
                11 if big else 6, INK)
    # hands at seven, trembling (ghost copies)
    for dx, alpha in ((-7, 90), (7, 90), (0, 255)):
        capsule(cx + dx, cy, cx + dx, cy - 78, 13, INK, alpha=alpha)
        capsule(cx + dx, cy, cx + dx - 52, cy + 62, 13, INK, alpha=alpha)
    circle(cx, cy, 13, RED_D)
    # desperate face over the dial: bulging eyes on the cat, shouting mouth
    for ex in (cx - 52, cx + 52):
        circle(ex, cy - 34, 30, INK)
        circle(ex, cy - 34, 25, WHITE)
        circle(ex + 11, cy - 30, 11, INK)                # pupils locked right
        circle(ex + 15, cy - 34, 4, WHITE)
    capsule(cx - 84, cy - 68, cx - 32, cy - 92, 13, INK)  # brows, pleading
    capsule(cx + 84, cy - 68, cx + 32, cy - 92, 13, INK)
    ellipse(cx + 6, cy + 74, 34, 42, INK)                 # open shout
    ellipse(cx + 6, cy + 74, 27, 35, (120, 34, 52))
    ellipse(cx + 6, cy + 94, 18, 13, PINK)                # tongue
    rect(cx - 14, cy + 40, 40, 13, WHITE)                 # top teeth
    # sweat flying off
    for sx, sy, sr in ((cx - 168, cy - 96, 13), (cx - 190, cy - 20, 10),
                       (cx + 176, cy - 120, 11), (cx - 150, cy + 60, 9)):
        drop(sx, sy, sr, WATER)
    # left arm: cymbal, already dented
    capsule(cx - 128, cy + 40, cx - 178, cy - 24, 28, RED)
    circle(cx - 182, cy - 30, 17, CAT_L)
    ellipse(cx - 186, cy - 72, 52, 19, INK, rot=-0.5)
    ellipse(cx - 186, cy - 76, 46, 15, GOLD, rot=-0.5)
    circle(cx - 186, cy - 80, 12, GOLD_D)
    # right arm: megaphone aimed at the cat, sound waves bouncing off
    capsule(cx + 126, cy + 44, cx + 182, cy + 32, 28, RED)
    circle(cx + 186, cy + 28, 17, CAT_L)
    polygon([(cx + 182, cy + 6), (cx + 272, cy - 40), (cx + 272, cy + 78),
             (cx + 182, cy + 50)], INK)
    polygon([(cx + 188, cy + 12), (cx + 264, cy - 30), (cx + 264, cy + 68),
             (cx + 188, cy + 44)], (250, 170, 60))
    ellipse(cx + 264, cy + 19, 16, 52, INK)
    ellipse(cx + 264, cy + 19, 11, 44, (255, 214, 120))
    for rr in (40, 72, 104):
        ring(cx + 272, cy + 19, rr, 11, (255, 214, 120), alpha=235,
             a0=-0.62, a1=0.62)


def draw_failed_tools():
    # spilled bucket and puddle
    ellipse(392, 884, 96, 20, WATER, alpha=170)
    polygon([(330, 842), (404, 842), (392, 900), (342, 900)], GREY)
    polygon([(330, 842), (404, 842), (400, 862), (334, 862)], (130, 136, 156))
    ellipse(367, 844, 36, 8, WATER)
    ring(367, 850, 40, 6, (110, 116, 136), a0=math.pi * 1.05, a1=math.pi * 1.95)
    drop(420, 856, 9, WATER)
    drop(306, 866, 7, WATER)
    # broken drum with a snapped stick
    ellipse(138, 892, 74, 26, INK)
    polygon([(64, 892), (212, 892), (212, 940), (64, 940)], (84, 120, 190))
    ellipse(138, 892, 68, 21, CREAM)
    polyline([(96, 884), (130, 894), (122, 906), (158, 900)], 5, INK)
    capsule(196, 916, 258, 884, 10, WOOD)
    capsule(272, 876, 318, 896, 10, WOOD)
    circle(322, 898, 11, WOOD_D)
    # tipped coffee mug, last resort already drunk
    polygon([(688, 892), (748, 892), (740, 934), (696, 934)], (150, 52, 84))
    ring(752, 912, 17, 8, (150, 52, 84), a0=-1.2, a1=1.2)
    ellipse(718, 892, 30, 8, (92, 52, 36))
    # feathers from a pillow fight that also failed
    for fx, fy, rot in ((470, 830, 0.6), (520, 872, -0.4), (442, 896, 1.1)):
        ellipse(fx, fy, 24, 9, WHITE, alpha=215, rot=rot)
        capsule(fx - 26 * math.cos(rot), fy - 26 * math.sin(rot),
                fx + 26 * math.cos(rot), fy + 26 * math.sin(rot), 4, GREY)


def render():
    draw_room()
    draw_bed()
    draw_cat()
    draw_clock()
    draw_failed_tools()


def encode_png():
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        top, bot = canvas[2 * y], canvas[2 * y + 1]
        for x in range(W):
            i = 6 * x
            for ch in range(3):
                raw.append((top[i + ch] + top[i + 3 + ch] +
                            bot[i + ch] + bot[i + 3 + ch] + 2) // 4)

    def chunk(tag, data):
        body = tag + data
        return (struct.pack(">I", len(data)) + body +
                struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
            chunk(b"IEND", b""))


def main() -> int:
    render()
    png = encode_png()
    if len(png) > BYTE_CAP:
        raise SystemExit(f"entry.png is {len(png)} bytes, cap is {BYTE_CAP}")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    target = os.path.join(out_dir, "entry.png")
    with open(target, "wb") as fh:
        fh.write(png)
    print(f"main.py: wrote {len(png)} byte entry.png ({W}x{H})", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
