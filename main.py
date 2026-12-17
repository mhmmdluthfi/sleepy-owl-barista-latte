#!/usr/bin/env python3
"""Sleepy owl barista pouring a hilariously crooked latte heart.

Pure-stdlib storybook illustration: a tiny rasterizer (supersampled 2x,
then box-downscaled) plus a hand-rolled PNG encoder, so the entry runs
anywhere Python 3 does, with no third-party packages and no assets.
Writes one 1024x1024 PNG to /output/entry.png (./entry.png fallback).
"""

import math
import os
import struct
import zlib

SIZE = 1024          # final image edge, in pixels
SS = 2               # supersampling factor while drawing
W = SIZE * SS        # drawing-canvas edge

# ---------------------------------------------------------------- palette
INK = (74, 44, 32)          # warm dark-brown outline
CREAM = (255, 243, 219)
WALL_TOP = (252, 226, 185)
WALL_BOT = (240, 183, 137)
SKY = (190, 226, 232)
SUN = (255, 205, 92)
HILL = (150, 188, 140)
WOOD_TOP = (196, 138, 90)
WOOD_FRONT = (150, 98, 62)
WOOD_DARK = (124, 78, 48)
OWL = (146, 96, 62)
OWL_DARK = (112, 70, 44)
OWL_LIGHT = (196, 148, 104)
FACE = (255, 238, 205)
APRON = (95, 141, 122)
APRON_DARK = (71, 112, 96)
SCARF = (199, 84, 63)
MUG = (199, 84, 63)
MUG_DARK = (164, 62, 45)
LATTE = (185, 122, 69)
LATTE_DARK = (150, 92, 48)
FOAM = (255, 246, 226)
STEEL = (205, 214, 220)
STEEL_DARK = (150, 163, 173)
MILK = (255, 252, 244)
BLUSH = (244, 164, 150)
AMBER = (240, 166, 60)
TEAL = (63, 116, 110)


class Canvas:
    """A tiny RGB rasterizer: spans, ellipses, polygons, thick strokes."""

    def __init__(self):
        self.buf = bytearray(W * W * 3)

    # -- low level ------------------------------------------------------
    def span(self, y, x0, x1, col):
        if y < 0 or y >= W:
            return
        x0 = max(0, int(x0))
        x1 = min(W - 1, int(x1))
        if x1 < x0:
            return
        i = (y * W + x0) * 3
        self.buf[i:i + (x1 - x0 + 1) * 3] = bytes(col) * (x1 - x0 + 1)

    def blend_span(self, y, x0, x1, col, alpha):
        if y < 0 or y >= W:
            return
        x0 = max(0, int(x0))
        x1 = min(W - 1, int(x1))
        keep = 1.0 - alpha
        for x in range(x0, x1 + 1):
            i = (y * W + x) * 3
            self.buf[i] = int(self.buf[i] * keep + col[0] * alpha)
            self.buf[i + 1] = int(self.buf[i + 1] * keep + col[1] * alpha)
            self.buf[i + 2] = int(self.buf[i + 2] * keep + col[2] * alpha)

    # -- shapes (coordinates are in final-image space) ------------------
    def gradient(self, top, bot):
        for y in range(W):
            t = y / (W - 1)
            col = tuple(int(top[c] + (bot[c] - top[c]) * t) for c in range(3))
            self.span(y, 0, W - 1, col)

    def rect(self, x0, y0, x1, y1, col):
        for y in range(int(y0 * SS), int(y1 * SS) + 1):
            self.span(y, x0 * SS, x1 * SS, col)

    def rrect(self, x0, y0, x1, y1, r, col):
        for yy in range(int(y0 * SS), int(y1 * SS) + 1):
            y = yy / SS
            dy = max(y0 + r - y, y - (y1 - r), 0.0)
            inset = r - math.sqrt(max(r * r - dy * dy, 0.0)) if dy else 0.0
            self.span(yy, (x0 + inset) * SS, (x1 - inset) * SS, col)

    def ellipse(self, cx, cy, rx, ry, col, alpha=1.0):
        for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
            t = (yy / SS - cy) / ry
            if abs(t) > 1.0:
                continue
            half = rx * math.sqrt(1.0 - t * t)
            if alpha >= 1.0:
                self.span(yy, (cx - half) * SS, (cx + half) * SS, col)
            else:
                self.blend_span(yy, (cx - half) * SS, (cx + half) * SS,
                                col, alpha)

    def poly(self, pts, col):
        pts = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in pts]
        for y in range(max(0, int(min(ys))), min(W - 1, int(max(ys))) + 1):
            hits = []
            for i in range(len(pts)):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % len(pts)]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    hits.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            hits.sort()
            for i in range(0, len(hits) - 1, 2):
                self.span(y, hits[i], hits[i + 1], col)

    def dot(self, cx, cy, r, col):
        self.ellipse(cx, cy, r, r, col)

    def stroke(self, pts, r, col):
        """Thick polyline: stamp circles along every segment."""
        for i in range(len(pts) - 1):
            x0, y0 = pts[i]
            x1, y1 = pts[i + 1]
            steps = max(1, int(math.hypot(x1 - x0, y1 - y0) / max(r * 0.4, 1)))
            for s in range(steps + 1):
                t = s / steps
                self.dot(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, col)

    def bezier(self, p0, p1, p2, p3, r, col):
        pts = []
        for i in range(41):
            t = i / 40
            u = 1 - t
            pts.append((
                u**3 * p0[0] + 3 * u * u * t * p1[0]
                + 3 * u * t * t * p2[0] + t**3 * p3[0],
                u**3 * p0[1] + 3 * u * u * t * p1[1]
                + 3 * u * t * t * p2[1] + t**3 * p3[1]))
        self.stroke(pts, r, col)

    def arc(self, cx, cy, rx, ry, a0, a1, r, col):
        pts = []
        for i in range(41):
            a = math.radians(a0 + (a1 - a0) * i / 40)
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.stroke(pts, r, col)


