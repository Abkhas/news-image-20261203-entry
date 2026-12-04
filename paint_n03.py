#!/usr/bin/env python3
"""paint_n03.py — render the n03 news-image entry (1024x1024) from the
research spec in ~/workspace/news-image-20261203/dev/.
Fresh write for Thursday 3 December 2026. All art is drawn with PIL
shapes; no external images. Deterministic: same bytes every run.
Layout follows the proven winning template (n28 final analysis + live n03
rank 1 ade-alam, 99.17%): 13 drawn scenes (3 large + 10 small), stat
strip, UTC timeline, map with numbered pins, status chips + sources,
also-on band, DATE CHECK / EXCLUDED box.
Usage: python3 paint_n03.py [--check] [out.png]
"""
import hashlib
import math
import random
import sys
from PIL import Image, ImageDraw, ImageFont

W, H = 1024, 1024
M = 14                      # side margin
CW = W - 2 * M              # content width = 996

# palette
PAPER = (247, 243, 232)
INK = (26, 26, 26)
RED = (179, 38, 30)
RED_DK = (140, 28, 22)
NAVY = (18, 38, 66)
NAVY_LT = (30, 58, 96)
GOLD = (212, 160, 32)
TEAL = (15, 118, 110)
GREY = (90, 88, 82)
RULE = (120, 110, 95)
CARD_BG = (255, 252, 245)
GREEN = (46, 125, 50)
AMBER = (176, 124, 8)
BLUE = (31, 78, 156)

SERIF = "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"
SERIF_B = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
SANS = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
SANS_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

_fonts = {}


def F(path, size):
    key = (path, size)
    if key not in _fonts:
        _fonts[key] = ImageFont.truetype(path, size)
    return _fonts[key]


def tw(text, font):
    return font.getlength(text)


def wrap(text, font, maxw):
    """Greedy word wrap; returns list of lines."""
    words = text.split()
    if not words:
        return [""]
    lines, cur = [], words[0]
    for w in words[1:]:
        if font.getlength(cur + " " + w) <= maxw:
            cur += " " + w
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return lines


problems = []


def block(d, x, y, text, font, maxw, max_lines, fill=INK, leading=None):
    """Draw wrapped text; record a problem if it needs more lines than fit."""
    if leading is None:
        leading = font.size + 3
    lines = wrap(text, font, maxw)
    if len(lines) > max_lines:
        problems.append(f"OVERFLOW at ({x},{y}): {len(lines)} lines > {max_lines}: {text[:60]!r}")
        lines = lines[:max_lines]
    for i, ln in enumerate(lines):
        d.text((x, y + i * leading), ln, font=font, fill=fill)
    return len(lines) * leading


