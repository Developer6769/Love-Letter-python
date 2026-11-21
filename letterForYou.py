#!/usr/bin/env python3
"""
letterForYou.py
An ASCII love letter. Click the heart: the letter burns away, sparks burst out
and a rose grows from the fire.

    pip install pygame
    python letterForYou.py

Controls:  click the heart (or SPACE/ENTER)  ->  start the animation
           R  ->  replay          ESC / Q  ->  quit
"""
import math
import os
import random
import sys

import pygame


REFERENCE_IMAGE = None


def load_reference_image():
    global REFERENCE_IMAGE
    path = os.path.join(os.path.dirname(__file__), "reference-rose.png")
    source = pygame.image.load(path).convert()
    source_width, source_height = source.get_size()
    grid = pygame.Surface((COLS, ROWS))
    grid.fill((0, 0, 0))

    for row in range(ROWS):
        y0 = row * source_height // ROWS
        y1 = (row + 1) * source_height // ROWS
        for col in range(COLS):
            x0 = col * source_width // COLS
            x1 = (col + 1) * source_width // COLS
            red_sum = [0, 0, 0]
            green_sum = [0, 0, 0]
            red_count = green_count = 0
            for y in range(y0, y1):
                for x in range(x0, x1):
                    red, green, blue, _ = source.get_at((x, y))
                    if red > 100 and red > green * 1.35 and red > blue * 1.25:
                        red_sum[0] += red
                        red_sum[1] += green
                        red_sum[2] += blue
                        red_count += 1
                    elif green > 35 and green > red * 1.12 and green > blue * 1.05:
                        green_sum[0] += red
                        green_sum[1] += green
                        green_sum[2] += blue
                        green_count += 1

            if red_count >= 2 and red_count >= green_count:
                grid.set_at((col, row), tuple(value // red_count for value in red_sum))
            elif green_count >= 2:
                grid.set_at((col, row), tuple(value // green_count for value in green_sum))

    REFERENCE_IMAGE = grid

# ----------------------------------------------------------------------------
# Config
# ----------------------------------------------------------------------------
COLS, ROWS = 112, 46          # size of the character grid
FONT_SIZE = 15
FPS = 60

T_BURN = 2.2                  # seconds the letter takes to burn away
T_GROW = 5.0                  # seconds the rose takes to grow (after the burn)
T_FIRE_END = 4.6              # flames/smoke stop being emitted after this (growth time)
MAX_SPARKS = 1600

rng = random.Random()
D2R = math.pi / 180.0

pygame.init()
font = pygame.font.SysFont("consolas,couriernew,dejavusansmono,menlo,monospace",
                           FONT_SIZE, bold=True)
CW = font.size("M")[0]                 # cell width  (px)
CH = font.get_linesize()               # cell height (px)
W, H = COLS * CW, ROWS * CH

IGX, IGY = W / 2, H * 0.50             # ignition point = centre of the heart
HS = 0.105 * W                         # heart size (px per heart-unit)
HX, HY = 0.12 * W, 0.122 * H           # rose head half-width / half-height (px)
RX, RY = W / 2, H * 0.34               # rose head centre
STEM_TOP = RY + 0.85 * HY
STEM_BOT = H - CH * 0.5
CONE_TOP = RY + 0.65 * HY              # the V-shaped leaf cone under the bloom
CONE_BOT = H - CH * 1.2


# ----------------------------------------------------------------------------
# Small helpers
# ----------------------------------------------------------------------------
def clamp(v, lo=0.0, hi=1.0):
    return lo if v < lo else hi if v > hi else v


def ease(u):
    u = clamp(u)
    return u * u * (3 - 2 * u)


def hash2(r, c):
    n = (r * 73856093) ^ (c * 19349663)
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0


def ramp(stops, n=64):
    """Colour look-up table: linear blend through the given RGB stops."""
    out = []
    for i in range(n):
        f = i / (n - 1) * (len(stops) - 1)
        k = min(int(f), len(stops) - 2)
        u = f - k
        a, b = stops[k], stops[k + 1]
        out.append(tuple(int(a[j] + (b[j] - a[j]) * u) for j in range(3)))
    return out


# colour tables (64 entries each -> the glyph cache stays small)
FIRE = ramp([(25, 0, 0), (150, 20, 0), (255, 110, 0), (255, 210, 60), (255, 255, 230)])
ROSE = ramp([(45, 0, 8), (120, 0, 18), (200, 10, 30), (255, 60, 70), (255, 150, 165), (255, 225, 225)])
LEAF = ramp([(0, 30, 10), (10, 105, 40), (60, 190, 80), (170, 255, 150)])
PAPER = ramp([(45, 25, 10), (125, 72, 30), (205, 135, 62), (255, 195, 115)])
HEART = ramp([(120, 20, 60), (220, 60, 130), (255, 120, 190), (255, 205, 232)])
SMOKE = ramp([(12, 12, 14), (70, 70, 78), (150, 150, 160)])
BLUE = ramp([(10, 20, 70), (60, 110, 255), (200, 230, 255)])
STARC = ramp([(30, 30, 40), (200, 200, 220)], 8)

RAMP_CH = " .:-=+*#%@"
HEART_CH = ".:-=+*#%&@"
FLAME_CH = ".,:;+*%#@"
PAPER_CH = "/\\|%&$#8@:;"

_glyphs = {}
MESSAGE = "For you my love!"
MESSAGE_FONT = pygame.font.SysFont("georgia", 54, italic=True)
HEART_FONT = pygame.font.SysFont("segoeuisymbol", 38, bold=True)
SMALL_FONT = pygame.font.SysFont("consolas", 18)


def glyph(ch, col):
    key = (ch, col)
    g = _glyphs.get(key)
    if g is None:
        g = font.render(ch, True, col)
        _glyphs[key] = g
    return g


def put(new, r, c, ch, col):
    if 0 <= r < ROWS and 0 <= c < COLS:
        new[(r, c)] = (ch, col)


def put_text(new, row, text, lut, level=0.9, col0=None):
    if col0 is None:
        col0 = (COLS - len(text)) // 2
    for i, ch in enumerate(text):
        if ch != " ":
            put(new, row, col0 + i, ch, lut[int(clamp(level) * (len(lut) - 1))])


# ----------------------------------------------------------------------------
# The letter (static part is precomputed once)
# ----------------------------------------------------------------------------
R0, R1 = 5, ROWS - 5
C0, C1 = 12, COLS - 13
CMID = (C0 + C1) / 2
HALFW = (C1 - C0) / 2

TEXT = {}


def _text_cells(row, s):
    c0 = (COLS - len(s)) // 2
    for i, ch in enumerate(s):
        TEXT[(row, c0 + i)] = ch


_text_cells(R0 + 3, "~ F o r   Y o u ~")
_text_cells(R1 - 4, "every word of this letter is yours")
HINT = {}
_s = "[ click the heart ]"
for i, ch in enumerate(_s):
    HINT[(R1 - 2, (COLS - len(_s)) // 2 + i)] = ch

PAPER_CELLS = []   # (r, c, dist_to_ignition, noise, char, brightness)
for r in range(R0, R1 + 1):
    for c in range(C0, C1 + 1):
        px, py = (c + 0.5) * CW, (r + 0.5) * CH
        h = hash2(r, c)
        edge = r in (R0, R1) or c in (C0, C1)
        if edge:
            ch, T = ("/" if (r + c) % 2 == 0 else "\\"), 0.85
        else:
            ch = PAPER_CH[int(h * len(PAPER_CH))]
            vign = min(r - R0, R1 - r, (c - C0) / 2.2, (C1 - c) / 2.2)
            T = 0.28 + 0.30 * hash2(c, r) + 0.10 * clamp(vign / 6.0)
            # envelope flap: a V of diagonal lines from the top corners
            flap = R0 + 1 + (1 - abs(c - CMID) / HALFW) * 11
            if abs(r - flap) < 0.5:
                ch, T = ("\\" if c < CMID else "/"), 0.80
        if (r, c) in TEXT:
            ch, T = TEXT[(r, c)], 1.0
        d0 = math.hypot(px - IGX, py - IGY)
        PAPER_CELLS.append((r, c, d0, hash2(r * 7, c * 3), ch, T))

R_FAR = max(math.hypot(x - IGX, y - IGY)
            for x in (C0 * CW, (C1 + 1) * CW) for y in (R0 * CH, (R1 + 1) * CH))
BAND = 110.0


def heart_f(x, y):
    """<= 1 inside the heart (deep notch at the top, point at the bottom)."""
    return x * x + (y - math.sqrt(abs(x))) ** 2


def heart_hit(mx, my):
    x, y = (mx - IGX) / (HS * 1.05), -(my - IGY) / (HS * 1.05) + 0.2
    return heart_f(x, y) <= 1.06


def heart_cells(now, hover):
    beat = (0.5 + 0.5 * math.sin(now * 4.2)) ** 4
    hs = HS * (1 + 0.07 * beat + (0.04 if hover else 0))
    out = {}
    r0, r1 = int((IGY - 1.5 * hs) // CH), int((IGY + 1.5 * hs) // CH)
    c0, c1 = int((IGX - 1.5 * hs) // CW), int((IGX + 1.5 * hs) // CW)
    for r in range(r0, r1 + 1):
        for c in range(c0, c1 + 1):
            x = ((c + 0.5) * CW - IGX) / hs
            y = -((r + 0.5) * CH - IGY) / hs + 0.2
            f = heart_f(x, y)
            if f <= 1:
                T = 0.50 + 0.28 * (y * 0.5 - x * 0.35) + 0.18 * beat + (0.18 if hover else 0)
                if f > 0.80:
                    ch, T = "@", 0.95
                else:
                    ch = HEART_CH[int(clamp(T) * (len(HEART_CH) - 1))]
                out[(r, c)] = (ch, clamp(T))
    return out


# ----------------------------------------------------------------------------
# The rose
# ----------------------------------------------------------------------------
def stem_x(py, now):
    s = clamp((py - STEM_TOP) / (STEM_BOT - STEM_TOP))
    return RX + 5 * math.sin(now * 1.3) * (1 - s)


def cone_hw(s):
    """Half-width (px) of the leaf cone: wide under the bloom, a point at the bottom."""
    return 0.16 * H * (1 - s) ** 0.8 + 10


def build_aura(g, now, new):
    """Blue light-streak aura behind the rose + a beam of light rising above it."""
    A = ease((g - 0.4) / 2.5)
    if A <= 0.01:
        return
    cmid = COLS / 2
    for r in range(ROWS):
        y = (r + 0.5) * CH
        if y <= RY:
            d = (RY - y) / (0.62 * H)
            half = 0.5 * COLS * (0.50 + 0.50 * (1 - clamp(d)))
            fall, streak = 1.0, True
        else:
            d = (y - RY) / (H - RY)
            half = 0.5 * COLS * clamp(1 - d)
            fall, streak = clamp(1 - d * 1.2), d < 0.22
        if half < 1:
            continue
        shift = int(now * (4 + (r * 7) % 5) * (1 if (r // 2) % 2 else -1))
        for c in range(int(cmid - half), int(cmid + half) + 1):
            k = min(1.0, abs(c - cmid) / half)
            if streak and r % 2 == 0:
                ch = "-=+-"[(c + shift) % 4]
                lv = A * fall * (0.10 + 0.30 * (1 - k) ** 0.7)
            else:
                if (c + r) % 3:
                    continue
                ch, lv = ":", A * fall * 0.15 * (1 - k)
            put(new, r, c, ch, BLUE[int(clamp(lv) * 63)])
    # vertical beam of light above the bloom
    top_row = int((RY - HY) // CH)
    for r in range(0, top_row):
        lv = A * (0.55 + 0.4 * math.sin(now * 3 + r * 0.7)) * (0.5 + 0.5 * r / max(1, top_row))
        put(new, r, int(cmid), "|*+"[(r + int(now * 6)) % 3], BLUE[int(clamp(lv) * 63)])
        for dc in (-1, 1):
            put(new, r, int(cmid) + dc, "+" if (r + dc) % 2 else ".", BLUE[int(clamp(lv * 0.7) * 63)])


def build_rose(g, now, new, front):
    sp = ease(g / 2.4)                    # stem growth
    lf = ease((g - 1.2) / 1.8)            # leaf-cone growth
    bl = ease((g - 1.6) / 2.6)            # bloom

    if REFERENCE_IMAGE is not None:
        bs = 0.16 + 0.84 * bl
        size = (max(1, int(COLS * bs)), max(1, int(ROWS * bs)))
        rose_image = pygame.transform.scale(REFERENCE_IMAGE, size)
        left = (COLS - size[0]) // 2
        top = ROWS - size[1]
        for ir in range(size[1]):
            for ic in range(size[0]):
                r, c = top + ir, left + ic
                cr, cg, cb, _ = rose_image.get_at((ic, ir))
                is_red = cr > 100 and cr > cg * 1.35 and cr > cb * 1.25
                is_green = cg > 35 and cg > cr * 1.12 and cg > cb * 1.05
                if not (is_red or is_green):
                    continue

                if is_red:
                    brightness = clamp((cr - cg) / 155)
                    ch = "8%$&@#"[min(5, int(brightness * 6))]
                    col = ROSE[int(clamp(0.35 + 0.65 * brightness) * 63)]
                    put(new, r, c, ch, col)
                    if r < RY // CH + 10:
                        front.append(((c + 0.5) * CW, (r + 0.5) * CH))
                else:
                    brightness = clamp((cg - cr) / 150)
                    ch = "%&o/\\#"[min(5, int(brightness * 6))]
                    col = LEAF[int(clamp(0.25 + 0.75 * brightness) * 63)]
                    put(new, r, c, ch, col)
        return
    y_front = STEM_BOT - (STEM_BOT - STEM_TOP) * sp
    head_cx = RX + 5 * math.sin(now * 1.3) * sp

    # --- stem -------------------------------------------------------------
    for r in range(max(0, int(y_front // CH)), ROWS):
        py = (r + 0.5) * CH
        xs = stem_x(py, now)
        for c in range(int((xs - 8) // CW), int((xs + 8) // CW) + 1):
            dx = (c + 0.5) * CW - xs
            if abs(dx) < 6.5:
                shade = 1 - abs(dx) / 7
                T = 0.35 + 0.50 * shade + 0.10 * math.sin(py * 0.05)
                put(new, r, c, "|" if abs(dx) < 3 else ":", LEAF[int(clamp(T) * 63)])

    # --- leaf cone (two big leaves forming a V around the stem) -----------
    if lf > 0.03:
        for r in range(max(0, int(max(y_front, CONE_TOP) // CH)), int(CONE_BOT // CH) + 1):
            py = (r + 0.5) * CH
            s = clamp((py - CONE_TOP) / (CONE_BOT - CONE_TOP))
            xs = stem_x(py, now)
            hw = cone_hw(s) * lf
            if hw < 4:
                continue
            inner = 9 + 0.10 * hw
            for c in range(int((xs - hw) // CW), int((xs + hw) // CW) + 1):
                dx = (c + 0.5) * CW - xs
                ax = abs(dx)
                if ax > hw:
                    continue
                if ax < inner:                      # dim gap between leaves and stem
                    if ax >= 6.5 and (r + c) % 2 == 0:
                        put(new, r, c, ":", LEAF[14])
                    continue
                side = 1 if dx > 0 else -1
                h = hash2(r, c)
                if hw - ax < CW * 1.2:              # outer rim of the leaf
                    ch, T = ("(" if side < 0 else ")"), 0.80
                elif int(s * 16 + ax / 11) % 3 == 0:  # veins
                    ch, T = ("/" if side > 0 else "\\"), 0.70
                else:
                    ch = "%&8o$"[int(h * 5)]
                    T = 0.20 + 0.35 * h + 0.15 * (1 - ax / hw)
                put(new, r, c, ch, LEAF[int(clamp(T) * 63)])

    # --- head: dense, layered bloom with an open spiral at the center -----
    if bl <= 0.01 and g < 1.6:
        return
    bs = 0.16 + 0.84 * bl
    heat = (1 - bl)                                   # still "on fire" while blooming
    for r in range(int((RY - 1.25 * HY * bs) // CH), int((RY + 1.25 * HY * bs) // CH) + 1):
        for c in range(int((head_cx - 1.25 * HX * bs) // CW), int((head_cx + 1.25 * HX * bs) // CW) + 1):
            u = ((c + 0.5) * CW - head_cx) / (HX * bs)
            v = ((r + 0.5) * CH - RY) / (HY * bs)
            taper = 1 - 0.34 * clamp((v - 0.05) / 0.95)
            uu = u / taper
            rr_ = math.hypot(uu, v)
            th = math.atan2(v, uu)

            # A slightly scalloped outline makes the petals overlap instead of
            # reading as a plain red ellipse.
            scallop = 0.065 * math.cos(8 * th + 0.25)
            scallop += 0.028 * math.cos(16 * th - 0.9)
            Rb = 1 + 0.048 * math.cos(5 * th + 0.6) + scallop
            if rr_ > Rb:
                continue
            rn = rr_ / Rb
            spiral = th + 4.8 * rn
            w = (spiral / (2 * math.pi) + rn * 0.60
                 - (1 - bl) * 1.15 + 0.025 * math.sin(now * 0.8)) % 1.0

            # Broad outer petals, narrower middle petals, and a bright center.
            if rn > 0.72:
                folds = 0.40 + 0.60 * math.cos(th * 7 + rn * 4.0) ** 2
            elif rn > 0.36:
                folds = 0.25 + 0.75 * math.cos(th * 11 - rn * 5.0) ** 2
            else:
                folds = 0.55 + 0.45 * math.cos(th * 6 - rn * 12.0) ** 2
            T = 0.22 + 0.52 * w ** 1.08 + 0.24 * folds
            T += 0.18 * (1 - rn) ** 2
            T -= 0.18 * max(0.0, math.cos(th * 7 + rn * 5.0) ** 12)
            if rn < 0.12:
                T *= 0.72
            T = clamp(T)
            if rn > 0.88:
                front.append(((c + 0.5) * CW, (r + 0.5) * CH))
            petal_gap = 0.105 - 0.025 * clamp((rn - 0.25) * 2)
            if w < petal_gap and rn > 0.12:                 # dark gap between petals
                put(new, r, c, " " if rn > 0.42 else ".", ROSE[5 if rn < 0.42 else 0])
                continue
            h = hash2(r, c)
            ch = "8%$&@#"[int(h * 6)] if T > 0.28 else "=+:*"[int(h * 4)]
            if heat > 0.02 and rng.random() < heat * (0.30 + 0.70 * rn * rn) * 0.9:
                f = clamp(0.45 + 0.5 * rng.random() + 0.2 * (1 - rn))
                put(new, r, c, "^*%#"[int(rng.random() * 4)], FIRE[int(f * 63)])
            else:
                put(new, r, c, ch, ROSE[int(clamp(0.28 + 0.50 * T) * 63)])


# ----------------------------------------------------------------------------
# Particles
# ----------------------------------------------------------------------------
def new_state():
    return {"t0": None, "burst": False, "sparks": [], "smoke": [], "streaks": [],
            "front": [], "mouse": (-1, -1), "hover": False}


def update_particles(st, now, dt):
    alive = []
    for s in st["sparks"]:                      # [x, y, vx, vy, life, maxlife, kind]
        s[4] -= dt
        if s[4] <= 0:
            continue
        s[0] += s[2] * dt
        s[1] += s[3] * dt
        if s[6] == 0:                           # ember
            s[3] += 90 * dt
            s[2] *= 1 - 0.8 * dt
        elif s[6] == 1:                         # petal dust: flutters down
            s[3] += 20 * dt
            s[2] += 40 * math.sin(now * 3 + s[0] * 0.05) * dt
        alive.append(s)
    st["sparks"] = alive
    if len(alive) > MAX_SPARKS:
        del st["sparks"][:len(alive) - MAX_SPARKS]

    st["smoke"] = [m for m in st["smoke"] if m[4] > 0]
    for m in st["smoke"]:                       # [x, y, vx, vy, life, maxlife]
        m[4] -= dt
        m[0] += m[2] * dt
        m[1] += m[3] * dt
        m[2] += 10 * math.sin(now * 2 + m[1] * 0.03) * dt

    st["streaks"] = [k for k in st["streaks"] if k[4] > 0]
    for k in st["streaks"]:                     # [y, x_head, speed, length, life, maxlife]
        k[4] -= dt
        k[1] += k[2] * dt


def emit(st, t, dt, now):
    sparks, smoke, front = st["sparks"], st["smoke"], st["front"]

    # embers shed by the burning paper
    if t < T_BURN:
        rb = (t / T_BURN) ** 1.3 * R_FAR
        for _ in range(int(70 * dt + rng.random())):
            a = rng.uniform(0, 360) * D2R
            x, y = IGX + rb * math.cos(a), IGY + rb * math.sin(a)
            if C0 * CW < x < (C1 + 1) * CW and R0 * CH < y < (R1 + 1) * CH:
                sparks.append([x, y, rng.uniform(-30, 30), -rng.uniform(40, 160),
                               rng.uniform(0.6, 1.4), 1.4, 0])

    # the big burst when the paper is gone
    if t > T_BURN and not st["burst"]:
        st["burst"] = True
        for _ in range(150):
            a, sp = rng.uniform(0, 360) * D2R, rng.uniform(80, 520)
            sparks.append([IGX, IGY, math.cos(a) * sp, math.sin(a) * sp,
                           rng.uniform(0.8, 2.0), 2.0, 0])
        for _ in range(7):                       # blue light streaks
            sd = rng.choice((-1, 1))
            st["streaks"].append([IGY + rng.uniform(-170, 170), IGX,
                                  sd * rng.uniform(900, 1600), rng.uniform(220, 420),
                                  rng.uniform(0.7, 1.2), 1.2])

    g = t - T_BURN
    if g <= 0:
        return
    # flames + smoke while the rose is "igniting"
    if g < T_FIRE_END and front:
        n = int(300 * dt * (1 - g / T_FIRE_END) + rng.random())
        for _ in range(n):
            x, y = front[rng.randrange(len(front))]
            sparks.append([x, y, rng.uniform(-70, 70), -rng.uniform(25, 140),
                           rng.uniform(0.5, 1.4), 1.4, 0])
        if rng.random() < 22 * dt:
            x, y = front[rng.randrange(len(front))]
            smoke.append([x, y - 0.05 * H, rng.uniform(-6, 6), -rng.uniform(25, 55),
                          rng.uniform(1.5, 3.0), 3.0])
    # gentle ambient glitter + falling petals once the rose is done
    if g > 2.0:
        for _ in range(int(6 * dt + rng.random())):
            sparks.append([RX + rng.uniform(-0.9, 0.9) * HX, RY + rng.uniform(-0.6, 0.9) * HY,
                           rng.uniform(-12, 12), -rng.uniform(8, 30), rng.uniform(1.2, 2.4), 2.4, 2])
        if g > T_GROW and rng.random() < 2.2 * dt:
            sparks.append([RX + rng.uniform(-0.8, 0.8) * HX, RY + rng.uniform(-0.2, 0.7) * HY,
                           rng.uniform(-15, 15), rng.uniform(20, 70), rng.uniform(3.0, 5.0), 5.0, 1])


# ----------------------------------------------------------------------------
# Render one frame into a dict {(row, col): (char, rgb)}
# ----------------------------------------------------------------------------
STARS = [(rng.randrange(ROWS), rng.randrange(COLS), rng.random() * 6.28, rng.choice(".'`+"))
         for _ in range(95)]


def render(t, now, dt, st):
    new = {}
    clicked = st["t0"] is not None

    # starfield
    for r, c, ph, ch in STARS:
        b = 0.5 + 0.5 * math.sin(now * 1.5 + ph)
        put(new, r, c, ch, STARC[int(b * 7)])

    # --- the letter -------------------------------------------------------
    burning = clicked and t < T_BURN + 0.1
    if not clicked or burning:
        rb = (t / T_BURN) ** 1.3 * R_FAR if clicked else 0
        hcells = heart_cells(now, st["hover"] and not clicked)
        blink = int(now * 1.6) % 2 == 0
        for r, c, d0, nz, ch0, T0 in PAPER_CELLS:
            hc = hcells.get((r, c))
            if hc:
                ch, T, lut = hc[0], hc[1], HEART
            elif not clicked and (r, c) in HINT:
                ch, T, lut = (HINT[(r, c)], 1.0, HEART) if blink else (ch0, T0, PAPER)
            else:
                ch, T, lut = ch0, T0, PAPER
            if clicked:
                d = d0 + BAND * 0.45 * (nz - 0.5)
                if d < rb - BAND:
                    continue
                if d < rb:
                    u = (rb - d) / BAND
                    f = (1 - u) ** 0.8 * (0.75 + 0.25 * rng.random())
                    new[(r, c)] = (FLAME_CH[int(f * (len(FLAME_CH) - 1))], FIRE[int(f * 63)])
                    continue
                k = clamp(1 - (d - rb) / 80)
                if k > 0:
                    T = min(1.0, T + 0.45 * k)
                    if rng.random() < k * 0.6:
                        lut = FIRE
            new[(r, c)] = (ch, lut[int(clamp(T) * 63)])

    # --- the rose ---------------------------------------------------------
    front = []
    g = t - T_BURN
    if clicked and g > 0:
        build_aura(g, now, new)
        build_rose(g, now, new, front)
    st["front"] = front

    # --- smoke, streaks, sparks ------------------------------------------
    for m in st["smoke"]:
        f = clamp(m[4] / m[5])
        put(new, int(m[1] // CH), int(m[0] // CW),
            ".:~"[min(2, int((1 - f) * 3))], SMOKE[int(f * 0.8 * 63)])
    for k in st["streaks"]:
        f = clamp(k[4] / k[5])
        row = int(k[0] // CH)
        sd = 1 if k[2] > 0 else -1
        n = int(k[3] // CW)
        for i in range(n):
            c = int(k[1] // CW) - sd * i
            put(new, row, c, ">" if (i == 0 and sd > 0) else "<" if (i == 0) else "=-"[i % 2],
                BLUE[int(f * (1 - i / n) * 63)])
    for s in st["sparks"]:
        f = clamp(s[4] / s[5])
        r, c = int(s[1] // CH), int(s[0] // CW)
        if s[6] == 0:
            ch = "*" if f > 0.7 else "+" if f > 0.4 else "'" if f > 0.2 else "."
            put(new, r, c, ch, FIRE[int(f * 63)])
        elif s[6] == 1:
            put(new, r, c, ",", ROSE[int((0.4 + 0.6 * f) * 63)])
        else:
            put(new, r, c, "+" if f > 0.5 else ".", FIRE[int((0.6 + 0.4 * f) * 63)])

    if clicked and g > T_GROW:
        fade = 1 - ease((g - T_GROW) / 1.35)
        for pos, (ch, color) in list(new.items()):
            new[pos] = (ch, tuple(int(channel * fade) for channel in color))
    return new


# ----------------------------------------------------------------------------
# Main loop
# ----------------------------------------------------------------------------
def draw_final_message(screen, g, now):
    start = T_GROW + 1.35
    if g < start:
        return

    reveal = (g - start) * 13
    visible = min(len(MESSAGE), int(reveal))
    if visible <= 0:
        return
    alpha = int(255 * ease((g - start) / 0.65))
    full_width = MESSAGE_FONT.size(MESSAGE)[0]
    x = (W - full_width) // 2
    y = int(H * 0.53)

    text = MESSAGE_FONT.render(MESSAGE[:visible], True, (255, 205, 225))
    shadow = MESSAGE_FONT.render(MESSAGE[:visible], True, (95, 10, 38))
    shadow.set_alpha(alpha // 2)
    text.set_alpha(alpha)
    screen.blit(shadow, (x + 3, y + 4))
    screen.blit(text, (x, y))

    heart_alpha = int(alpha * (0.78 + 0.22 * math.sin(now * 3)))
    for side in (-1, 1):
        pulse = 1 + 0.12 * math.sin(now * 4 + side)
        heart = HEART_FONT.render("♥", True, (255, 105, 165))
        heart = pygame.transform.smoothscale(
            heart, (int(HEART_FONT.size("♥")[0] * pulse),
                    int(HEART_FONT.get_linesize() * pulse)))
        heart.set_alpha(heart_alpha)
        hx = W // 2 + side * int(full_width * 0.58) - heart.get_width() // 2
        hy = y + int(22 * math.sin(now * 1.8 + side))
        screen.blit(heart, (hx, hy))

    if visible == len(MESSAGE):
        hint = SMALL_FONT.render("press R to replay", True, (175, 145, 160))
        hint.set_alpha(alpha)
        screen.blit(hint, ((W - hint.get_width()) // 2, y + 76))


def main():
    screen = pygame.display.set_mode((W, H))
    load_reference_image()
    pygame.display.set_caption("For You")
    clock = pygame.time.Clock()
    st = new_state()
    cursor_hand = False

    while True:
        dt = min(clock.tick(FPS) / 1000.0, 0.05)
        now = pygame.time.get_ticks() / 1000.0

        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            elif ev.type == pygame.KEYDOWN:
                if ev.key in (pygame.K_ESCAPE, pygame.K_q):
                    pygame.quit()
                    sys.exit()
                elif ev.key == pygame.K_r:
                    st = new_state()
                elif ev.key in (pygame.K_SPACE, pygame.K_RETURN) and st["t0"] is None:
                    st["t0"] = now
            elif ev.type == pygame.MOUSEMOTION:
                st["mouse"] = ev.pos
            elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                if st["t0"] is None and heart_hit(*ev.pos):
                    st["t0"] = now

        st["hover"] = st["t0"] is None and heart_hit(*st["mouse"])
        want_hand = st["hover"]
        if want_hand != cursor_hand:
            cursor_hand = want_hand
            try:
                pygame.mouse.set_cursor(pygame.SYSTEM_CURSOR_HAND if want_hand
                                        else pygame.SYSTEM_CURSOR_ARROW)
            except Exception:
                pass

        t = (now - st["t0"]) if st["t0"] is not None else 0.0
        if st["t0"] is not None:
            emit(st, t, dt, now)
        update_particles(st, now, dt)

        cells = render(t, now, dt, st)

        screen.fill((0, 0, 0))
        screen.blits([(glyph(ch, col), (c * CW, r * CH)) for (r, c), (ch, col) in cells.items()])
        if st["t0"] is not None:
            draw_final_message(screen, t - T_BURN, now)
        pygame.display.flip()


if __name__ == "__main__":
    main()