def rot_ellipse_pts(cx, cy, rx, ry, deg, n=48):
    a = math.radians(deg)
    ca, sa = math.cos(a), math.sin(a)
    return [(cx + rx * math.cos(t) * ca - ry * math.sin(t) * sa,
             cy + rx * math.cos(t) * sa + ry * math.sin(t) * ca)
            for t in (2 * math.pi * i / n for i in range(n))]


def scaled(pts, cx, cy, k):
    return [(cx + (x - cx) * k, cy + (y - cy) * k) for x, y in pts]


def outlined_poly(cv, pts, cx, cy, col, grow=1.045):
    cv.poly(scaled(pts, cx, cy, grow), INK)
    cv.poly(pts, col)


def outlined_ellipse(cv, cx, cy, rx, ry, col, edge=5):
    cv.ellipse(cx, cy, rx + edge, ry + edge, INK)
    cv.ellipse(cx, cy, rx, ry, col)


# ------------------------------------------------------------------- scene
def draw_cafe(cv):
    cv.gradient(WALL_TOP, WALL_BOT)
    # faint wall speckles, deterministic
    seed = 7
    for _ in range(90):
        seed = (seed * 1103515245 + 12345) % (2 ** 31)
        x = seed % 1000 + 12
        seed = (seed * 1103515245 + 12345) % (2 ** 31)
        y = seed % 660 + 20
        cv.dot(x, y, 3, (246, 205, 160))

    # arched morning window, upper left
    cv.rrect(58, 52, 332, 372, 120, INK)
    cv.rrect(68, 62, 322, 362, 112, SKY)
    cv.dot(138, 148, 40, SUN)
    cv.dot(138, 148, 52, (255, 226, 150))
    cv.dot(138, 148, 38, SUN)
    for hcx, hcy, hrx, hry, hcol in ((120, 392, 150, 74, HILL),
                                     (300, 402, 140, 84, (126, 172, 122))):
        hill = [(68, 362)]
        for hx in range(68, 323, 8):
            t = (hx - hcx) / hrx
            hy = hcy - hry * math.sqrt(max(1 - t * t, 0.0)) if abs(t) < 1 else 362
            hill.append((hx, min(hy, 362)))
        hill.append((322, 362))
        cv.poly(hill, hcol)
    cv.rect(188, 62, 202, 362, INK)               # mullions
    cv.rect(68, 206, 322, 218, INK)
    cv.rrect(46, 356, 344, 382, 10, WOOD_FRONT)   # sill
    # tiny plant on the sill
    cv.poly([(82, 356), (126, 356), (118, 322), (90, 322)], SCARF)
    for dx, dy in ((-16, -34), (0, -48), (16, -34), (-8, -58), (10, -56)):
        cv.ellipse(104 + dx, 322 + dy, 11, 20, (96, 150, 96))

    # bunting across the top
    cv.bezier((330, 30), (520, 96), (720, 96), (1010, 22), 3, INK)
    flag_cols = [SCARF, AMBER, APRON, TEAL, BLUSH]
    for i in range(9):
        t = 0.06 + i * 0.11
        x = 330 + 680 * t
        y = 30 + 120 * t * (1 - t) * 1.55 - 8 * t
        cv.poly([(x - 24, y), (x + 24, y + 3), (x, y + 52)],
                flag_cols[i % len(flag_cols)])

    # two hanging lamps, upper right
    for cx in (770, 938):
        cv.stroke([(cx, 0), (cx, 96)], 4, INK)
        cv.poly([(cx - 52, 158), (cx + 52, 158), (cx + 24, 96),
                 (cx - 24, 96)], TEAL)
        cv.ellipse(cx, 164, 30, 13, SUN)
        cv.ellipse(cx, 196, 62, 30, (255, 224, 158), alpha=0.35)

    # little shelf with cups, right wall
    cv.rrect(792, 330, 1000, 348, 8, WOOD_FRONT)
    for i, col in enumerate((CREAM, SCARF, APRON)):
        x = 816 + i * 62
        cv.rrect(x, 292, x + 42, 330, 8, col)
        cv.arc(x + 46, 310, 12, 12, -80, 80, 5, col)

    # counter: top surface, then plank front
    cv.poly([(0, 742), (1024, 742), (1024, 806), (0, 806)], WOOD_TOP)
    cv.rect(0, 806, 1024, 1024, WOOD_FRONT)
    cv.rect(0, 736, 1024, 748, WOOD_DARK)
    for x in range(64, 1024, 128):
        cv.rect(x, 820, x + 6, 1024, WOOD_DARK)
    cv.rect(0, 806, 1024, 816, WOOD_DARK)