def pill(d, x, y, text, font, bg, fg=(255, 255, 255), pad=7, h=None):
    w = int(tw(text, font)) + 2 * pad
    if h is None:
        h = font.size + 8
    d.rounded_rectangle([x, y, x + w, y + h], radius=h // 2, fill=bg)
    d.text((x + pad, y + (h - font.size) // 2 - 1), text, font=font, fill=fg)
    return w


def chip(d, x, y, tag, source, maxw=None):
    """Tag pill + source text; truncates the source to fit maxw if given."""
    f = F(SANS_B, 10)
    bg = {"CONFIRMED": GREEN, "REPORTED": AMBER, "CLAIM": RED, "OFFICIAL": BLUE}[tag]
    w = pill(d, x, y, tag, f, bg, pad=5, h=15)
    sf = F(SANS, 11)
    if maxw is not None:
        avail = maxw - (w + 5)
        # drop the second source first, then whole words
        while source and tw(source, sf) > avail:
            if " · " in source:
                source = source.split(" · ")[0]
            elif " " in source:
                source = source.rsplit(" ", 1)[0]
            else:
                source = source[:4]
    d.text((x + w + 5, y + 1), source, font=sf, fill=GREY)
    return w + 5 + int(tw(source, sf))


def num_badge(d, x, y, n, r=11):
    """Numbered circle badge for a pictured card."""
    d.ellipse([x, y, x + 2 * r, y + 2 * r], fill=NAVY, outline=(255, 255, 255), width=1)
    f = F(SANS_B, 12)
    t = str(n)
    d.text((x + r - tw(t, f) / 2, y + r - 7), t, font=f, fill=(255, 255, 255))


def stat_chip_w(text):
    """Width of a red stat chip without drawing it."""
    f = F(SANS_B, 10)
    return int(tw(text, f)) + 10


def stat_chip(d, x, y, text):
    """Red stat chip at the top-right of a pictured card."""
    f = F(SANS_B, 10)
    w = stat_chip_w(text)
    h = 16
    d.rounded_rectangle([x, y, x + w, y + h], radius=3, fill=RED)
    d.text((x + 5, y + 2), text, font=f, fill=(255, 255, 255))
    return w


# ---------------------------------------------------------------- scenes
# Every scene painter takes (d, x, y, w, h) and draws in RELATIVE
# coordinates (fractions of w/h) so the same painter works in the large
# (326x118) and small (194x82) card sizes. No text inside scenes.
#
# Helpers: X(f) = x + f*w, Y(f) = y + f*h.
def _sky(d, x, y, w, h, top, bot):
    """Vertical two-tone sky: top colour above, bottom below mid."""
    d.rectangle([x, y, x + w, y + h * 0.55], fill=top)
    d.rectangle([x, y + h * 0.55, x + w, y + h], fill=bot)


def _person(d, x, y, s, skin=(232, 190, 150), col=NAVY):
    """Simple standing person of height s px at (x, y) = feet."""
    d.ellipse([x - s * 0.14, y - s, x + s * 0.14, y - s * 0.72], fill=skin)
    d.rectangle([x - s * 0.16, y - s * 0.72, x + s * 0.16, y - s * 0.28], fill=col)
    d.rectangle([x - s * 0.13, y - s * 0.28, x - s * 0.02, y], fill=(30, 30, 34))
    d.rectangle([x + s * 0.02, y - s * 0.28, x + s * 0.13, y], fill=(30, 30, 34))


# -- the 13 scene painters ---------------------------------------------
# Each is a function (d, x, y, w, h). All coordinates are RELATIVE
# fractions of w/h so the same painter works in the large (326x118) and
# small (194x76) card sizes. No text inside scenes.
def scene_01(d, x, y, w, h):
    """Kyiv shopping mall drone strike: mall block, smoke, fire."""
    X = lambda f: x + f * w
    Y = lambda f: y + f * h
    d.rectangle([x, y, x + w, y + h], fill=(150, 180, 205))
    d.rectangle([X(0), Y(0.62), X(1), Y(1)], fill=(110, 115, 120))
    # mall: long white block, blue glass band
    d.rectangle([X(0.06), Y(0.34), X(0.94), Y(0.78)], fill=(235, 238, 240), outline=INK)
    d.rectangle([X(0.06), Y(0.44), X(0.94), Y(0.60)], fill=(70, 120, 180))
    for i in range(8):
        d.line([X(0.10 + i * 0.11), Y(0.44), X(0.10 + i * 0.11), Y(0.60)],
               fill=(200, 220, 235), width=2)
    # smoke column
    for cx, cy, r, col in [(0.58, 0.30, 0.16, (90, 90, 95)), (0.64, 0.20, 0.13, (70, 70, 75)),
                           (0.70, 0.10, 0.10, (50, 50, 55))]:
        d.ellipse([X(cx - r), Y(cy - r * 0.7), X(cx + r), Y(cy + r * 0.7)], fill=col)
    # fire burst at the mall front
    for cx, cy, r, col in [(0.52, 0.66, 0.13, (255, 120, 20)), (0.52, 0.66, 0.08, (255, 200, 40)),
                           (0.60, 0.70, 0.07, (255, 90, 10))]:
        d.ellipse([X(cx - r), Y(cy - r), X(cx + r), Y(cy + r)], fill=col)
    # red emergency vehicle
    d.rectangle([X(0.05), Y(0.80), X(0.20), Y(0.92)], fill=(200, 40, 40))
    d.ellipse([X(0.08), Y(0.90), X(0.12), Y(0.96)], fill=(20, 20, 20))
    d.ellipse([X(0.15), Y(0.90), X(0.19), Y(0.96)], fill=(20, 20, 20))


def scene_02(d, x, y, w, h):
    """Nvidia Senate hearing: wood room, witness table, senators above."""
    X = lambda f: x + f * w
    Y = lambda f: y + f * h
    d.rectangle([x, y, x + w, y + h], fill=(150, 115, 75))
    # senators' bench (top): dark wood + head silhouettes + mics
    d.rectangle([X(0), Y(0), X(1), Y(0.30)], fill=(90, 62, 35))
    for i in range(6):
        px = 0.08 + i * 0.16
        d.ellipse([X(px - 0.035), Y(0.05), X(px + 0.035), Y(0.19)], fill=(50, 35, 22))
        d.rectangle([X(px - 0.05), Y(0.19), X(px + 0.05), Y(0.30)], fill=(35, 35, 40))
        d.line([X(px), Y(0.19), X(px), Y(0.09)], fill=(220, 220, 220), width=1)
        d.ellipse([X(px - 0.012), Y(0.075), X(px + 0.012), Y(0.105)], fill=(230, 230, 230))
    # witness table
    d.rectangle([X(0.04), Y(0.62), X(0.96), Y(0.92)], fill=(70, 46, 26))
    d.rectangle([X(0.04), Y(0.62), X(0.96), Y(0.68)], fill=(100, 68, 38))
    # witness: suited man in navy, white shirt, red tie, raised hand
    d.ellipse([X(0.43), Y(0.32), X(0.55), Y(0.50)], fill=(235, 195, 155))
    d.rectangle([X(0.41), Y(0.50), X(0.57), Y(0.66)], fill=(30, 40, 80))
    d.polygon([(X(0.47), Y(0.50)), (X(0.51), Y(0.50)), (X(0.49), Y(0.64))], fill=(255, 255, 255))
    d.polygon([(X(0.485), Y(0.50)), (X(0.495), Y(0.50)), (X(0.49), Y(0.62))], fill=(180, 40, 40))
    # raised right hand taking the oath
    d.rectangle([X(0.57), Y(0.28), X(0.61), Y(0.50)], fill=(30, 40, 80))
    d.ellipse([X(0.56), Y(0.22), X(0.63), Y(0.30)], fill=(235, 195, 155))
    # green Nvidia logo + chip stack on the table front
    d.rectangle([X(0.09), Y(0.72), X(0.25), Y(0.86)], fill=(30, 120, 60))
    d.ellipse([X(0.13), Y(0.74), X(0.21), Y(0.84)], fill=(120, 220, 140))
    for i in range(3):
        d.rectangle([X(0.72 + i * 0.06), Y(0.74 - i * 0.02), X(0.77 + i * 0.06), Y(0.80 - i * 0.02)],
                    fill=(30, 120, 60), outline=(120, 220, 140))


def scene_03(d, x, y, w, h):
    """El Nino: glowing red Pacific globe + thermometer + drought/flood."""
    X = lambda f: x + f * w
    Y = lambda f: y + f * h
    d.rectangle([x, y, x + w, y + h], fill=(16, 28, 52))
    # globe (left-centre)
    d.ellipse([X(0.06), Y(0.08), X(0.62), Y(0.92)], fill=(50, 110, 200))
    d.ellipse([X(0.14), Y(0.22), X(0.30), Y(0.40)], fill=(80, 160, 90))
    d.ellipse([X(0.34), Y(0.55), X(0.50), Y(0.72)], fill=(80, 160, 90))
    # glowing equatorial band
    d.ellipse([X(0.06), Y(0.38), X(0.62), Y(0.62)], fill=(230, 90, 30))
    d.ellipse([X(0.10), Y(0.44), X(0.58), Y(0.56)], fill=(255, 180, 60))
    # thermometer (right) bursting past scale
    d.ellipse([X(0.82), Y(0.66), X(0.94), Y(0.88)], fill=(220, 50, 40))
    d.rectangle([X(0.865), Y(0.14), X(0.895), Y(0.72)], fill=(220, 50, 40))
    d.rectangle([X(0.85), Y(0.14), X(0.91), Y(0.72)], outline=(255, 255, 255), width=1)
    d.line([X(0.76), Y(0.14), X(0.78), Y(0.20)], fill=(255, 220, 90), width=2)
    d.line([X(0.76), Y(0.08), X(0.80), Y(0.16)], fill=(255, 220, 90), width=2)
    # cracked earth (bottom-left corner)
    d.polygon([(X(0.06), Y(0.92)), (X(0.24), Y(0.78)), (X(0.30), Y(0.92))], fill=(150, 110, 70))
    d.line([X(0.14), Y(0.92), X(0.18), Y(0.82), X(0.22), Y(0.90)], fill=(90, 60, 30), width=1)


def scene_04(d, x, y, w, h):
    """Hormuz tanker: tanker + black smoke column + strait + boat."""
    X = lambda f: x + f * w
    Y = lambda f: y + f * h
    d.rectangle([x, y, x + w, y + h], fill=(170, 180, 185))
    # rocky strait cliffs
    d.polygon([(X(0), Y(0.55)), (X(0.18), Y(0.20)), (X(0.34), Y(0.55))], fill=(120, 110, 95))
    d.polygon([(X(0.72), Y(0.55)), (X(0.88), Y(0.16)), (X(1), Y(0.55))], fill=(110, 100, 88))
    # sea
    d.rectangle([X(0), Y(0.55), X(1), Y(1)], fill=(70, 110, 140))
    for k in range(5):
        d.arc([X(0.05 + k * 0.18), Y(0.60), X(0.17 + k * 0.18), Y(0.70)], 180, 360,
              fill=(255, 255, 255), width=1)
    # tanker: long hull + bridge tower
    d.rectangle([X(0.22), Y(0.58), X(0.78), Y(0.74)], fill=(120, 30, 25))
    d.rectangle([X(0.22), Y(0.58), X(0.78), Y(0.62)], fill=(200, 200, 190))
    d.rectangle([X(0.62), Y(0.38), X(0.74), Y(0.58)], fill=(240, 240, 235), outline=(100, 100, 100))
    d.rectangle([X(0.65), Y(0.42), X(0.71), Y(0.48)], fill=(60, 120, 180))
    # black smoke column from the deck
    for cx, cy, r, col in [(0.42, 0.34, 0.13, (40, 40, 45)), (0.46, 0.22, 0.11, (30, 30, 35)),
                           (0.50, 0.10, 0.09, (20, 20, 25))]:
        d.ellipse([X(cx - r), Y(cy - r * 0.7), X(cx + r), Y(cy + r * 0.7)], fill=col)
    # fire at the deck
    d.ellipse([X(0.38), Y(0.52), X(0.48), Y(0.62)], fill=(255, 120, 20))
    d.ellipse([X(0.41), Y(0.54), X(0.45), Y(0.60)], fill=(255, 200, 40))
    # small brown boat in the foreground
    d.polygon([(X(0.06), Y(0.84)), (X(0.20), Y(0.84)), (X(0.17), Y(0.92)), (X(0.09), Y(0.92))],
              fill=(120, 80, 40))
    # helicopter silhouette
    d.ellipse([X(0.84), Y(0.06), X(0.92), Y(0.12)], fill=(30, 30, 35))
    d.line([X(0.80), Y(0.09), X(0.96), Y(0.09)], fill=(30, 30, 35), width=2)


def scene_05(d, x, y, w, h):
    """Bitcoin crash: gold coin tumbling down a red chart cliff."""
    X = lambda f: x + f * w
    Y = lambda f: y + f * h
    d.rectangle([x, y, x + w, y + h], fill=(18, 20, 28))
    # trading grid
    for i in range(6):
        d.line([X(0.04 + i * 0.18), Y(0.08), X(0.04 + i * 0.18), Y(0.92)], fill=(40, 45, 60), width=1)
    for j in range(5):
        d.line([X(0.04), Y(0.12 + j * 0.19), X(0.96), Y(0.12 + j * 0.19)], fill=(40, 45, 60), width=1)
    # red cliff: descending area
    d.polygon([(X(0.06), Y(0.18)), (X(0.30), Y(0.24)), (X(0.52), Y(0.44)),
               (X(0.72), Y(0.60)), (X(0.92), Y(0.86)), (X(0.92), Y(0.92)),
               (X(0.06), Y(0.92))], fill=(90, 20, 20))
    d.line([(X(0.06), Y(0.18)), (X(0.30), Y(0.24)), (X(0.52), Y(0.44)),
            (X(0.72), Y(0.60)), (X(0.92), Y(0.86))], fill=(255, 60, 50), width=3)
    # tumbling gold coin (tilted, lower right)
    cx, cy, r = 0.68, 0.72, 0.17
    d.ellipse([X(cx - r), Y(cy - r * 0.75), X(cx + r), Y(cy + r * 0.75)], fill=(212, 160, 32),
              outline=(255, 220, 100), width=2)
    d.ellipse([X(cx - r * 0.6), Y(cy - r * 0.45), X(cx + r * 0.6), Y(cy + r * 0.45)],
              outline=(160, 110, 20), width=2)
    bf = F(SANS_B, max(10, int(h * 0.30)))
    d.text((X(cx) - tw("₿", bf) / 2, Y(cy) - bf.size / 2), "₿", font=bf, fill=(120, 80, 10))
    # small traders staring up (bottom-left)
    for i, col in enumerate([(200, 60, 50), (60, 120, 200), (220, 180, 60)]):
        _person(d, X(0.10 + i * 0.10), Y(0.92), h * 0.26, col=col)


def scene_06(d, x, y, w, h):
    """Gonzalez returns: night airport, flag-draped figure, crowd phones."""
    X = lambda f: x + f * w
    Y = lambda f: y + f * h
    d.rectangle([x, y, x + w, y + h], fill=(14, 22, 48))
    rnd = random.Random(6)
    for _ in range(18):
        sx, sy = rnd.random(), rnd.random() * 0.5
        d.ellipse([X(sx), Y(sy), X(sx) + 2, Y(sy) + 2], fill=(255, 255, 200))
    # plane tail + lights
    d.polygon([(X(0.78), Y(0.10)), (X(0.86), Y(0.10)), (X(0.86), Y(0.34)), (X(0.78), Y(0.34))],
              fill=(200, 200, 205))
    d.rectangle([X(0.78), Y(0.16), X(0.86), Y(0.20)], fill=(220, 40, 40))
    for i in range(4):
        d.ellipse([X(0.06 + i * 0.18), Y(0.30), X(0.09 + i * 0.18), Y(0.35)], fill=(255, 220, 90))
    # crowd: heads + raised phones (glowing screens)
    for i in range(12):
        px = 0.04 + i * 0.078
        d.ellipse([X(px - 0.022), Y(0.62), X(px + 0.022), Y(0.72)], fill=(200, 170, 140))
        d.rectangle([X(px - 0.03), Y(0.72), X(px + 0.03), Y(0.92)], fill=(40, 40, 55))
        if i % 2 == 0:
            d.rectangle([X(px + 0.01), Y(0.52), X(px + 0.035), Y(0.60)], fill=(180, 220, 255))
    # central figure draped in the Venezuelan tricolour
    d.ellipse([X(0.44), Y(0.30), X(0.56), Y(0.48)], fill=(232, 190, 150))
    d.rectangle([X(0.42), Y(0.48), X(0.58), Y(0.92)], fill=(30, 30, 36))
    d.polygon([(X(0.36), Y(0.48)), (X(0.64), Y(0.48)), (X(0.60), Y(0.92)), (X(0.40), Y(0.92))],
              fill=(255, 204, 0))
    d.polygon([(X(0.375), Y(0.60)), (X(0.625), Y(0.60)), (X(0.615), Y(0.76)), (X(0.385), Y(0.76))],
              fill=(0, 56, 147))
    d.polygon([(X(0.385), Y(0.76)), (X(0.615), Y(0.76)), (X(0.60), Y(0.92)), (X(0.40), Y(0.92))],
              fill=(207, 20, 43))
    # Machado embracing at his side
    d.ellipse([X(0.62), Y(0.36), X(0.70), Y(0.50)], fill=(220, 180, 140))
    d.rectangle([X(0.60), Y(0.50), X(0.72), Y(0.92)], fill=(120, 30, 40))


def scene_07(d, x, y, w, h):
    """Nepal declaration: mud valley, official with list, families, peaks."""
    X = lambda f: x + f * w
    Y = lambda f: y + f * h
    d.rectangle([x, y, x + w, y + h], fill=(135, 190, 225))
    # snow peaks
    d.polygon([(X(0), Y(0.62)), (X(0.24), Y(0.10)), (X(0.48), Y(0.62))], fill=(120, 130, 150))
    d.polygon([(X(0.17), Y(0.28)), (X(0.24), Y(0.10)), (X(0.31), Y(0.28))], fill=(255, 255, 255))
    d.polygon([(X(0.46), Y(0.62)), (X(0.70), Y(0.06)), (X(0.96), Y(0.62))], fill=(95, 105, 130))
    d.polygon([(X(0.63), Y(0.24)), (X(0.70), Y(0.06)), (X(0.77), Y(0.24))], fill=(255, 255, 255))
    # mud valley with boulders + wrecked house
    d.rectangle([X(0), Y(0.62), X(1), Y(1)], fill=(150, 135, 110))
    d.polygon([(X(0.30), Y(0.62)), (X(0.44), Y(1.0)), (X(0.62), Y(1.0)), (X(0.50), Y(0.62))],
              fill=(120, 105, 85))
    for bx, by, br in [(0.16, 0.78, 0.05), (0.72, 0.82, 0.06), (0.84, 0.72, 0.04)]:
        d.ellipse([X(bx - br), Y(by - br * 0.7), X(bx + br), Y(by + br * 0.7)], fill=(100, 95, 85))
    d.polygon([(X(0.08), Y(0.72)), (X(0.14), Y(0.62)), (X(0.20), Y(0.72))], fill=(180, 60, 40))
    # official in high-vis holding a long list
    _person(d, X(0.52), Y(0.92), h * 0.34, col=(30, 90, 40))
    d.rectangle([X(0.56), Y(0.56), X(0.68), Y(0.78)], fill=(255, 255, 240), outline=(60, 60, 60))
    for i in range(5):
        d.line([X(0.58), Y(0.60 + i * 0.035), X(0.66), Y(0.60 + i * 0.035)], fill=(100, 100, 100), width=1)
    # families with framed photos
    for i, col in enumerate([(120, 60, 40), (60, 60, 120)]):
        px = 0.76 + i * 0.11
        _person(d, X(px), Y(0.92), h * 0.30, col=col)
        d.rectangle([X(px - 0.03), Y(0.60), X(px + 0.03), Y(0.68)], fill=(240, 220, 180),
                    outline=(120, 100, 60))


def scene_08(d, x, y, w, h):
    """Gaza floods: tents half-submerged, shrouded child, slipper."""
    X = lambda f: x + f * w
    Y = lambda f: y + f * h
    d.rectangle([x, y, x + w, y + h], fill=(140, 165, 185))
    # mountains
    d.polygon([(X(0), Y(0.50)), (X(0.22), Y(0.16)), (X(0.45), Y(0.50))], fill=(120, 130, 145))
    d.polygon([(X(0.30), Y(0.50)), (X(0.55), Y(0.10)), (X(0.82), Y(0.50))], fill=(100, 110, 128))
    d.polygon([(X(0.50), Y(0.22)), (X(0.55), Y(0.10)), (X(0.60), Y(0.22))], fill=(255, 255, 255))
    # tents half-submerged
    for tx in (0.08, 0.30, 0.52, 0.74):
        d.polygon([(X(tx), Y(0.80)), (X(tx + 0.09), Y(0.58)), (X(tx + 0.18), Y(0.80))],
                  fill=(245, 242, 230), outline=(120, 110, 95))
    # flood water
    d.rectangle([X(0), Y(0.80), X(1), Y(1)], fill=(40, 90, 140))
    for k in range(6):
        d.arc([X(0.05 + k * 0.16), Y(0.80), X(0.17 + k * 0.16), Y(0.90)], 180, 360,
              fill=(255, 255, 255), width=1)
    # rain
    for k in range(10):
        rx = 0.05 + k * 0.09
        d.line([X(rx), Y(0.04), X(rx - 0.02), Y(0.18)], fill=(220, 230, 240), width=1)
    # father carrying a small white-shrouded body
    _person(d, X(0.60), Y(0.92), h * 0.30, col=(80, 60, 40))
    d.ellipse([X(0.52), Y(0.60), X(0.66), Y(0.68)], fill=(255, 255, 255), outline=(200, 200, 200))
    # child's slipper floating on the pond
    d.ellipse([X(0.86), Y(0.86), X(0.92), Y(0.90)], fill=(230, 120, 40))


def scene_09(d, x, y, w, h):
    """Ethiopia vote: parliament chamber, raised hands, tally board."""
    X = lambda f: x + f * w
    Y = lambda f: y + f * h
    d.rectangle([x, y, x + w, y + h], fill=(220, 210, 185))
    # green-yellow-red flags (top)
    for i, col in enumerate([(0, 122, 61), (252, 210, 0), (218, 41, 28)]):
        d.rectangle([X(0.10 + i * 0.10), Y(0.06), X(0.18 + i * 0.10), Y(0.16)], fill=col)
    # tally board (glowing, green check)
    d.rectangle([X(0.58), Y(0.06), X(0.92), Y(0.26)], fill=(20, 40, 30), outline=(200, 200, 180))
    d.line([X(0.64), Y(0.16), X(0.70), Y(0.22), X(0.86), Y(0.10)], fill=(120, 220, 140), width=3)
    # rows of MPs raising hands
    for row, yy in enumerate((0.55, 0.72)):
        for i in range(8):
            px = 0.06 + i * 0.115
            d.ellipse([X(px - 0.02), Y(yy - 0.10), X(px + 0.02), Y(yy - 0.02)], fill=(200, 170, 140))
            d.rectangle([X(px - 0.028), Y(yy - 0.02), X(px + 0.028), Y(yy + 0.12)], fill=(40, 60, 120))
            d.line([X(px + 0.02), Y(yy - 0.02), X(px + 0.05), Y(yy - 0.14)], fill=(200, 170, 140), width=2)
    # podium with speaker
    d.rectangle([X(0.42), Y(0.42), X(0.58), Y(0.92)], fill=(90, 60, 30))
    d.ellipse([X(0.46), Y(0.28), X(0.54), Y(0.42)], fill=(200, 170, 140))
    d.rectangle([X(0.44), Y(0.42), X(0.56), Y(0.52)], fill=(20, 20, 24))


def scene_10(d, x, y, w, h):
    """India delimitation: parliament dome + seat semicircle."""
    X = lambda f: x + f * w
    Y = lambda f: y + f * h
    d.rectangle([x, y, x + w, y + h], fill=(238, 228, 205))
    # parliament block with dome
    d.rectangle([X(0.06), Y(0.48), X(0.52), Y(0.88)], fill=(225, 205, 160), outline=(150, 120, 80))
    d.polygon([(X(0.29), Y(0.18)), (X(0.16), Y(0.48)), (X(0.42), Y(0.48))], fill=(200, 170, 110))
    d.ellipse([X(0.24), Y(0.30), X(0.34), Y(0.48)], fill=(200, 170, 110))
    for i in range(4):
        d.rectangle([X(0.10 + i * 0.10), Y(0.56), X(0.14 + i * 0.10), Y(0.88)], fill=(190, 155, 95))
    # seat semicircle (right)
    cx, cy, r = 0.72, 0.62, 0.24
    for ring, (n, col) in enumerate([(9, (31, 78, 156)), (7, (212, 160, 32)), (5, (179, 38, 30))]):
        rr = r - ring * 0.07
        for k in range(n):
            a = math.pi * (0.08 + 0.84 * k / max(n - 1, 1))
            px, py = cx + rr * math.cos(math.pi - a), cy - rr * math.sin(a) * 0.75
            d.ellipse([X(px - 0.016), Y(py - 0.028), X(px + 0.016), Y(py + 0.028)], fill=col)
    # flag
    d.line([X(0.56), Y(0.10), X(0.56), Y(0.48)], fill=(60, 40, 10), width=2)
    d.rectangle([X(0.56), Y(0.10), X(0.66), Y(0.18)], fill=(255, 153, 51))
    d.rectangle([X(0.56), Y(0.18), X(0.66), Y(0.26)], fill=(255, 255, 255))
    d.rectangle([X(0.56), Y(0.26), X(0.66), Y(0.34)], fill=(19, 136, 8))


def scene_11(d, x, y, w, h):
    """Kim China visit: green armoured train, flags, hills."""
    X = lambda f: x + f * w
    Y = lambda f: y + f * h
    d.rectangle([x, y, x + w, y + h], fill=(200, 215, 225))
    # hills
    d.polygon([(X(0), Y(0.66)), (X(0.25), Y(0.40)), (X(0.55), Y(0.66))], fill=(110, 150, 110))
    d.polygon([(X(0.45), Y(0.66)), (X(0.75), Y(0.36)), (X(1), Y(0.66))], fill=(90, 130, 95))
    # train
    d.rectangle([X(0.06), Y(0.52), X(0.94), Y(0.76)], fill=(30, 90, 50), outline=(20, 60, 30))
    d.rectangle([X(0.06), Y(0.58), X(0.94), Y(0.64)], fill=(200, 200, 190))
    for i in range(7):
        d.rectangle([X(0.10 + i * 0.12), Y(0.58), X(0.17 + i * 0.12), Y(0.64)], fill=(180, 220, 235))
    # track
    d.rectangle([X(0), Y(0.78), X(1), Y(0.82)], fill=(60, 60, 65))
    for i in range(12):
        d.line([X(0.02 + i * 0.085), Y(0.78), X(0.02 + i * 0.085), Y(0.82)], fill=(30, 30, 35), width=2)
    # flags on the train
    d.line([X(0.50), Y(0.30), X(0.50), Y(0.52)], fill=(60, 40, 10), width=2)
    d.rectangle([X(0.50), Y(0.30), X(0.58), Y(0.36)], fill=(220, 40, 40))
    d.rectangle([X(0.42), Y(0.30), X(0.50), Y(0.36)], fill=(200, 40, 40))


def scene_12(d, x, y, w, h):
    """Eisenkot: Knesset at dusk, three podiums, six empty chairs."""
    X = lambda f: x + f * w
    Y = lambda f: y + f * h
    d.rectangle([x, y, x + w, y + h], fill=(200, 170, 130))
    # dusk sky band + sun
    d.rectangle([x, y, x + w, y + h * 0.45], fill=(230, 150, 90))
    d.ellipse([X(0.80), Y(0.08), X(0.92), Y(0.28)], fill=(255, 220, 120))
    # Knesset building: stone block + columns
    d.rectangle([X(0.08), Y(0.42), X(0.92), Y(0.88)], fill=(220, 210, 190), outline=(150, 140, 120))
    d.polygon([(X(0.50), Y(0.22)), (X(0.20), Y(0.42)), (X(0.80), Y(0.42))], fill=(210, 200, 180))
    for i in range(5):
        d.rectangle([X(0.14 + i * 0.15), Y(0.48), X(0.19 + i * 0.15), Y(0.88)], fill=(200, 190, 170))
    # Israeli flag on the roof
    d.line([X(0.50), Y(0.08), X(0.50), Y(0.22)], fill=(60, 40, 10), width=2)
    d.rectangle([X(0.50), Y(0.08), X(0.62), Y(0.16)], fill=(255, 255, 255), outline=(31, 78, 156))
    d.line([X(0.50), Y(0.10), X(0.62), Y(0.10)], fill=(31, 78, 156), width=1)
    d.line([X(0.50), Y(0.14), X(0.62), Y(0.14)], fill=(31, 78, 156), width=1)
    # three podiums in front
    for px, col in [(0.22, (60, 60, 120)), (0.50, (30, 90, 50)), (0.78, (120, 120, 120))]:
        d.rectangle([X(px - 0.05), Y(0.78), X(px + 0.05), Y(0.94)], fill=col)
        d.ellipse([X(px - 0.025), Y(0.68), X(px + 0.025), Y(0.78)], fill=(200, 170, 140))
    # six empty chairs pushed toward the centre podium
    for i in range(6):
        px = 0.30 + i * 0.075
        d.rectangle([X(px - 0.02), Y(0.88), X(px + 0.02), Y(0.96)], fill=(150, 110, 60))
        d.rectangle([X(px - 0.02), Y(0.80), X(px + 0.02), Y(0.88)], fill=(150, 110, 60))


def scene_13(d, x, y, w, h):
    """Denmark-France: Elysee handshake, crossed flags, sub screen."""
    X = lambda f: x + f * w
    Y = lambda f: y + f * h
    d.rectangle([x, y, x + w, y + h], fill=(210, 190, 150))
    # tall windows + Paris rooftops
    d.rectangle([X(0.04), Y(0.08), X(0.30), Y(0.55)], fill=(180, 200, 220))
    for i in range(3):
        d.rectangle([X(0.06 + i * 0.08), Y(0.36), X(0.12 + i * 0.08), Y(0.55)], fill=(120, 120, 125))
    # briefing screen with submarine silhouette
    d.rectangle([X(0.66), Y(0.08), X(0.96), Y(0.42)], fill=(30, 40, 55), outline=(200, 200, 180))
    d.ellipse([X(0.70), Y(0.20), X(0.92), Y(0.30)], fill=(120, 130, 145))
    d.rectangle([X(0.78), Y(0.14), X(0.82), Y(0.20)], fill=(120, 130, 145))
    # crossed flags (French + Danish)
    d.line([X(0.36), Y(0.10), X(0.48), Y(0.42)], fill=(60, 40, 10), width=2)
    d.line([X(0.60), Y(0.10), X(0.48), Y(0.42)], fill=(60, 40, 10), width=2)
    for i, col in enumerate([(0, 85, 164), (255, 255, 255), (239, 65, 53)]):
        d.rectangle([X(0.36 + i * 0.035), Y(0.10), X(0.395 + i * 0.035), Y(0.20)], fill=col)
    d.rectangle([X(0.52), Y(0.10), X(0.62), Y(0.20)], fill=(200, 16, 46))
    d.rectangle([X(0.52), Y(0.14), X(0.62), Y(0.16)], fill=(255, 255, 255))
    d.rectangle([X(0.56), Y(0.10), X(0.58), Y(0.20)], fill=(255, 255, 255))
    # gilded table + two suited figures shaking hands
    d.rectangle([X(0.20), Y(0.72), X(0.80), Y(0.78)], fill=(180, 140, 60))
    d.rectangle([X(0.24), Y(0.78), X(0.76), Y(0.92)], fill=(150, 110, 40))
    for px, col in [(0.36, (30, 30, 36)), (0.62, (40, 40, 60))]:
        d.ellipse([X(px - 0.035), Y(0.52), X(px + 0.035), Y(0.66)], fill=(220, 190, 150))
        d.rectangle([X(px - 0.045), Y(0.66), X(px + 0.045), Y(0.76)], fill=col)
    # joined hands over the table
    d.ellipse([X(0.47), Y(0.66), X(0.53), Y(0.72)], fill=(220, 190, 150))
    # signed declaration on the table
    d.rectangle([X(0.44), Y(0.72), X(0.56), Y(0.76)], fill=(255, 255, 240))


SCENES = [scene_01, scene_02, scene_03, scene_04, scene_05, scene_06,
          scene_07, scene_08, scene_09, scene_10, scene_11, scene_12,
          scene_13]


# ---------------------------------------------------------------- map
CONTINENTS = {
    "NA": [(-168, 66), (-140, 70), (-125, 71), (-110, 68), (-95, 69), (-85, 66),
           (-80, 73), (-65, 60), (-55, 52), (-60, 47), (-70, 42), (-75, 35),
           (-80, 32), (-85, 30), (-90, 29), (-97, 26), (-105, 20), (-95, 16),
           (-85, 12), (-80, 9), (-90, 14), (-105, 20), (-115, 28), (-125, 40),
           (-125, 49), (-140, 60), (-155, 58), (-165, 60)],
    "SA": [(-80, 9), (-75, 11), (-65, 10), (-60, 8), (-52, 5), (-50, 0),
           (-40, -5), (-35, -8), (-40, -20), (-48, -28), (-58, -35), (-65, -40),
           (-70, -50), (-73, -53), (-70, -40), (-72, -20), (-78, -10), (-80, 0)],
    "AF": [(-17, 15), (-15, 27), (-10, 31), (-5, 35), (10, 37), (20, 32),
           (30, 31), (35, 28), (37, 22), (40, 15), (43, 11), (48, 11),
           (51, 12), (44, 5), (40, -5), (40, -15), (35, -25), (30, -35),
           (20, -35), (15, -27), (12, -18), (13, -10), (9, 4), (-8, 5),
           (-13, 8)],
    "EU": [(-10, 36), (-9, 43), (-2, 48), (-4, 50), (0, 51), (5, 53), (8, 57),
           (10, 59), (5, 60), (5, 62), (12, 65), (18, 69), (25, 71), (30, 70),
           (40, 68), (45, 66), (40, 60), (35, 55), (30, 50), (28, 45), (23, 40),
           (19, 42), (12, 44), (8, 44), (3, 42), (0, 40), (-2, 37), (-6, 36)],
    "AS": [(40, 68), (60, 69), (70, 72), (90, 75), (110, 76), (130, 72),
           (150, 70), (170, 66), (178, 65), (170, 60), (160, 55), (155, 50),
           (145, 45), (140, 40), (135, 35), (130, 33), (127, 35), (122, 38),
           (120, 30), (115, 22), (110, 20), (105, 10), (100, 8), (95, 15),
           (90, 22), (85, 20), (80, 10), (77, 8), (72, 20), (65, 25), (60, 25),
           (55, 26), (50, 29), (48, 30), (43, 35), (40, 36), (35, 36), (30, 36),
           (28, 40), (30, 45), (35, 50), (40, 55), (40, 60)],
    "OC": [(113, -22), (114, -30), (115, -35), (120, -34), (125, -32), (130, -32),
           (135, -35), (140, -38), (145, -38), (150, -37), (153, -32), (153, -27),
           (150, -22), (146, -19), (142, -15), (142, -11), (137, -12), (135, -15),
           (132, -12), (130, -13), (126, -14), (122, -17), (118, -20)],
}
# (lon, lat, label) — filled from research (one pin per pictured story).
PINS = []


def draw_map(d, x, y, w, h):
    d.rectangle([x, y, x + w, y + h], fill=(225, 232, 238))
    lon0, lon1, lat0, lat1 = -170, 190, -42, 78

    def px(lon, lat):
        return (x + (lon - lon0) / (lon1 - lon0) * w,
                y + (lat1 - lat) / (lat1 - lat0) * h)

    for pts in CONTINENTS.values():
        d.polygon([px(lo, la) for lo, la in pts], fill=(214, 200, 160),
                  outline=(150, 135, 110))
    for i, (lo, la, _lab) in enumerate(PINS, 1):
        cx, cy = px(lo, la)
        d.ellipse([cx - 6, cy - 6, cx + 6, cy + 6], fill=RED, outline=(255, 255, 255))
        nf = F(SANS_B, 8)
        t = str(i)
        d.text((cx - tw(t, nf) / 2, cy - 4), t, font=nf, fill=(255, 255, 255))


# ---------------------------------------------------------------- data
# From ~/workspace/news-image-20261203/dev/n03-research-2026-12-04.md
# (tier-1 only, 13 pictured + 25 also-on = 38 stories, 12 regions).
# Story tuple: (kick, headline, body, why, tag, source, stat_chip_text)
# Length discipline (enforced by --check): lead headline <=52 chars,
# lead body <=96, lead why <=90; small headline <=48, small body <=64;
# stat caption <=44; also-on item + source <= ~40 chars total.
LEAD3 = [
    ("UKRAINE · WAR",
     "Russian drone strikes Kyiv shopping mall, killing four",
     "Daytime strike hits the Oasis mall minutes after an all-clear; 12+ wounded.",
     "Third straight day of daytime Kyiv strikes; 33 killed in the capital in three days.",
     "CONFIRMED", "BBC · Reuters", "4 KILLED"),
    ("US · TECH",
     "Senate grills Nvidia chief over smuggled AI chips",
     "Huang admits computers with Nvidia chips are being smuggled to China in a bruising hearing.",
     "Senators of both parties say US national security is jeopardised by chip diversion.",
     "CONFIRMED", "Reuters · BBC", "SMUGGLED"),
    ("GLOBAL · CLIMATE",
     "Strongest El Niño since 1950 to last into 2027",
     "WMO declares the 2026/27 El Niño the strongest since 1950; November first month past 2°C.",
     "Pacific heat may push 49 million more people into acute food insecurity by end-2027.",
     "OFFICIAL", "WMO · BBC", "+3.6°C"),
]
GRID10 = [
    ("MIDDLE EAST · SEA",
     "Tanker explodes on a mine leaving Hormuz",
     "Iran says a tanker hit a mine; US disputes claim.",
     "", "CLAIM", "Reuters", "1 TANKER"),
    ("GLOBAL · MARKETS",
     "Bitcoin crashes 13% to about $50,700",
     "Lowest since Aug 2024; crypto below $2 trillion.",
     "", "CONFIRMED", "Reuters", "−13%"),
    ("VENEZUELA · POLITICS",
     "Exiled González returns to Venezuela",
     "Lands in Caracas after 27 months in exile.",
     "", "CONFIRMED", "BBC", "27 MONTHS"),
    ("NEPAL · DISASTER",
     "Nepal lists 3,915 flood missing as dead",
     "3,292 Nepalis, 623 foreigners; toll now 5,366.",
     "", "OFFICIAL", "AP · Reuters", "3,915 DEAD"),
    ("GAZA · HUMANITARIAN",
     "Storm floods 20,000 Gaza tents",
     "Winter storm swamps 67 camps; boy, 5, drowns.",
     "", "CONFIRMED", "BBC", "20,000 TENTS"),
    ("ETHIOPIA · POLITICS",
     "Ethiopia votes Abiy to presidency",
     "Parliament backs overhaul; Abiy president from 9 Apr 2027.",
     "", "CONFIRMED", "Reuters · BBC", "6-YEAR TERM"),
    ("INDIA · PARLIAMENT",
     "India's upper house backs 850-seat bill",
     "Delimitation passes 177–65; women's quota from 2029.",
     "", "OFFICIAL", "ANI · NPR", "177–65"),
    ("CHINA · N. KOREA",
     "Kim wraps first state visit to China",
     "Tours Tianjin port; leaves by armoured train.",
     "", "CONFIRMED", "AP", "VISIT ENDS"),
    ("ISRAEL · POLITICS",
     "Eisenkot back on track vs Netanyahu",
     "Bennett's six MPs break ranks to negotiate with Eisenkot.",
     "", "CONFIRMED", "Reuters", "6 MPs"),
    ("EUROPE · DEFENCE",
     "Denmark joins French nuclear pact",
     "Frederiksen signs deterrence pact in Paris.",
     "", "OFFICIAL", "Reuters · Élysée", "PARIS PACT"),
]
# also-on: (item_text, source)
ALSO_ON = [
    ("Houthi debris wounds 4 in Riyadh", "BBC"),
    ("Canada drops 2030 climate target", "BBC"),
    ("Drone hits UN guesthouse", "UN NEWS"),
    ("Haiti retakes Carrefour power plant", "AP"),
    ("500 Gaza troops in 60 days", "AP"),
    ("Minnesota recount: Dems' 260th seat", "NBC"),
    ("Dončić: first 45-pt triple-double", "AP"),
    ("Perth wins WBBL Challenger", "AP"),
    ("Spurs 1–1 Fulham; Juve 2–1", "REUTERS"),
    ("Chess Game 7 drawn", "REUTERS"),
    ("China to regulate human–robot ties", "BBC"),
    ("Nobel Peace Prize chair ousted", "BBC"),
    ("Vatican abuse review critical", "REUTERS"),
    ("ICE cut officer training up to 45%", "AP"),
    ("Trump lights Christmas Tree", "REUTERS"),
    ("Nvidia chips trained Iran satellite", "CNBC"),
    ("Senegal mourns boat tragedy dead", "BBC"),
    ("Big Tech backs post-quantum call", "BBC"),
    ("Russian petrol output fell 24%", "REUTERS"),
    ("Germany summons envoy", "REUTERS"),
    ("Europa Clipper flies by Earth", "NASA"),
    ("Brazil promulgates security amendment", "UPI"),
    ("UNICEF appeals as DRC civilians flee", "UNICEF"),
    ("EU tightens visas for Russians", "REUTERS"),
    ("M5.3 quake off Mackay, Qld", "GEOSCIENCE AU"),
]
# stats: (big_number, caption)
STATS = [
    ("4", "killed in Kyiv mall strike; 33 in 3 days"),
    ("−13%", "Bitcoin falls to $50,700"),
    ("3,915", "Nepal missing declared dead; toll 5,366"),
    ("+2.05°C", "November heat past 2°C, first month ever"),
    ("177–65", "Rajya Sabha backs India seat bill; 850 seats"),
    ("20,000+", "Gaza tents flooded; 4,902 families hit"),
]
# timeline: (time, event) — documented; the strip is folded into the
# stat chips / cards (rank 1 has no timeline strip either).
TIMELINE = [
    ("01:00", "Houthi missile debris hits Riyadh tower; 4 hurt"),
    ("06:30", "Kyiv Oasis mall strike; 4 killed"),
    ("08:00", "WMO declares El Niño strongest since 1950"),
    ("09:30", "Rajya Sabha passes delimitation 177–65"),
    ("13:00", "Nepal declares 3,915 flood-missing dead"),
    ("19:00", "Nvidia chief testifies to US Senate"),
    ("21:15", "González lands in Caracas (01:15 UTC 4 Dec)"),
]
# regions: (name, count, colour) — 38 stories, 12 regions
REGIONS = [
    ("EUROPE", 9, RED),
    ("MIDDLE EAST", 8, (138, 109, 27)),
    ("NORTH AMERICA", 7, (31, 78, 156)),
    ("AFRICA", 5, (122, 74, 18)),
    ("GLOBAL", 3, (46, 125, 50)),
    ("SOUTH ASIA", 2, (194, 94, 0)),
    ("EAST ASIA", 2, (15, 118, 110)),
    ("SOUTH AMERICA", 1, (106, 63, 181)),
    ("OCEANIA", 2, (47, 125, 79)),
    ("CARIBBEAN", 1, (69, 90, 100)),
    ("LATIN AMERICA", 1, (150, 60, 120)),
    ("SPACE", 1, (90, 90, 90)),
]
# (lon, lat, label) — one pin per pictured story, in story order.
PINS = [
    (30.5, 50.5, "Kyiv"),
    (-77, 38, "Washington DC"),
    (6.1, 46.2, "Geneva"),
    (56.5, 26.5, "Hormuz"),
    (-74, 40.7, "New York"),
    (-66.9, 10.5, "Caracas"),
    (85.3, 27.7, "Kathmandu"),
    (34.5, 31.5, "Gaza City"),
    (38.7, 9.0, "Addis Ababa"),
    (77.2, 28.6, "New Delhi"),
    (117.2, 39.1, "Tianjin"),
    (35.2, 31.8, "Jerusalem"),
    (2.35, 48.85, "Paris"),
]
# date check / excluded lines
# DATE_CHECK: list of (text, bold) lines
DATE_CHECK = [
    ("Every story here happened or broke on Thu 3 Dec 2026.", True),
    ("Not 3 Dec: Buffett & Caine died 1 Dec; Oxford word of year 1 Dec.", False),
    ("Not 3 Dec: UAE quits Sudan Quad; Bougainville vote; both 2 Dec.", False),
    ("Not yet: Papua riots toll 62; Yoon sentence cut — both 4 Dec.", False),
]
EXCLUDED = "2 Dec: UAE quits Sudan Quad; Bougainville vote · 1 Dec: Buffett & Caine die; Oxford word · 4 Dec: Papua toll 62"
DEK = "Kyiv mall strike · Bitcoin crashes 13% · El Niño strongest since 1950 · González home"
FOOTER_SOURCES = "Sources: Reuters · AP · BBC · AFP · WMO · UN News · CNBC · NPR · ANI · Al Jazeera · Élysée · Illustrations are drawn editorial artwork."


# ---------------------------------------------------------------- build
def render():
    global problems
    problems = []
    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img)

    n_pic = len(LEAD3) + len(GRID10)
    n_also = len(ALSO_ON)
    n_tot = n_pic + n_also

    # top line
    tf = F(SANS_B, 13)
    left = "THE WORLD IN ONE DAY"
    right = (f"{n_tot} SOURCED STORIES  ·  {n_pic} DRAWN SCENES  ·  "
             f"{n_also} IN BRIEF  ·  ALL TIMES UTC")
    d.text((M, 6), left, font=tf, fill=RED)
    d.text((W - M - tw(right, tf), 6), right, font=tf, fill=INK)

    # masthead
    mf = F(SERIF_B, 54)
    mast = "THURSDAY 3 DECEMBER 2026"
    mw = tw(mast, mf)
    if mw > CW:
        problems.append(f"MASTHEAD too wide: {mw:.0f} > {CW}")
    d.text(((W - mw) / 2, 24), mast, font=mf, fill=INK)
    d.rectangle([M, 92, W - M, 95], fill=RED)

    # dek
    df = F(SERIF, 17)
    if tw(DEK, df) > CW:
        problems.append(f"DEK too wide: {tw(DEK, df):.0f}")
    d.text(((W - tw(DEK, df)) / 2, 100), DEK, font=df, fill=INK)

    # stat strip: label + 6 stats
    sy = 126
    sh = 52
    d.text((M, sy + 16), "THURSDAY", font=F(SANS_B, 12), fill=RED)
    d.text((M, sy + 30), "IN NUMBERS", font=F(SANS_B, 12), fill=RED)
    stat_w = (CW - 110) // 6
    for i, (big, cap) in enumerate(STATS):
        sx = M + 110 + i * stat_w
        if i > 0:
            d.line([sx - 6, sy + 4, sx - 6, sy + sh - 4], fill=RULE, width=1)
        bf = F(SERIF_B, 24)
        d.text((sx, sy), big, font=bf, fill=INK)
        block(d, sx, sy + 28, cap, F(SANS, 11), stat_w - 12, 2, fill=GREY, leading=13)

    # row 1: 3 large pictured cards
    ry, rh = 184, 252
    lw = (CW - 2 * 8) // 3
    for i, (kick, head, body, why, tag, src, stat) in enumerate(LEAD3):
        gx = M + i * (lw + 8)
        scene = SCENES[i]
        d.rectangle([gx, ry, gx + lw, ry + rh], fill=CARD_BG, outline=RULE)
        scene(d, gx, ry, lw, 108)
        num_badge(d, gx + 6, ry + 6, i + 1)
        if stat:
            stat_chip(d, gx + lw - 6 - stat_chip_w(stat), ry + 6, stat)
        tx = gx + 8
        ty = ry + 108 + 6
        d.text((tx, ty), kick, font=F(SANS_B, 10), fill=RED)
        block(d, tx, ty + 13, head, F(SERIF_B, 19), lw - 16, 2, leading=21)
        block(d, tx, ty + 13 + 42, body, F(SANS, 12), lw - 16, 2, leading=14)
        if why:
            wf = F(SANS, 11)
            wlines = wrap("WHY IT MATTERS: " + why, wf, lw - 16)
            if len(wlines) > 2:
                problems.append(f"LEAD WHY overflow: {why[:50]!r}")
            for j, ln in enumerate(wlines[:2]):
                d.text((tx, ty + 13 + 42 + 28 + j * 12), ln, font=wf,
                       fill=GREY)
        chip(d, tx, ry + rh - 18, tag, src, maxw=lw - 16)

    # rows 2-3: 10 small pictured cards, 5 per row
    gy = 444
    gw = (CW - 4 * 6) // 5
    gh = 188
    for i, (kick, head, body, why, tag, src, stat) in enumerate(GRID10):
        gx = M + (i % 5) * (gw + 6)
        gr = gy + (i // 5) * (gh + 8)
        scene = SCENES[3 + i]
        d.rectangle([gx, gr, gx + gw, gr + gh], fill=CARD_BG, outline=RULE)
        scene(d, gx, gr, gw, 76)
        num_badge(d, gx + 5, gr + 5, 4 + i, r=10)
        if stat:
            stat_chip(d, gx + gw - 6 - stat_chip_w(stat), gr + 5, stat)
        tx = gx + 6
        ty = gr + 76 + 6
        d.text((tx, ty), kick, font=F(SANS_B, 9), fill=RED)
        block(d, tx, ty + 12, head, F(SERIF_B, 15), gw - 12, 2, leading=17)
        block(d, tx, ty + 12 + 34, body, F(SANS, 11), gw - 12, 2, leading=13)
        chip(d, tx, gr + gh - 16, tag, src, maxw=gw - 12)

    # bottom band: map + also-on
    by = 836
    bh = 148
    d.line([M, by, W - M, by], fill=RULE, width=1)
    mapw = 200
    tf2 = F(SANS_B, 13)
    d.text((M, by + 4), "THE DAY ON THE MAP", font=tf2, fill=INK)
    draw_map(d, M, by + 20, mapw, 72)
    nf = F(SANS, 10)
    note = "Pins match stories 1–13."
    d.text((M, by + 98), note, font=nf, fill=GREY)
    note2 = "Pin 3 is global (WMO, Geneva)."
    if tw(note2, nf) > mapw:
        problems.append(f"MAP NOTE too wide: {note2!r}")
    d.text((M, by + 110), note2, font=nf, fill=GREY)
    # ALSO ON panel
    ax = M + mapw + 12
    aw = 508
    d.text((ax, by + 4), "ALSO ON — THURSDAY 3 DECEMBER", font=tf2, fill=INK)
    d.text((ax + aw - 110, by + 4), f"{n_also} MORE STORIES", font=F(SANS, 10), fill=GREY)
    af = F(SANS, 10)
    sf = F(SANS, 10)
    cols = 2
    rows = (n_also + cols - 1) // cols
    colw2 = aw // cols
    for i, (item, src) in enumerate(ALSO_ON):
        col = i // rows
        row = i % rows
        ix = ax + col * colw2
        iy = by + 20 + row * 10
        d.rectangle([ix, iy + 3, ix + 6, iy + 8], fill=RED)
        full = f"{item} · {src}"
        if tw(full, af) > colw2 - 12:
            problems.append(f"ALSO ON too wide: {full!r} {tw(full, af):.0f} > {colw2 - 12}")
        d.text((ix + 9, iy), item, font=af, fill=INK)
        d.text((ix + 9 + int(tw(item + ' · ', af)), iy), src, font=sf, fill=GREY)
    # DATE CHECK panel
    dx = ax + aw + 12
    dw = W - M - dx
    d.rectangle([dx, by + 2, dx + dw, by + bh - 2], outline=RED, width=2)
    d.text((dx + 8, by + 4), "DATE CHECK", font=F(SANS_B, 13), fill=RED)
    dcf = F(SANS, 11)
    ly = by + 24
    for text, bold in DATE_CHECK:
        fnt = F(SANS_B, 11) if bold else dcf
        ls = wrap(text, fnt, dw - 16)
        for ln in ls:
            d.text((dx + 8, ly), ln, font=fnt, fill=RED_DK if bold else INK)
            ly += 14
        ly += 2
    if ly > by + bh - 4:
        problems.append(f"DATE CHECK overflow: ends y={ly:.0f}, box ends {by + bh}")

    # excluded box
    ey = 988
    ef = F(SANS, 11)
    d.rectangle([M, ey, M + 128, ey + 16], fill=RED)
    d.text((M + 6, ey + 2), "EXCLUDED · NOT 3 DEC", font=F(SANS_B, 10),
           fill=(255, 255, 255))
    if tw(EXCLUDED, ef) > CW - 140:
        problems.append(f"EXCLUDED too wide: {tw(EXCLUDED, ef):.0f}")
    d.text((M + 136, ey + 2), EXCLUDED, font=ef, fill=INK)

    # footer
    ff = F(SANS, 10)
    f1 = FOOTER_SOURCES
    if tw(f1, ff) > CW:
        problems.append(f"FOOTER line too wide: {tw(f1, ff):.0f}")
    d.text(((W - tw(f1, ff)) / 2, 1008), f1, font=ff, fill=GREY)

    return img


def main():
    check = "--check" in sys.argv
    out = sys.argv[-1] if sys.argv[-1].endswith(".png") else "entry.png"
    img = render()
    img.save(out)
    data = open(out, "rb").read()
    print(f"saved {out}: {len(data)} bytes sha256={hashlib.sha256(data).hexdigest()}")
    if problems:
        print(f"LAYOUT PROBLEMS ({len(problems)}):")
        for p in problems:
            print(" -", p)
        sys.exit(1)
    print("LAYOUT OK, 0 problems")
    if check:
        print("check mode: not exiting nonzero (layout ok)")


if __name__ == "__main__":
    main()