def draw_owl(cv):
    # soft shadow + little orange feet on the counter
    cv.ellipse(348, 756, 180, 26, (170, 112, 70))
    for fx in (292, 398):
        for toe in (-20, 0, 20):
            cv.ellipse(fx + toe, 750, 15, 10, AMBER)
        cv.ellipse(fx, 742, 26, 13, AMBER)

    # ruffled ear tufts behind the head
    for sign in (-1, 1):
        base = 348 + sign * 118
        tuft = [(base, 300), (base + sign * 66, 196), (base + sign * 30, 268),
                (base + sign * 84, 238), (base + sign * 44, 322),
                (base + sign * 8, 344)]
        outlined_poly(cv, tuft, base + sign * 30, 290, OWL_DARK, 1.06)

    # round body
    outlined_ellipse(cv, 348, 512, 178, 238, OWL, 6)
    # speckled feather scallops on the body sides
    for row in range(4):
        for col_i in range(3):
            for sign in (-1, 1):
                x = 348 + sign * (128 + col_i * 18 - row * 6)
                y = 452 + row * 62
                cv.arc(x, y, 17, 12, 15, 165, 4, OWL_DARK)

    # left wing resting at her side (rotated teardrop)
    wing = rot_ellipse_pts(188, 560, 52, 128, 18)
    outlined_poly(cv, wing, 188, 560, OWL_DARK, 1.05)
    for i in range(3):
        cv.arc(186, 520 + i * 52, 34, 22, 30, 150, 4, OWL)

    # cream face, heart-ish and wide
    cv.ellipse(348, 402, 146, 132, FACE)
    cv.ellipse(278, 356, 78, 72, FACE)
    cv.ellipse(418, 356, 78, 72, FACE)
    # ruffled cheek feathers
    for sign in (-1, 1):
        for i in range(3):
            x = 348 + sign * (138 - i * 8)
            y = 430 + i * 38
            cv.poly([(x, y), (x + sign * 34, y + 16), (x - sign * 4, y + 34)],
                    OWL_LIGHT)
    # messy forehead tuft: three crooked spikes
    for dx, lean, h in ((-42, -26, 62), (0, 8, 78), (44, 34, 56)):
        cv.poly([(348 + dx - 20, 292), (348 + dx + lean, 292 - h),
                 (348 + dx + 22, 292)], OWL_DARK)

    # blush cheeks
    cv.ellipse(246, 462, 34, 20, BLUSH, alpha=0.75)
    cv.ellipse(452, 462, 34, 20, BLUSH, alpha=0.75)

    # eyes: big amber, pupils glancing down-right at the crooked heart
    for ex in (288, 408):
        outlined_ellipse(cv, ex, 398, 44, 48, AMBER, 5)
        cv.dot(ex + 17, 418, 19, INK)
        cv.dot(ex + 24, 410, 6, CREAM)
    # left eyelid: half-shut, drooping low with lashes
    lid = [(240, 398), (246, 352), (288, 338), (330, 352), (336, 398),
           (316, 424), (288, 430), (260, 424)]
    cv.poly(lid, OWL_LIGHT)
    cv.bezier((244, 404), (276, 434), (304, 434), (334, 402), 5, INK)
    for lx, ly, dx in ((262, 424, -8), (288, 431, 0), (314, 424, 8)):
        cv.stroke([(lx, ly), (lx + dx, ly + 16)], 5, INK)
    # right eyelid: barely open, a sleepy slit of amber
    lid2 = [(362, 392), (368, 350), (408, 338), (448, 352), (454, 392),
            (434, 396), (408, 398), (382, 396)]
    cv.poly(lid2, OWL_LIGHT)
    cv.bezier((366, 392), (396, 404), (422, 404), (450, 390), 5, INK)
    for lx, ly, dx in ((386, 398, -7), (430, 396, 7)):
        cv.stroke([(lx, ly), (lx + dx, ly + 14)], 5, INK)
    # droopy brows
    cv.bezier((246, 330), (280, 314), (312, 316), (334, 332), 6, OWL_DARK)
    cv.bezier((364, 332), (392, 316), (424, 316), (450, 330), 6, OWL_DARK)

    # small beak, slightly open in concentration
    beak = [(324, 452), (372, 452), (348, 486)]
    outlined_poly(cv, beak, 348, 462, AMBER, 1.10)
    cv.stroke([(330, 458), (366, 458)], 4, INK)

    # neckerchief knot above the apron
    cv.poly([(306, 512), (390, 512), (348, 566)], SCARF)
    cv.dot(348, 518, 15, MUG_DARK)

    # cafe apron: bib, straps, pocket, waist bow
    apron = [(272, 548), (424, 548), (448, 742), (248, 742)]
    outlined_poly(cv, apron, 348, 645, APRON, 1.03)
    cv.stroke([(288, 552), (302, 514)], 11, APRON_DARK)   # straps
    cv.stroke([(408, 552), (394, 514)], 11, APRON_DARK)
    cv.dot(292, 566, 8, CREAM)                            # buttons
    cv.dot(404, 566, 8, CREAM)
    cv.rrect(306, 648, 390, 716, 12, APRON_DARK)          # pocket
    cv.rrect(316, 658, 380, 706, 9, APRON)
    cv.stroke([(316, 668), (380, 668)], 4, CREAM)         # pocket stitch
    # a spoon peeking from the pocket
    cv.stroke([(366, 660), (388, 612)], 7, STEEL_DARK)
    cv.ellipse(392, 604, 13, 18, STEEL)
    # waist ties + bow at her left side
    cv.rect(252, 612, 444, 632, APRON_DARK)
    cv.poly([(252, 622), (206, 596), (210, 648)], SCARF)
    cv.poly([(252, 622), (214, 660), (246, 668)], SCARF)
    cv.dot(252, 624, 11, MUG_DARK)
    # chest feather zigzag above the bib
    pts = [(292 + i * 16, 532 if i % 2 else 518) for i in range(8)]
    cv.stroke(pts, 5, OWL_LIGHT)


def draw_pitcher_and_pour(cv):
    # right wing reaching out to hold the pitcher
    wing = rot_ellipse_pts(512, 512, 104, 44, -32)
    outlined_poly(cv, wing, 512, 512, OWL_DARK, 1.05)
    for i in range(3):
        cv.arc(486 + i * 30, 540 - i * 18, 30, 16, 200, 330, 4, OWL)

    # tilted steel milk pitcher above the mug
    body = [(512, 392), (612, 356), (648, 452), (596, 540), (516, 522),
            (492, 448)]
    outlined_poly(cv, body, 570, 448, STEEL, 1.035)
    cv.poly([(512, 392), (612, 356), (626, 398), (528, 436)], STEEL_DARK)
    cv.ellipse(562, 378, 56, 20, MILK)                    # milk surface
    spout = [(606, 362), (668, 392), (624, 424), (600, 398)]
    outlined_poly(cv, spout, 630, 392, STEEL, 1.06)
    cv.arc(500, 452, 42, 58, 90, 280, 13, STEEL_DARK)     # handle
    cv.arc(500, 452, 42, 58, 90, 280, 6, STEEL)
    cv.bezier((536, 452), (560, 486), (566, 506), (562, 528), 7, CREAM)
    # wing-tip feathers gripping the handle
    for i in range(3):
        cv.ellipse(478 + i * 14, 420 + i * 26, 20, 13, OWL)

    # the pour: a wobbly ribbon of steamed milk into the mug
    stream = [(648, 398), (668, 404), (664, 500), (656, 596), (640, 600),
              (644, 496), (640, 420)]
    cv.poly(stream, MILK)
    cv.stroke([(652, 410), (650, 500), (648, 590)], 5, (238, 230, 214))
    for dx, dy, r in ((-16, 470, 7), (18, 528, 6), (-12, 566, 5)):
        cv.dot(652 + dx, dy, r, MILK)                     # stray droplets


def crooked_heart_pts(cx, cy, scale):
    """A heart gone hilariously wrong, but still unmistakably a heart.

    The left lobe is much bigger than the right, the centre notch is
    deepened so both lobes read clearly, the whole heart tilts, and
    the bottom point leans off to one side like it is dripping away.
    """
    pts = []
    tilt = math.radians(-11)
    for i in range(120):
        t = 2 * math.pi * i / 120
        x = 16 * math.sin(t) ** 3
        y = (13 * math.cos(t) - 5 * math.cos(2 * t)
             - 2 * math.cos(3 * t) - math.cos(4 * t))
        x /= 17.0
        y = -y / 17.0
        # deepen the notch between the lobes so the heart reads at once
        if y < -0.15 and abs(x) < 0.30:
            y += 0.16 * (1.0 - abs(x) / 0.30)
        # the comedy: a grand left lobe, a much smaller right lobe
        x = x * 1.30 if x < 0 else x * 0.72
        # the bottom point slumps sideways, away from the big lobe
        if y > 0.15:
            x += 0.30 * (y - 0.15)
        y = y + 0.10 * x            # shear, so it leans drunkenly
        rx = x * math.cos(tilt) - y * math.sin(tilt)
        ry = x * math.sin(tilt) + y * math.cos(tilt)
        pts.append((cx + rx * scale, cy + ry * scale * 0.58))  # latte plane
    return pts


def draw_mug(cv):
    # saucer + shadow on the counter front
    cv.ellipse(708, 946, 268, 40, (170, 112, 70))
    outlined_ellipse(cv, 708, 928, 252, 42, CREAM, 5)
    cv.ellipse(708, 924, 196, 30, (238, 220, 192))

    # handle behind the body, right side
    cv.arc(902, 758, 74, 104, -78, 78, 34, INK)
    cv.arc(902, 758, 74, 104, -78, 78, 22, MUG)

    # big ceramic mug body
    body = [(502, 612), (914, 612), (892, 856), (846, 912), (570, 912),
            (524, 856)]
    outlined_poly(cv, body, 708, 762, MUG, 1.022)
    cv.poly([(502, 700), (914, 700), (906, 756), (510, 756)], CREAM)
    cv.poly([(502, 612), (914, 612), (910, 652), (506, 652)], MUG_DARK)
    # little painted dots on the cream band
    for i in range(7):
        cv.dot(566 + i * 48, 728, 9, SCARF if i % 2 else APRON)
    cv.bezier((552, 690), (540, 770), (546, 832), (570, 874), 7,
              (216, 112, 90))                            # glaze highlight

    # latte surface
    outlined_ellipse(cv, 708, 612, 206, 64, LATTE, 6)
    cv.ellipse(708, 612, 186, 54, LATTE_DARK)
    cv.ellipse(708, 612, 172, 48, LATTE)

    # THE crooked heart: cream, huge, two clear lobes, point slumped right
    heart = crooked_heart_pts(702, 610, 106)
    cv.poly(scaled(heart, 702, 610, 1.06), LATTE_DARK)
    cv.poly(heart, FOAM)
    # a failed extra blob where the small lobe gave up, plus a drip
    # escaping from the leaning bottom point, over the mug's rim
    cv.ellipse(802, 590, 24, 12, FOAM)
    cv.ellipse(834, 608, 12, 7, FOAM)
    cv.bezier((746, 662), (756, 674), (760, 682), (758, 692), 5, FOAM)
    cv.dot(758, 696, 6, FOAM)
    # foam sparkles celebrating the masterpiece
    for sx, sy, r in ((548, 578, 13), (846, 640, 11), (700, 566, 9)):
        cv.poly([(sx, sy - r), (sx + r * 0.32, sy - r * 0.32),
                 (sx + r, sy), (sx + r * 0.32, sy + r * 0.32),
                 (sx, sy + r), (sx - r * 0.32, sy + r * 0.32),
                 (sx - r, sy), (sx - r * 0.32, sy - r * 0.32)], FOAM)

    # steam curls drifting up either side of the pour
    for sx, flip in ((548, 1), (862, -1), (772, 1)):
        cv.bezier((sx, 556), (sx + 34 * flip, 508), (sx - 30 * flip, 470),
                  (sx + 12 * flip, 416), 11, (255, 250, 238))
        cv.bezier((sx, 556), (sx + 34 * flip, 508), (sx - 30 * flip, 470),
                  (sx + 12 * flip, 416), 5, (244, 226, 204))


def draw_extras(cv):
    # sleepy z's floating up from her head, drawn as strokes
    for x, y, s, col in ((150, 238, 20, TEAL), (104, 176, 28, TEAL),
                         (52, 100, 38, TEAL)):
        cv.stroke([(x, y), (x + s, y), (x, y + s), (x + s, y + s)], 7, col)
    # scattered coffee beans on the counter
    for bx, by, deg in ((120, 776, 24), (168, 790, -18), (452, 784, 40)):
        bean = rot_ellipse_pts(bx, by, 17, 12, deg)
        cv.poly(bean, (110, 66, 40))
        a = math.radians(deg)
        cv.stroke([(bx - 12 * math.cos(a), by - 12 * math.sin(a)),
                   (bx + 12 * math.cos(a), by + 12 * math.sin(a))],
                  3, (70, 40, 24))
    # a croissant on a plate, far left of the counter
    cv.ellipse(104, 716, 84, 20, CREAM)
    cv.ellipse(104, 712, 66, 15, (238, 220, 192))
    for dx, r in ((-40, 20), (-14, 27), (14, 27), (40, 20)):
        cv.ellipse(104 + dx, 694 - abs(dx) // 6, r, r - 6, (214, 150, 84))
    for dx in (-26, 0, 26):
        cv.arc(104 + dx, 690, 16, 12, 200, 340, 4, (176, 112, 56))


# -------------------------------------------------------------------- output
def downscale(buf):
    """Box-downscale the supersampled canvas to SIZE x SIZE RGB rows."""
    rows = []
    stride = W * 3
    for y in range(SIZE):
        a = (2 * y) * stride
        b = a + stride
        row = bytearray(SIZE * 3)
        for x in range(SIZE):
            i = x * 6
            j = x * 3
            row[j] = (buf[a + i] + buf[a + i + 3]
                      + buf[b + i] + buf[b + i + 3]) >> 2
            row[j + 1] = (buf[a + i + 1] + buf[a + i + 4]
                          + buf[b + i + 1] + buf[b + i + 4]) >> 2
            row[j + 2] = (buf[a + i + 2] + buf[a + i + 5]
                          + buf[b + i + 2] + buf[b + i + 5]) >> 2
        rows.append(bytes(row))
    return rows


def png_bytes(rows):
    raw = b"".join(b"\x00" + row for row in rows)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def main():
    cv = Canvas()
    draw_cafe(cv)
    draw_owl(cv)
    draw_mug(cv)
    draw_pitcher_and_pour(cv)   # pour lands on top of the latte surface
    draw_extras(cv)
    data = png_bytes(downscale(cv.buf))
    try:
        os.makedirs("/output", exist_ok=True)
        with open("/output/entry.png", "wb") as fh:
            fh.write(data)
    except OSError:
        with open("entry.png", "wb") as fh:
            fh.write(data)


if __name__ == "__main__":
    main()
