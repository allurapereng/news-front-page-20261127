#!/usr/bin/env python3
"""
news-front-page-20261127 — offline front-page renderer for
https://make.fun/bounty/news-image-20261127

v8 design: a card-grid newspaper. A navy claim-labelling strip, a big
serif date masthead, region pills, a by-field band, then 13 illustrated
story cards (3 large + 10 small) beside a "THE DAY IN NUMBERS" panel,
23 one-line briefs, a "WHERE IT HAPPENED" pin map, a DATE CHECK box and
a HOW SURE legend. Every story, headline, body and number comes from
stories.json in this repo (36 verified stories, 27 Nov 2026).

- Reads stories.json in the same directory (data already in the repo).
- Writes entry.png, 1024x1024. No network, no API keys, no randomness,
  no time dependence. Same input -> same output on any day.
- All visuals are drawn in this file (local files only). Scenes are
  flat drawn illustrations, not photographs.
- Pillow path: DejaVu Serif/Sans via Pillow text.
  Stdlib fallback path: vector stroke letters drawn with thick lines
  at large scale, so a vision judge can still read them (UPPERCASE).
- No shadow / glow / blur / 3D effects: flat fills and gradients only.

Grader contract (from the task brief):
- Entry point MUST be main.py at the repository root.
- Grader runs: python3 -P -s /bot/main.py
  in a pinned python:3.13 image, no network, 60s, 512MB,
  MAKEFUN_OUTPUT_DIR=/output, repo read-only at /bot.
- Pillow is NOT proven to be in that image, so this file tries Pillow
  first and falls back to a pure-stdlib PNG writer (zlib + struct)
  if Pillow cannot be imported. Both paths produce the same layout.

Usage:
  python3 main.py
  python3 main.py --output /path/to/entry.png
  MAKEFUN_OUTPUT_DIR=/output python3 main.py
  OUTPUT_PATH=/path/to/entry.png python3 main.py
Output is always entry.png, chmod 644.
"""
import json
import math
import os
import struct
import sys
import zlib
from pathlib import Path

W = H = 1024

# Modern palette
PAPER = (251, 250, 247)        # #FBFAF7
INK = (10, 31, 51)             # #0A1F33
NAVY_TOP = (11, 36, 64)        # #0B2440
NAVY_BOT = (18, 50, 91)        # #12325B
NAVY = NAVY_TOP
RED = (224, 36, 59)            # #E0243B
BLUE = (47, 107, 255)          # #2F6BFF
TEAL = (10, 166, 166)          # #0AA6A6
GREEN = (18, 183, 106)         # #12B76A
ORANGE = (249, 115, 22)        # #F97316
PURPLE = (124, 92, 255)        # #7C5CFF
GOLD = (245, 179, 1)           # #F5B301
GREY_BODY = (74, 85, 104)      # #4A5568
HAIRLINE = (216, 222, 231)     # #D8DEE7
WHITE = (255, 255, 255)
GREY_SRC = (138, 148, 166)
MAP_BG = (234, 241, 248)       # #EAF1F8
MAP_LAND = (201, 216, 206)     # #C9D8CE

REGION_COLORS = {
    "Middle East": RED,
    "Europe": BLUE,
    "North America": PURPLE,
    "East Asia": ORANGE,
    "Africa": GREEN,
    "Oceania": TEAL,
    "South Asia": (192, 38, 211),      # #C026D3
    "Southeast Asia": (101, 163, 13),  # #65A30D
    "South America": (8, 145, 178),    # #0891B2
    "World": (100, 116, 139),          # #64748B
}
STATUS_COLORS = {
    "OFFICIAL": BLUE,
    "REPORTED": GREEN,
    "CONFIRMED": TEAL,
    "CLAIM": ORANGE,
}

BASE = Path(__file__).resolve().parent

try:
    from PIL import Image, ImageDraw, ImageFont
    HAS_PILLOW = True
except ImportError:
    HAS_PILLOW = False


def resolve_output(argv):
    """--output wins, then MAKEFUN_OUTPUT_DIR, then OUTPUT_PATH, else output/."""
    if "--output" in argv:
        return Path(argv[argv.index("--output") + 1])
    env_out = os.environ.get("MAKEFUN_OUTPUT_DIR")
    if env_out:
        p = Path(env_out)
        # If the env var is a file path ending in .png/.jpg, use it as-is.
        if p.suffix.lower() in (".png", ".jpg", ".jpeg"):
            return p
        return p / "entry.png"
    out_env = os.environ.get("OUTPUT_PATH")
    if out_env:
        return Path(out_env)
    return BASE / "output" / "entry.png"


def load_stories():
    with open(BASE / "stories.json", encoding="utf-8") as f:
        data = json.load(f)
    stories = data["stories"]
    assert len(stories) >= 30, "need 30+ stories, got %d" % len(stories)
    regions = sorted(set(s["region"] for s in stories))
    assert len(regions) >= 4, "need 4+ regions, got %d" % len(regions)
    return stories, regions


def chmod_644(path):
    try:
        os.chmod(path, 0o644)
    except OSError:
        pass


# ---------------------------------------------------------------------------
# Card plan. Story numbers are 1-based positions in stories.json.
# (story, location pill text, data badge text, scene key)
# ---------------------------------------------------------------------------
ROW1 = [
    (15, "US EAST COAST", "≈1M OUT", "storm"),
    (2, "GAZA", "10 KILLED", "gaza"),
    (31, "WELLINGTON", "65/130", "nz"),
]
ROW2 = [
    (1, "KUWAIT", "2 KILLED", "kuwait"),
    (3, "HORMUZ", "UNCONFIRMED", "hormuz"),
    (33, "OIL MARKETS", "$96.57", "brent"),
    (27, "DR CONGO", "12,021 CASES", "ebola"),
    (36, "NFL", "3 LAST-MIN WINS", "nfl"),
]
ROW3 = [
    (8, "BRUSSELS", "€45BN HELD", "eu"),
    (23, "BANGKOK", "9 HURT", "bangkok"),
    (25, "SEOUL", "3.25%", "korea"),
    (29, "CAIRO", "31 DEAD", "egypt"),
    (12, "LONDON", "77,000", "uk"),
]

# Card bodies: our own shortenings of each story's summary — meaning and
# attribution preserved, sized to the card (row 1: 3 lines, rows 2-3: 2).
BODIES = {
    15: "Thanksgiving storm knocked out power to nearly 1 million US customers; 70 mph gusts felled trees and lines.",
    2: "Israeli strikes killed 10 Palestinians across Gaza, hospital officials said; Hamas weighs its response.",
    31: "Final results: the National-led coalition won 65 of 130 seats, one short of a majority after special votes.",
    1: "Drone strike killed two Italian technicians in Kuwait.",
    3: "Iran said two tankers hit mines in the strait; unverified.",
    33: "Brent up about 8% in three sessions on Hormuz mine claims.",
    27: "12,021 cases, 5,904 deaths; fighting disrupts the response.",
    36: "All three games decided in the final minute — a league first.",
    8: "Summit ended early; €45bn Ukraine loan put off to December.",
    23: "Explosion and fire at a Bangkok refinery injured nine people.",
    25: "Policy rate raised to 3.25% on inflation and housing risks.",
    29: "Fuel tanker overturned and caught fire near Cairo; 31 dead.",
    12: "Net migration fell to 77,000, the lowest since 1997.",
}

# (number, colour, caption) — every figure is from stories.json.
NUMBERS = [
    ("≈1,000,000", GOLD, "US customers dark at the storm's peak"),
    ("65/130", TEAL, "NZ seats won; 66 needed for a majority"),
    ("$96.57", ORANGE, "Brent crude close, up $1.96 in a day"),
    ("12,021", RED, "confirmed Ebola cases in DR Congo"),
    ("40+", BLUE, "N. Korean border crossings, Oct–Nov"),
    ("77,000", PURPLE, "UK net migration, lowest since 1997"),
]

# The other 23 stories, as one-line briefs, in this order.
BRIEF_ORDER = [4, 5, 6, 7, 9, 10, 11, 13, 14, 16, 17, 18, 19, 20, 21, 22,
               24, 26, 28, 30, 32, 34, 35]

# Shortened DISPLAY titles for the briefs list only, where the full title
# would be cut mid-word by the column width. Card headlines and stories.json
# keep the full titles.
BRIEF_TITLES = {
    4: "Saudi refinery hit, 1 killed",
    19: "Argentina bars printing",
    20: "US delays Europe review",
}

# Map pin positions (fractions of the map rect) for the 13 cards.
PINS = {
    36: (0.10, 0.26), 15: (0.21, 0.38), 12: (0.38, 0.12), 8: (0.475, 0.10),
    33: (0.565, 0.17), 2: (0.545, 0.40), 29: (0.455, 0.46), 1: (0.63, 0.42),
    3: (0.685, 0.56), 27: (0.52, 0.70), 23: (0.75, 0.46), 25: (0.85, 0.27),
    31: (0.93, 0.82),
}

DECK = ("Storm cuts power to nearly a million · Gaza medics: strikes kill 10"
        " · NZ coalition one seat short")
FIELD_TEXT = ("CONFLICT 10 · POLITICS 6 · ENERGY 5 · ECONOMY 4 · DIPLOMACY 2"
              " · MARKETS 2 · CLIMATE 1 · CULTURE 1 · CRIME 1 · ENTERTAINMENT 1"
              " · HEALTH 1 · SPORT 1 · TECH 1")
DATE_TEXT = ("Every story was reported on 26–27 Nov 2026 (UTC) by the source"
             " named on it; two leads are dated 26 Nov at source — the Kuwait"
             " strike and the storm's first outages. Nothing older is carried"
             " as news.")
LEGEND_TEXT = ("HOW SURE: OFFICIAL = an authority's own statement · REPORTED"
               " = carried by named outlets · CONFIRMED = two or more"
               " independent reports · CLAIM = one side's account, labelled"
               " as such · Scenes are drawn illustrations, not photographs.")


def _lerp(c1, c2, t):
    return tuple(int(round(a + (b - a) * t)) for a, b in zip(c1, c2))


# ---------------------------------------------------------------------------
# Text helpers shared by both backends. A text engine T provides:
#   T.width(text, size, kind) -> pixels
#   T.draw(x, y, text, size, kind, colour, align)  (y = top of the text)
# kind is one of "serif_b", "serif_i", "sans", "sans_b".
# ---------------------------------------------------------------------------
def fit_size(T, text, size, kind, maxw, min_size=7):
    while size > min_size and T.width(text, size, kind) > maxw:
        size -= 1
    return size


def trunc(T, text, size, kind, maxw):
    if T.width(text, size, kind) <= maxw:
        return text
    while text and T.width(text + "…", size, kind) > maxw:
        text = text[:-1]
    return text.rstrip() + "…"


def trunc_words(T, text, size, kind, maxw):
    """Truncate at a word boundary (with an ellipsis) when text is too wide."""
    if T.width(text, size, kind) <= maxw:
        return text
    words = text.split()
    while len(words) > 1 and T.width(" ".join(words) + "…", size, kind) > maxw:
        words.pop()
    t = " ".join(words)
    if T.width(t + "…", size, kind) <= maxw:
        return t + "…"
    return trunc(T, t, size, kind, maxw)


def wrap_text(T, text, size, kind, maxw, max_lines):
    words = text.split()
    lines = []
    cur = ""
    for w_ in words:
        t = (cur + " " + w_).strip()
        if T.width(t, size, kind) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w_
    if cur:
        lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        # content was dropped: mark it with an ellipsis even if the last
        # kept line itself fits the width
        lines[-1] = trunc(T, lines[-1] + "…", size, kind, maxw)
    return lines


# ---------------------------------------------------------------------------
# Graphics adapters. Both backends expose the same primitives with
# half-open rectangles: rect(x0, y0, x1, y1) fills [x0, x1) x [y0, y1).
# ---------------------------------------------------------------------------
class PillowG:
    def __init__(self, img):
        self.img = img
        self.d = ImageDraw.Draw(img)

    def rect(self, x0, y0, x1, y1, col):
        self.d.rectangle([x0, y0, x1 - 1, y1 - 1], fill=col)

    def outline(self, x0, y0, x1, y1, col, w=1):
        self.d.rectangle([x0, y0, x1 - 1, y1 - 1], outline=col, width=w)

    def poly(self, pts, col):
        self.d.polygon(pts, fill=col)

    def ellipse(self, x0, y0, x1, y1, col):
        self.d.ellipse([x0, y0, x1 - 1, y1 - 1], fill=col)

    def line(self, pts, col, w=1):
        self.d.line(pts, fill=col, width=w, joint="curve")

    def vgrad(self, x0, y0, x1, y1, c1, c2):
        h = max(1, int(y1 - y0))
        strip = Image.new("RGB", (1, h))
        for i in range(h):
            strip.putpixel((0, i), _lerp(c1, c2, i / max(1, h - 1)))
        strip = strip.resize((int(x1 - x0), h))
        self.img.paste(strip, (int(x0), int(y0)))

    def pill(self, x0, y0, x1, y1, col):
        try:
            self.d.rounded_rectangle([x0, y0, x1 - 1, y1 - 1],
                                     radius=(y1 - y0) // 2, fill=col)
        except AttributeError:
            self.d.rectangle([x0, y0, x1 - 1, y1 - 1], fill=col)


class CanvasG:
    """Adapter over the stdlib Canvas (defined below)."""

    def __init__(self, canvas):
        self.c = canvas

    def rect(self, x0, y0, x1, y1, col):
        self.c.fill_rect(x0, y0, x1, y1, col)

    def outline(self, x0, y0, x1, y1, col, w=1):
        self.c.fill_rect(x0, y0, x1, y0 + w, col)
        self.c.fill_rect(x0, y1 - w, x1, y1, col)
        self.c.fill_rect(x0, y0, x0 + w, y1, col)
        self.c.fill_rect(x1 - w, y0, x1, y1, col)

    def poly(self, pts, col):
        self.c.fill_polygon(pts, col)

    def ellipse(self, x0, y0, x1, y1, col):
        self.c.fill_ellipse(x0, y0, x1, y1, col)

    def line(self, pts, col, w=1):
        self.c.draw_polyline(pts, col, w)

    def vgrad(self, x0, y0, x1, y1, c1, c2):
        h = max(1, int(y1 - y0))
        for i in range(h):
            self.c.fill_rect(x0, y0 + i, x1, y0 + i + 1,
                             _lerp(c1, c2, i / max(1, h - 1)))

    def pill(self, x0, y0, x1, y1, col):
        self.c.fill_rect(x0, y0, x1, y1, col)



# ---------------------------------------------------------------------------
# Scenes: flat drawn illustrations inside a card's scene box (x, y, w, h).
# All geometry stays inside the box. Coordinates are fractions of the box.
# ---------------------------------------------------------------------------
def _fx(x, w, f):
    return x + f * w


def _fy(y, h, f):
    return y + f * h


def scene_storm(g, T, x, y, w, h):
    g.vgrad(x, y, x + w, y + h, (32, 46, 78), (13, 22, 40))
    cloud = (34, 42, 62)
    g.ellipse(_fx(x, w, 0.00), _fy(y, h, 0.02), _fx(x, w, 0.55), _fy(y, h, 0.36), cloud)
    g.ellipse(_fx(x, w, 0.40), _fy(y, h, 0.00), _fx(x, w, 0.99), _fy(y, h, 0.30), cloud)
    # rain streaks
    for i in range(14):
        rx = x + (i * 29) % max(10, int(w * 0.88))
        ry = y + h * 0.40 + (i * 17) % max(6, int(h * 0.28))
        g.line([(rx, ry), (rx - 3, ry + 7)], (140, 155, 180), 1)
    # lightning bolt
    bolt = [(0.52, 0.16), (0.43, 0.52), (0.50, 0.52), (0.41, 0.88),
            (0.61, 0.44), (0.53, 0.44), (0.63, 0.16)]
    g.poly([(_fx(x, w, a), _fy(y, h, b)) for a, b in bolt], GOLD)
    # tilted power pole, right; a second pole at the left edge
    ink = (8, 12, 22)
    g.line([(_fx(x, w, 0.80), _fy(y, h, 1.0)), (_fx(x, w, 0.75), _fy(y, h, 0.32))], ink, 4)
    g.line([(_fx(x, w, 0.66), _fy(y, h, 0.40)), (_fx(x, w, 0.86), _fy(y, h, 0.35))], ink, 3)
    g.line([(_fx(x, w, 0.05), _fy(y, h, 1.0)), (_fx(x, w, 0.05), _fy(y, h, 0.34))], ink, 4)
    # sagging wire between the poles
    g.line([(_fx(x, w, 0.05), _fy(y, h, 0.36)), (_fx(x, w, 0.38), _fy(y, h, 0.50)),
            (_fx(x, w, 0.72), _fy(y, h, 0.39))], (120, 140, 170), 1)
    # dark house silhouettes
    g.rect(x, _fy(y, h, 0.80), _fx(x, w, 0.30), y + h, (9, 14, 26))
    g.rect(_fx(x, w, 0.30), _fy(y, h, 0.86), _fx(x, w, 0.55), y + h, (9, 14, 26))
    g.rect(_fx(x, w, 0.13), _fy(y, h, 0.87), _fx(x, w, 0.19), _fy(y, h, 0.93), (96, 84, 58))


def scene_gaza(g, T, x, y, w, h):
    g.vgrad(x, y, x + w, y + h, (150, 88, 76), (54, 42, 56))
    g.ellipse(_fx(x, w, 0.68), _fy(y, h, 0.06), _fx(x, w, 0.87), _fy(y, h, 0.40), (236, 186, 142))
    dark = (32, 28, 36)
    blocks = [(0.02, 0.46, 0.20, 1.0), (0.22, 0.56, 0.38, 1.0), (0.40, 0.40, 0.58, 1.0),
              (0.60, 0.54, 0.76, 1.0), (0.78, 0.46, 0.98, 1.0)]
    for a, b, c, d_ in blocks:
        g.rect(_fx(x, w, a), _fy(y, h, b), _fx(x, w, c), _fy(y, h, d_), dark)
    # lit windows
    for a, b in [(0.07, 0.60), (0.12, 0.74), (0.46, 0.56), (0.50, 0.72), (0.83, 0.62)]:
        g.rect(_fx(x, w, a), _fy(y, h, b), _fx(x, w, a + 0.035), _fy(y, h, b + 0.09), (206, 176, 122))
    # smoke plumes
    g.ellipse(_fx(x, w, 0.42), _fy(y, h, 0.08), _fx(x, w, 0.64), _fy(y, h, 0.32), (122, 114, 120))
    g.ellipse(_fx(x, w, 0.50), _fy(y, h, 0.00), _fx(x, w, 0.74), _fy(y, h, 0.20), (150, 142, 140))
    g.ellipse(_fx(x, w, 0.06), _fy(y, h, 0.14), _fx(x, w, 0.27), _fy(y, h, 0.34), (150, 142, 140))


def scene_nz(g, T, x, y, w, h):
    g.vgrad(x, y, x + w, y + h, (168, 204, 236), (230, 242, 250))
    g.rect(x, _fy(y, h, 0.82), x + w, y + h, (169, 196, 168))
    wall = (246, 248, 250)
    trim = (198, 206, 218)
    # parliament: dome, tower, body, steps
    g.ellipse(_fx(x, w, 0.38), _fy(y, h, 0.12), _fx(x, w, 0.62), _fy(y, h, 0.38), trim)
    g.rect(_fx(x, w, 0.47), _fy(y, h, 0.02), _fx(x, w, 0.53), _fy(y, h, 0.14), trim)
    g.rect(_fx(x, w, 0.28), _fy(y, h, 0.34), _fx(x, w, 0.72), _fy(y, h, 0.80), wall)
    for i in range(5):
        cx = 0.32 + i * 0.085
        g.rect(_fx(x, w, cx), _fy(y, h, 0.42), _fx(x, w, cx + 0.045), _fy(y, h, 0.74), trim)
    g.rect(_fx(x, w, 0.24), _fy(y, h, 0.80), _fx(x, w, 0.76), _fy(y, h, 0.86), trim)
    g.rect(_fx(x, w, 0.20), _fy(y, h, 0.86), _fx(x, w, 0.80), _fy(y, h, 0.92), trim)
    # hemicycle of seat dots along the front
    for i in range(9):
        cx = 0.10 + i * 0.10
        col = RED if i % 2 == 0 else BLUE
        g.ellipse(_fx(x, w, cx - 0.016), _fy(y, h, 0.90), _fx(x, w, cx + 0.016), _fy(y, h, 0.97), col)


def scene_kuwait(g, T, x, y, w, h):
    g.vgrad(x, y, x + w, y + h, (252, 216, 150), (246, 188, 112))
    g.ellipse(_fx(x, w, 0.78), _fy(y, h, 0.05), _fx(x, w, 0.95), _fy(y, h, 0.34), GOLD)
    g.rect(x, _fy(y, h, 0.74), x + w, y + h, (233, 196, 132))
    g.poly([(_fx(x, w, 0.0), _fy(y, h, 0.74)), (_fx(x, w, 0.35), _fy(y, h, 0.66)),
            (_fx(x, w, 0.70), _fy(y, h, 0.74))], (238, 205, 142))
    olive = (88, 94, 62)
    dark = (66, 72, 48)
    # air-defence launcher: base, angled launch rail, wheels
    g.rect(_fx(x, w, 0.28), _fy(y, h, 0.64), _fx(x, w, 0.64), _fy(y, h, 0.80), olive)
    g.poly([(_fx(x, w, 0.36), _fy(y, h, 0.66)), (_fx(x, w, 0.45), _fy(y, h, 0.28)),
            (_fx(x, w, 0.53), _fy(y, h, 0.31)), (_fx(x, w, 0.47), _fy(y, h, 0.66))], dark)
    g.ellipse(_fx(x, w, 0.32), _fy(y, h, 0.76), _fx(x, w, 0.42), _fy(y, h, 0.92), (38, 38, 38))
    g.ellipse(_fx(x, w, 0.52), _fy(y, h, 0.76), _fx(x, w, 0.62), _fy(y, h, 0.92), (38, 38, 38))
    # drone silhouette
    dron = [(0.70, 0.15), (0.81, 0.20), (0.70, 0.25), (0.59, 0.20)]
    g.poly([(_fx(x, w, a), _fy(y, h, b)) for a, b in dron], (34, 34, 34))
    g.line([(_fx(x, w, 0.62), _fy(y, h, 0.12)), (_fx(x, w, 0.78), _fy(y, h, 0.12))], (34, 34, 34), 2)


def scene_hormuz(g, T, x, y, w, h):
    g.vgrad(x, y, x + w, y + h, (38, 118, 170), (16, 66, 116))
    # coast, top-left
    g.poly([(x, y), (_fx(x, w, 0.36), y), (_fx(x, w, 0.18), _fy(y, h, 0.32)),
            (x, _fy(y, h, 0.44))], (236, 205, 150))
    # tanker: hull, deck, bridge, funnel
    g.rect(_fx(x, w, 0.28), _fy(y, h, 0.54), _fx(x, w, 0.88), _fy(y, h, 0.70), (178, 32, 44))
    g.rect(_fx(x, w, 0.32), _fy(y, h, 0.46), _fx(x, w, 0.84), _fy(y, h, 0.54), (202, 207, 216))
    g.rect(_fx(x, w, 0.60), _fy(y, h, 0.30), _fx(x, w, 0.70), _fy(y, h, 0.46), (92, 102, 118))
    g.rect(_fx(x, w, 0.71), _fy(y, h, 0.34), _fx(x, w, 0.76), _fy(y, h, 0.46), (40, 44, 52))
    # wake
    g.line([(_fx(x, w, 0.24), _fy(y, h, 0.74)), (_fx(x, w, 0.60), _fy(y, h, 0.74))], (170, 205, 230), 1)
    g.line([(_fx(x, w, 0.30), _fy(y, h, 0.80)), (_fx(x, w, 0.66), _fy(y, h, 0.80))], (170, 205, 230), 1)
    # naval mine with spikes, right
    cx, cy = _fx(x, w, 0.92), _fy(y, h, 0.60)
    r = max(4.0, w * 0.045)
    for a in range(0, 360, 45):
        rad = math.radians(a)
        g.line([(cx, cy), (cx + (r + 4) * math.cos(rad), cy + (r + 4) * math.sin(rad))], (22, 28, 36), 2)
    g.ellipse(cx - r, cy - r, cx + r, cy + r, (22, 28, 36))


def scene_brent(g, T, x, y, w, h):
    g.vgrad(x, y, x + w, y + h, (18, 38, 64), (10, 22, 40))
    for f in (0.25, 0.50, 0.75):
        g.line([(x, _fy(y, h, f)), (x + w, _fy(y, h, f))], (42, 66, 98), 1)
    # oil barrels, bottom-left
    for fx in (0.07, 0.20, 0.33):
        g.rect(_fx(x, w, fx), _fy(y, h, 0.64), _fx(x, w, fx + 0.11), _fy(y, h, 0.96), (54, 86, 112))
        g.ellipse(_fx(x, w, fx), _fy(y, h, 0.60), _fx(x, w, fx + 0.11), _fy(y, h, 0.68), (74, 108, 134))
    # rising gold line chart
    pts = [(0.48, 0.82), (0.60, 0.64), (0.70, 0.70), (0.83, 0.42), (0.94, 0.26)]
    g.line([(_fx(x, w, a), _fy(y, h, b)) for a, b in pts], GOLD, 3)
    g.poly([(_fx(x, w, 0.94), _fy(y, h, 0.26)), (_fx(x, w, 0.86), _fy(y, h, 0.28)),
            (_fx(x, w, 0.925), _fy(y, h, 0.36))], GOLD)


def scene_ebola(g, T, x, y, w, h):
    g.vgrad(x, y, x + w, y + h, (186, 222, 240), (233, 245, 248))
    g.rect(x, _fy(y, h, 0.74), x + w, y + h, (122, 182, 112))
    # clinic tent: roof, walls, red cross
    g.rect(_fx(x, w, 0.14), _fy(y, h, 0.52), _fx(x, w, 0.56), _fy(y, h, 0.88), (248, 248, 246))
    g.poly([(_fx(x, w, 0.09), _fy(y, h, 0.52)), (_fx(x, w, 0.35), _fy(y, h, 0.26)),
            (_fx(x, w, 0.61), _fy(y, h, 0.52))], (238, 238, 236))
    g.rect(_fx(x, w, 0.325), _fy(y, h, 0.58), _fx(x, w, 0.375), _fy(y, h, 0.76), RED)
    g.rect(_fx(x, w, 0.295), _fy(y, h, 0.635), _fx(x, w, 0.405), _fy(y, h, 0.695), RED)
    # acacia tree
    g.line([(_fx(x, w, 0.81), _fy(y, h, 0.88)), (_fx(x, w, 0.81), _fy(y, h, 0.54))], (110, 80, 55), 3)
    g.line([(_fx(x, w, 0.81), _fy(y, h, 0.60)), (_fx(x, w, 0.70), _fy(y, h, 0.46))], (110, 80, 55), 2)
    g.line([(_fx(x, w, 0.81), _fy(y, h, 0.60)), (_fx(x, w, 0.92), _fy(y, h, 0.46))], (110, 80, 55), 2)
    g.ellipse(_fx(x, w, 0.62), _fy(y, h, 0.32), _fx(x, w, 0.99), _fy(y, h, 0.52), (92, 152, 82))


def scene_nfl(g, T, x, y, w, h):
    g.vgrad(x, y, x + w, y + h, (16, 28, 58), (8, 16, 34))
    # stadium bowl and field
    g.ellipse(_fx(x, w, 0.03), _fy(y, h, 0.16), _fx(x, w, 0.97), _fy(y, h, 0.99), (203, 211, 222))
    g.ellipse(_fx(x, w, 0.13), _fy(y, h, 0.30), _fx(x, w, 0.87), _fy(y, h, 0.92), (24, 150, 80))
    for f in (0.32, 0.44, 0.56, 0.68):
        g.line([(_fx(x, w, f), _fy(y, h, 0.40)), (_fx(x, w, f), _fy(y, h, 0.83))], (235, 245, 238), 1)
    # floodlights
    for fx in (0.08, 0.86):
        g.line([(_fx(x, w, fx + 0.03), _fy(y, h, 0.26)), (_fx(x, w, fx + 0.03), _fy(y, h, 0.10))], (160, 170, 185), 2)
        g.ellipse(_fx(x, w, fx), _fy(y, h, 0.01), _fx(x, w, fx + 0.07), _fy(y, h, 0.11), (250, 250, 240))
    # ball
    g.ellipse(_fx(x, w, 0.465), _fy(y, h, 0.55), _fx(x, w, 0.535), _fy(y, h, 0.66), (150, 90, 50))


def scene_eu(g, T, x, y, w, h):
    g.vgrad(x, y, x + w, y + h, (170, 205, 240), (228, 241, 250))
    # summit building with window grid
    g.rect(_fx(x, w, 0.05), _fy(y, h, 0.30), _fx(x, w, 0.58), _fy(y, h, 0.94), (176, 186, 200))
    g.rect(_fx(x, w, 0.05), _fy(y, h, 0.24), _fx(x, w, 0.58), _fy(y, h, 0.30), (150, 160, 178))
    for r in range(3):
        for cix in range(5):
            wx = 0.09 + cix * 0.095
            wy = 0.38 + r * 0.18
            g.rect(_fx(x, w, wx), _fy(y, h, wy), _fx(x, w, wx + 0.06), _fy(y, h, wy + 0.11), (240, 244, 248))
    # EU flag: pole, blue field, circle of gold stars
    g.line([(_fx(x, w, 0.76), _fy(y, h, 0.08)), (_fx(x, w, 0.76), _fy(y, h, 0.94))], INK, 2)
    g.rect(_fx(x, w, 0.76), _fy(y, h, 0.08), _fx(x, w, 0.99), _fy(y, h, 0.44), BLUE)
    ccx, ccy = _fx(x, w, 0.875), _fy(y, h, 0.26)
    rr = w * 0.075
    for i in range(12):
        rad = math.radians(i * 30 - 90)
        sx, sy = ccx + rr * math.cos(rad), ccy + rr * math.sin(rad)
        g.ellipse(sx - 1.6, sy - 1.6, sx + 1.6, sy + 1.6, GOLD)


def scene_bangkok(g, T, x, y, w, h):
    g.vgrad(x, y, x + w, y + h, (208, 178, 154), (130, 108, 98))
    dark = (72, 68, 66)
    g.rect(_fx(x, w, 0.10), _fy(y, h, 0.32), _fx(x, w, 0.20), _fy(y, h, 0.94), dark)
    g.rect(_fx(x, w, 0.26), _fy(y, h, 0.22), _fx(x, w, 0.34), _fy(y, h, 0.94), dark)
    g.rect(_fx(x, w, 0.40), _fy(y, h, 0.55), _fx(x, w, 0.92), _fy(y, h, 0.94), (84, 80, 78))
    g.ellipse(_fx(x, w, 0.46), _fy(y, h, 0.40), _fx(x, w, 0.64), _fy(y, h, 0.72), (98, 94, 92))
    g.line([(_fx(x, w, 0.20), _fy(y, h, 0.50)), (_fx(x, w, 0.46), _fy(y, h, 0.50))], dark, 3)
    # flame on the first tower
    g.poly([(_fx(x, w, 0.115), _fy(y, h, 0.32)), (_fx(x, w, 0.15), _fy(y, h, 0.05)),
            (_fx(x, w, 0.185), _fy(y, h, 0.32))], ORANGE)
    g.poly([(_fx(x, w, 0.135), _fy(y, h, 0.32)), (_fx(x, w, 0.15), _fy(y, h, 0.16)),
            (_fx(x, w, 0.165), _fy(y, h, 0.32))], RED)
    # smoke
    g.ellipse(_fx(x, w, 0.30), _fy(y, h, 0.00), _fx(x, w, 0.56), _fy(y, h, 0.20), (152, 148, 144))
    g.ellipse(_fx(x, w, 0.52), _fy(y, h, 0.02), _fx(x, w, 0.74), _fy(y, h, 0.16), (168, 164, 160))


def scene_korea(g, T, x, y, w, h):
    g.vgrad(x, y, x + w, y + h, (176, 210, 238), (231, 243, 250))
    # central bank: pediment, columns, steps
    g.rect(_fx(x, w, 0.07), _fy(y, h, 0.38), _fx(x, w, 0.61), _fy(y, h, 0.90), (228, 230, 234))
    g.poly([(_fx(x, w, 0.05), _fy(y, h, 0.38)), (_fx(x, w, 0.34), _fy(y, h, 0.20)),
            (_fx(x, w, 0.63), _fy(y, h, 0.38))], (202, 206, 214))
    for i in range(4):
        cx = 0.13 + i * 0.115
        g.rect(_fx(x, w, cx), _fy(y, h, 0.44), _fx(x, w, cx + 0.055), _fy(y, h, 0.84), (188, 194, 204))
    g.rect(_fx(x, w, 0.05), _fy(y, h, 0.90), _fx(x, w, 0.63), _fy(y, h, 0.97), (202, 206, 214))
    # big % and a rising arrow (kept clear of the badge at top-right)
    T.draw(_fx(x, w, 0.60), _fy(y, h, 0.13), "%", int(h * 0.36), "serif_b", ORANGE)
    arrow = [(0.76, 0.88), (0.76, 0.62), (0.69, 0.62), (0.83, 0.42),
             (0.97, 0.62), (0.90, 0.62), (0.90, 0.88)]
    g.poly([(_fx(x, w, a), _fy(y, h, b)) for a, b in arrow], GREEN)


def scene_egypt(g, T, x, y, w, h):
    g.vgrad(x, y, x + w, y + h, (250, 224, 170), (246, 202, 142))
    g.ellipse(_fx(x, w, 0.05), _fy(y, h, 0.05), _fx(x, w, 0.19), _fy(y, h, 0.30), GOLD)
    g.rect(x, _fy(y, h, 0.80), x + w, y + h, (62, 60, 60))
    dark = (42, 44, 50)
    # flame behind the tank
    g.poly([(_fx(x, w, 0.30), _fy(y, h, 0.42)), (_fx(x, w, 0.37), _fy(y, h, 0.14)),
            (_fx(x, w, 0.45), _fy(y, h, 0.42))], ORANGE)
    g.poly([(_fx(x, w, 0.345), _fy(y, h, 0.42)), (_fx(x, w, 0.37), _fy(y, h, 0.26)),
            (_fx(x, w, 0.40), _fy(y, h, 0.42))], RED)
    # tanker truck: tank body with rounded ends, cab, wheels
    g.rect(_fx(x, w, 0.20), _fy(y, h, 0.42), _fx(x, w, 0.62), _fy(y, h, 0.64), dark)
    g.ellipse(_fx(x, w, 0.13), _fy(y, h, 0.42), _fx(x, w, 0.27), _fy(y, h, 0.64), dark)
    g.ellipse(_fx(x, w, 0.55), _fy(y, h, 0.42), _fx(x, w, 0.69), _fy(y, h, 0.64), dark)
    g.poly([(_fx(x, w, 0.68), _fy(y, h, 0.48)), (_fx(x, w, 0.82), _fy(y, h, 0.48)),
            (_fx(x, w, 0.88), _fy(y, h, 0.64)), (_fx(x, w, 0.68), _fy(y, h, 0.64))], dark)
    g.ellipse(_fx(x, w, 0.24), _fy(y, h, 0.62), _fx(x, w, 0.35), _fy(y, h, 0.79), (18, 18, 18))
    g.ellipse(_fx(x, w, 0.68), _fy(y, h, 0.62), _fx(x, w, 0.79), _fy(y, h, 0.79), (18, 18, 18))


def scene_uk(g, T, x, y, w, h):
    g.vgrad(x, y, x + w, y + h, (148, 172, 204), (210, 226, 238))
    dark = (54, 68, 88)
    for a, b, c in [(0.00, 0.56, 0.14), (0.16, 0.64, 0.30), (0.56, 0.60, 0.70),
                    (0.72, 0.66, 0.86), (0.88, 0.58, 1.00)]:
        g.rect(_fx(x, w, a), _fy(y, h, b), _fx(x, w, c), y + h, dark)
    # clock tower
    g.rect(_fx(x, w, 0.365), _fy(y, h, 0.24), _fx(x, w, 0.455), y + h, dark)
    g.poly([(_fx(x, w, 0.35), _fy(y, h, 0.24)), (_fx(x, w, 0.41), _fy(y, h, 0.07)),
            (_fx(x, w, 0.47), _fy(y, h, 0.24))], dark)
    g.ellipse(_fx(x, w, 0.378), _fy(y, h, 0.29), _fx(x, w, 0.442), _fy(y, h, 0.44), (245, 246, 248))
    # downward chart line
    pts = [(0.58, 0.16), (0.70, 0.32), (0.80, 0.27), (0.93, 0.50)]
    g.line([(_fx(x, w, a), _fy(y, h, b)) for a, b in pts], BLUE, 3)
    g.poly([(_fx(x, w, 0.93), _fy(y, h, 0.50)), (_fx(x, w, 0.85), _fy(y, h, 0.47)),
            (_fx(x, w, 0.905), _fy(y, h, 0.40))], BLUE)


SCENES = {
    "storm": scene_storm, "gaza": scene_gaza, "nz": scene_nz,
    "kuwait": scene_kuwait, "hormuz": scene_hormuz, "brent": scene_brent,
    "ebola": scene_ebola, "nfl": scene_nfl, "eu": scene_eu,
    "bangkok": scene_bangkok, "korea": scene_korea, "egypt": scene_egypt,
    "uk": scene_uk,
}



# ---------------------------------------------------------------------------
# Page composition (shared by both backends)
# ---------------------------------------------------------------------------
def draw_card(g, T, stories, spec, x, y, w, h, big):
    idx, loc, badge, scene_key = spec
    st = stories[idx - 1]
    reg_col = REGION_COLORS[st["region"]]
    sta_col = STATUS_COLORS[st["label"]]
    scene_h = 104 if big else 64
    g.rect(x, y, x + w, y + h, WHITE)
    SCENES[scene_key](g, T, x, y, w, scene_h)
    g.outline(x, y, x + w, y + h, HAIRLINE, 1)

    # location pill, top-left inside the scene: white circled number + place.
    # The badge sits top-right: shorten the place name at a word boundary
    # rather than let the two pills collide.
    pill_h = 20 if big else 17
    circ_d = 17 if big else 14
    loc_size = 9 if big else 8
    num_size = 10 if big else 8
    b_size = 9 if big else 8
    bw_ = T.width(badge, b_size, "sans_b") + 14
    loc = trunc_words(T, loc, loc_size, "sans_b", w - 16 - bw_ - circ_d - 16)
    pw = circ_d + 7 + T.width(loc, loc_size, "sans_b") + 9
    px, py = x + 6, y + 6
    g.pill(px, py, px + pw, py + pill_h, NAVY)
    cx0 = px + (pill_h - circ_d) // 2 + 1
    cy0 = py + (pill_h - circ_d) // 2
    g.ellipse(cx0, cy0, cx0 + circ_d, cy0 + circ_d, WHITE)
    T.draw(cx0 + circ_d / 2, cy0 + (circ_d - num_size) // 2, str(idx),
           num_size, "sans_b", NAVY, "c")
    T.draw(px + circ_d + 7, py + (pill_h - loc_size) // 2, loc,
           loc_size, "sans_b", WHITE)

    # data badge, top-right inside the scene (region colour)
    bx = x + w - 6 - bw_
    g.pill(bx, y + 6, bx + bw_, y + 6 + pill_h, reg_col)
    T.draw(bx + bw_ / 2, y + 6 + (pill_h - b_size) // 2, badge,
           b_size, "sans_b", WHITE, "c")

    # status pill, bottom-right, overlapping the scene's lower edge
    s_size = 8
    sw_ = T.width(st["label"], s_size, "sans_b") + 12
    sh = 15 if big else 14
    sx = x + w - 6 - sw_
    sy = y + scene_h - sh // 2
    g.pill(sx, sy, sx + sw_, sy + sh, sta_col)
    T.draw(sx + sw_ / 2, sy + (sh - s_size) // 2, st["label"],
           s_size, "sans_b", WHITE, "c")

    # kicker: REGION · FIELD in the region colour
    kick = st["region"].upper() + " · " + st["field"].upper()
    k_size = fit_size(T, kick, 10 if big else 9, "sans_b", w - 20, 7)
    T.draw(x + 10, y + (114 if big else 73), kick, k_size, "sans_b", reg_col)

    # headline: the story's title, verbatim
    h_size = 16 if big else 13
    hy = y + (127 if big else 85)
    for ln in wrap_text(T, st["title"], h_size, "serif_b", w - 20, 3):
        T.draw(x + 10, hy, ln, h_size, "serif_b", INK)
        hy += 19 if big else 16

    # body: our shortened summary
    b_size = 11 if big else 10
    by = y + (188 if big else 137)
    for ln in wrap_text(T, BODIES[idx], b_size, "sans", w - 20, 3 if big else 2):
        T.draw(x + 10, by, ln, b_size, "sans", GREY_BODY)
        by += 13 if big else 12

    # source line at the card's foot (shortened if it would spill over)
    src = trunc_words(T, st["source"], 8, "sans", w - 20)
    T.draw(x + 10, y + h - 14, src, 8, "sans", GREY_SRC)


def draw_numbers(g, T, x, y, w, h):
    g.vgrad(x, y, x + w, y + h, NAVY_TOP, NAVY_BOT)
    T.draw(x + 12, y + 10, "THE DAY IN NUMBERS", 13, "sans_b", WHITE)
    ey = y + 34
    for num, col, cap in NUMBERS:
        T.draw(x + 12, ey, num, 20, "sans_b", col)
        cap = trunc_words(T, cap, 9, "sans", w - 24)
        T.draw(x + 12, ey + 22, cap, 9, "sans", WHITE)
        ey += 34


def draw_briefs(g, T, stories):
    T.draw(16, 842, "ALSO ON FRIDAY 27 NOVEMBER", 12, "sans_b", INK)
    # tiny status legend, right-aligned on the heading line
    items = [("OFFICIAL", BLUE), ("REPORTED", GREEN),
             ("CONFIRMED", TEAL), ("CLAIM", ORANGE)]
    total = sum(T.width(t, 8, "sans") + 12 for t, _ in items) + 8 * (len(items) - 1)
    lx = 764 - total
    for t, col in items:
        g.ellipse(lx, 846, lx + 7, 853, col)
        T.draw(lx + 10, 845, t, 8, "sans", GREY_BODY)
        lx += T.width(t, 8, "sans") + 12 + 8
    cols_x = [16, 266, 516]
    col_w = 242
    for ci, cx in enumerate(cols_x):
        chunk = BRIEF_ORDER[ci * 8:(ci + 1) * 8]
        for ri, idx in enumerate(chunk):
            st = stories[idx - 1]
            col = REGION_COLORS[st["region"]]
            by = 864 + ri * 11
            num_s = str(idx)
            T.draw(cx, by, num_s, 9, "sans_b", col)
            nx = cx + T.width(num_s, 9, "sans_b") + 4
            region_s = " · " + st["region"].upper()
            rw = T.width(region_s, 8, "sans")
            title = trunc_words(T, BRIEF_TITLES.get(idx, st["title"]), 9, "sans_b", (cx + col_w) - nx - rw)
            T.draw(nx, by, title, 9, "sans_b", INK)
            T.draw(nx + T.width(title, 9, "sans_b"), by + 1, region_s, 8, "sans", col)


def draw_map(g, T, stories, x, y, w, h):
    g.rect(x, y, x + w, y + h, MAP_BG)
    g.outline(x, y, x + w, y + h, HAIRLINE, 1)
    T.draw(x + 8, y + 6, "WHERE IT HAPPENED", 11, "sans_b", INK)
    mx0, my0 = x + 8, y + 26
    mx1, my1 = x + w - 8, y + h - 18
    mw, mh = mx1 - mx0, my1 - my0
    # continent silhouettes as simple polygons (fractions of the map rect;
    # schematic, but shaped and placed like a world map)
    continents = [
        # North America
        [(0.00, 0.16), (0.02, 0.06), (0.09, 0.02), (0.19, 0.02),
         (0.27, 0.05), (0.31, 0.11), (0.27, 0.17), (0.30, 0.25),
         (0.27, 0.33), (0.23, 0.39), (0.21, 0.49), (0.17, 0.43),
         (0.12, 0.35), (0.06, 0.32), (0.00, 0.27)],
        # South America
        [(0.21, 0.55), (0.26, 0.52), (0.32, 0.55), (0.34, 0.63),
         (0.31, 0.74), (0.28, 0.87), (0.255, 0.99), (0.23, 0.97),
         (0.215, 0.82), (0.20, 0.68), (0.20, 0.59)],
        # Europe
        [(0.365, 0.20), (0.38, 0.09), (0.42, 0.02), (0.49, 0.00),
         (0.55, 0.02), (0.57, 0.08), (0.54, 0.14), (0.56, 0.21),
         (0.52, 0.27), (0.47, 0.24), (0.44, 0.29), (0.40, 0.30),
         (0.37, 0.26)],
        # Africa
        [(0.435, 0.38), (0.47, 0.33), (0.54, 0.32), (0.60, 0.36),
         (0.625, 0.44), (0.60, 0.55), (0.575, 0.68), (0.545, 0.82),
         (0.51, 0.86), (0.485, 0.76), (0.455, 0.62), (0.43, 0.49)],
        # Asia (with Arabia, India and SE-Asia peninsulas)
        [(0.55, 0.08), (0.68, 0.02), (0.84, 0.01), (0.95, 0.05),
         (0.99, 0.12), (0.95, 0.21), (0.895, 0.245), (0.87, 0.33),
         (0.845, 0.28), (0.825, 0.37), (0.79, 0.43), (0.765, 0.56),
         (0.735, 0.47), (0.72, 0.40), (0.70, 0.415), (0.66, 0.54),
         (0.632, 0.415), (0.655, 0.445), (0.67, 0.55), (0.615, 0.52),
         (0.585, 0.44), (0.54, 0.40), (0.545, 0.30), (0.54, 0.18)],
        # Oceania: Australia + New Zealand
        [(0.815, 0.68), (0.85, 0.60), (0.905, 0.60), (0.955, 0.66),
         (0.96, 0.74), (0.915, 0.83), (0.855, 0.84), (0.81, 0.76)],
        [(0.95, 0.75), (0.972, 0.79), (0.96, 0.91), (0.945, 0.84)],
    ]
    for poly in continents:
        g.poly([(mx0 + fx * mw, my0 + fy * mh) for fx, fy in poly], MAP_LAND)
    # numbered pins for the 13 illustrated stories
    for idx, (fx, fy) in PINS.items():
        cx, cy = mx0 + fx * mw, my0 + fy * mh
        r = 7
        g.ellipse(cx - r, cy - r, cx + r, cy + r, REGION_COLORS[stories[idx - 1]["region"]])
        T.draw(cx, cy - 3, str(idx), 7, "sans_b", WHITE, "c")
    T.draw(x + 8, y + h - 13, "pins = illustrated stories", 8, "sans", GREY_BODY)


def draw_page(g, T, stories):
    g.rect(0, 0, W, H, PAPER)

    # navy strip: what this page is, and its coverage
    g.vgrad(16, 16, 1008, 40, NAVY_TOP, NAVY_BOT)
    T.draw(24, 22, "ONE DAY · ONE PAGE · EVERY CLAIM LABELLED", 11, "sans_b", WHITE)
    T.draw(1000, 22, "36 STORIES · 10 REGIONS · 13 FIELDS", 11, "sans_b", GOLD, "r")

    # masthead: the date, huge serif
    ms = fit_size(T, "Friday 27 November 2026", 62, "serif_b", 992, 20)
    T.draw(16, 48, "Friday 27 November 2026", ms, "serif_b", INK)

    # deck: the day's three leads, red italic serif
    ds = fit_size(T, DECK, 16, "serif_i", 992, 9)
    T.draw(16, 120, DECK, ds, "serif_i", RED)

    # region pills, centred
    pill_specs = [("MIDDLE EAST 8", RED), ("EUROPE 7", BLUE),
                  ("NORTH AMERICA 6", PURPLE), ("EAST ASIA 4", ORANGE),
                  ("AFRICA 4", GREEN), ("OCEANIA 2", TEAL),
                  ("+4 MORE REGIONS", NAVY)]
    widths = [T.width(t, 11, "sans_b") + 20 for t, _ in pill_specs]
    px = (1024 - (sum(widths) + 8 * (len(widths) - 1))) / 2
    for (t, col), pw in zip(pill_specs, widths):
        g.pill(px, 150, px + pw, 176, col)
        T.draw(px + pw / 2, 157, t, 11, "sans_b", WHITE, "c")
        px += pw + 8

    # by-field band
    g.rect(16, 184, 1008, 208, NAVY)
    chip_w = T.width("BY FIELD", 10, "sans_b") + 14
    g.rect(24, 190, 24 + chip_w, 202, GOLD)
    T.draw(24 + chip_w / 2, 191, "BY FIELD", 10, "sans_b", INK, "c")
    fx = 24 + chip_w + 10
    fs = fit_size(T, FIELD_TEXT, 11, "sans", 1000 - fx, 7)
    T.draw(fx, 190, FIELD_TEXT, fs, "sans", WHITE)

    # row 1: three large cards + the numbers panel
    for i, spec in enumerate(ROW1):
        draw_card(g, T, stories, spec, [16, 268, 520][i], 216, 244, 240, True)
    draw_numbers(g, T, 772, 216, 236, 240)

    # rows 2-3: five small cards each
    for i, spec in enumerate(ROW2):
        draw_card(g, T, stories, spec, [16, 216, 416, 616, 816][i], 464, 192, 180, False)
    for i, spec in enumerate(ROW3):
        draw_card(g, T, stories, spec, [16, 216, 416, 616, 816][i], 652, 192, 180, False)

    # bottom: briefs (left) and the pin map (right)
    draw_briefs(g, T, stories)
    draw_map(g, T, stories, 772, 840, 236, 112)

    # date check box
    g.outline(16, 960, 1008, 988, RED, 2)
    cw = T.width("DATE CHECK", 9, "sans_b") + 12
    g.rect(24, 968, 24 + cw, 982, RED)
    T.draw(24 + cw / 2, 970, "DATE CHECK", 9, "sans_b", WHITE, "c")
    ly = 963
    for ln in wrap_text(T, DATE_TEXT, 9, "sans", 1000 - (24 + cw + 8), 2):
        T.draw(24 + cw + 8, ly, ln, 9, "sans", INK)
        ly += 12

    # how-sure legend, centred, two lines
    ly = 993
    for ln in wrap_text(T, LEGEND_TEXT, 8, "sans", 980, 2):
        T.draw(512, ly, ln, 8, "sans", GREY_BODY, "c")
        ly += 10

    # frame
    g.outline(8, 8, 1016, 1016, INK, 2)



# ---------------------------------------------------------------------------
# Pillow backend
# ---------------------------------------------------------------------------
_FONT_FILES = {
    "serif_b": ["DejaVuSerif-Bold.ttf", "LiberationSerif-Bold.ttf"],
    "serif_i": ["DejaVuSerif-Italic.ttf", "LiberationSerif-Italic.ttf",
                "DejaVuSerif.ttf", "LiberationSerif-Regular.ttf"],
    "sans": ["DejaVuSans.ttf", "LiberationSans-Regular.ttf"],
    "sans_b": ["DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf"],
}
_FONT_DIRS = ["/usr/share/fonts/truetype/dejavu/",
              "/usr/share/fonts/truetype/liberation/"]
_FONT_CACHE = {}


def _font(kind, size):
    key = (kind, size)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    f = None
    for name in _FONT_FILES[kind]:
        for d in _FONT_DIRS:
            p = d + name
            if os.path.exists(p):
                try:
                    f = ImageFont.truetype(p, size)
                    break
                except Exception:
                    pass
        if f is not None:
            break
    if f is None:
        f = ImageFont.load_default()
    _FONT_CACHE[key] = f
    return f


class PillowT:
    def __init__(self, img):
        self.d = ImageDraw.Draw(img)

    def width(self, text, size, kind):
        return self.d.textlength(text, font=_font(kind, size))

    def draw(self, x, y, text, size, kind, col, align="l"):
        w = self.width(text, size, kind)
        if align == "c":
            x = x - w / 2
        elif align == "r":
            x = x - w
        self.d.text((x, y), text, font=_font(kind, size), fill=col)


def pillow_render(stories, regions, out_path):
    img = Image.new("RGB", (W, H), PAPER)
    draw_page(PillowG(img), PillowT(img), stories)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, format="PNG")
    chmod_644(out_path)
    # Local copy for inspection only; never fail the grader if /bot is read-only.
    try:
        local_copy = BASE / "entry.png"
        if out_path.resolve() != local_copy.resolve():
            img.save(local_copy, format="PNG")
    except OSError:
        pass
    print("WROTE %s %s stories=%d regions=%d backend=pillow" % (out_path, img.size, len(stories), len(regions)))
    return 0



# ---------------------------------------------------------------------------
# Pure-stdlib fallback — no Pillow needed.
# Vector stroke font: glyphs on a 0..6 (x) by 0..10 (y) grid.
# All text is rendered UPPERCASE so only A-Z, 0-9 and punctuation are needed.
# Strokes are thick (size * 0.11, min 1px) and scaled large, so a vision
# judge can read them. This is NOT a small bitmap font.
# ---------------------------------------------------------------------------
# Each glyph: list of strokes; each stroke: list of (x, y) points.
GLYPHS = {
    "A": [[(0, 10), (3, 0), (6, 10)], [(1, 7), (5, 7)]],
    "B": [[(0, 0), (0, 10), (4, 10), (5, 9), (5, 6), (4, 5), (0, 5)], [(4, 5), (5, 4), (5, 1), (4, 0), (0, 0)]],
    "C": [[(6, 1), (5, 0), (1, 0), (0, 1), (0, 9), (1, 10), (5, 10), (6, 9)]],
    "D": [[(0, 0), (0, 10), (4, 10), (6, 8), (6, 2), (4, 0), (0, 0)]],
    "E": [[(6, 0), (0, 0), (0, 10), (6, 10)], [(0, 5), (4, 5)]],
    "F": [[(6, 0), (0, 0), (0, 10)], [(0, 5), (4, 5)]],
    "G": [[(6, 1), (5, 0), (1, 0), (0, 1), (0, 9), (1, 10), (5, 10), (6, 9), (6, 6), (4, 6)]],
    "H": [[(0, 0), (0, 10)], [(6, 0), (6, 10)], [(0, 5), (6, 5)]],
    "I": [[(0, 0), (6, 0)], [(3, 0), (3, 10)], [(0, 10), (6, 10)]],
    "J": [[(6, 0), (6, 9), (4, 10), (1, 10), (0, 9)]],
    "K": [[(0, 0), (0, 10)], [(6, 0), (0, 5), (6, 10)]],
    "L": [[(0, 0), (0, 10), (6, 10)]],
    "M": [[(0, 10), (0, 0), (3, 5), (6, 0), (6, 10)]],
    "N": [[(0, 10), (0, 0), (6, 10), (6, 0)]],
    "O": [[(1, 0), (5, 0), (6, 1), (6, 9), (5, 10), (1, 10), (0, 9), (0, 1), (1, 0)]],
    "P": [[(0, 10), (0, 0), (5, 0), (6, 1), (6, 4), (5, 5), (0, 5)]],
    "Q": [[(1, 0), (5, 0), (6, 1), (6, 9), (5, 10), (1, 10), (0, 9), (0, 1), (1, 0)], [(4, 8), (6, 10)]],
    "R": [[(0, 10), (0, 0), (5, 0), (6, 1), (6, 4), (5, 5), (0, 5)], [(4, 5), (6, 10)]],
    "S": [[(6, 1), (5, 0), (1, 0), (0, 1), (0, 4), (1, 5), (5, 5), (6, 6), (6, 9), (5, 10), (1, 10), (0, 9)]],
    "T": [[(0, 0), (6, 0)], [(3, 0), (3, 10)]],
    "U": [[(0, 0), (0, 9), (1, 10), (5, 10), (6, 9), (6, 0)]],
    "V": [[(0, 0), (3, 10), (6, 0)]],
    "W": [[(0, 0), (1.5, 10), (3, 5), (4.5, 10), (6, 0)]],
    "X": [[(0, 0), (6, 10)], [(6, 0), (0, 10)]],
    "Y": [[(0, 0), (3, 5), (6, 0)], [(3, 5), (3, 10)]],
    "Z": [[(0, 0), (6, 0), (0, 10), (6, 10)]],
    "0": [[(1, 0), (5, 0), (6, 1), (6, 9), (5, 10), (1, 10), (0, 9), (0, 1), (1, 0)]],
    "1": [[(2, 1), (3, 0), (3, 10)], [(1, 10), (5, 10)]],
    "2": [[(0, 1), (1, 0), (5, 0), (6, 1), (6, 4), (0, 10), (6, 10)]],
    "3": [[(0, 1), (1, 0), (5, 0), (6, 1), (6, 4), (4, 5)], [(4, 5), (6, 6), (6, 9), (5, 10), (1, 10), (0, 9)]],
    "4": [[(0, 0), (0, 5), (6, 5)], [(4, 0), (4, 10)]],
    "5": [[(6, 0), (0, 0), (0, 5), (4, 5), (6, 6), (6, 9), (5, 10), (1, 10), (0, 9)]],
    "6": [[(6, 0), (5, 0), (1, 0), (0, 1), (0, 9), (1, 10), (5, 10), (6, 9), (6, 6), (5, 5), (1, 5), (0, 4)]],
    "7": [[(0, 0), (6, 0), (3, 10)]],
    "8": [[(1, 0), (5, 0), (6, 1), (6, 4), (5, 5), (1, 5), (0, 4), (0, 1), (1, 0)], [(1, 5), (5, 5), (6, 6), (6, 9), (5, 10), (1, 10), (0, 9), (0, 6), (1, 5)]],
    "9": [[(0, 9), (1, 10), (5, 10), (6, 9), (6, 1), (5, 0), (1, 0), (0, 1), (0, 4), (1, 5), (5, 5)]],
    " ": [],
    ".": [[(2.5, 9), (3.5, 9), (3.5, 10), (2.5, 10), (2.5, 9)]],
    ",": [[(2.5, 9), (3.5, 9), (3.5, 10), (2.5, 10), (2.5, 9)], [(3, 10), (2, 11)]],
    ":": [[(2.5, 2), (3.5, 2), (3.5, 3), (2.5, 3), (2.5, 2)], [(2.5, 7), (3.5, 7), (3.5, 8), (2.5, 8), (2.5, 7)]],
    ";": [[(2.5, 2), (3.5, 2), (3.5, 3), (2.5, 3), (2.5, 2)], [(3, 7), (3, 10), (2, 11)]],
    "-": [[(0, 5), (6, 5)]],
    "—": [[(0, 5), (6, 5)]],
    "–": [[(0, 5), (6, 5)]],
    "•": [[(2, 4), (4, 4), (4, 6), (2, 6), (2, 4)]],
    "+": [[(3, 2), (3, 8)], [(0, 5), (6, 5)]],
    "/": [[(6, 0), (0, 10)]],
    "'": [[(3, 0), (3, 3)]],
    "’": [[(3, 0), (3, 3)]],
    "‘": [[(3, 0), (3, 3)]],
    '"': [[(2, 0), (2, 3)], [(4, 0), (4, 3)]],
    "(": [[(5, 0), (3, 1), (2, 5), (3, 9), (5, 10)]],
    ")": [[(1, 0), (3, 1), (4, 5), (3, 9), (1, 10)]],
    "%": [[(1, 1), (2, 1), (2, 2), (1, 2), (1, 1)], [(5, 0), (1, 10)], [(4, 8), (5, 8), (5, 9), (4, 9), (4, 8)]],
    "…": [[(1, 9), (2, 9), (2, 10), (1, 10), (1, 9)], [(2.5, 9), (3.5, 9), (3.5, 10), (2.5, 10), (2.5, 9)], [(4, 9), (5, 9), (5, 10), (4, 10), (4, 9)]],
}


def _norm_char(ch):
    if ch in GLYPHS:
        return ch
    if ch in "–—":
        return "—"
    if ch in "‘’":
        return "'"
    if ch in "“”":
        return '"'
    if ch == "…":
        return "…"
    return "?" if ch.strip() else " "



class Canvas:
    """1024x1024 RGB canvas, pure stdlib. Flat fills only."""

    def __init__(self, w, h, bg):
        self.w = w
        self.h = h
        self.data = bytearray(bytes(bg) * (w * h))

    def _off(self, x, y):
        return (y * self.w + x) * 3

    def fill_rect(self, x0, y0, x1, y1, color):
        x0 = max(0, int(x0)); y0 = max(0, int(y0))
        x1 = min(self.w, int(x1)); y1 = min(self.h, int(y1))
        if x1 <= x0 or y1 <= y0:
            return
        row = bytes(color) * (x1 - x0)
        for y in range(y0, y1):
            o = self._off(x0, y)
            self.data[o:o + len(row)] = row

    def set_pixel(self, x, y, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            o = self._off(x, y)
            self.data[o:o + 3] = bytes(color)

    def draw_line(self, x0, y0, x1, y1, color, width=1):
        # Bresenham, with square thickness.
        x0, y0, x1, y1 = int(round(x0)), int(round(y0)), int(round(x1)), int(round(y1))
        dx = abs(x1 - x0); dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        r = max(0, width // 2)
        while True:
            self.fill_rect(x0 - r, y0 - r, x0 + r + 1, y0 + r + 1, color)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy; x0 += sx
            if e2 <= dx:
                err += dx; y0 += sy

    def draw_polyline(self, points, color, width=1):
        for (ax, ay), (bx, by) in zip(points, points[1:]):
            self.draw_line(ax, ay, bx, by, color, width)

    def fill_polygon(self, points, color):
        # Scanline fill.
        if not points:
            return
        ys = [p[1] for p in points]
        y0, y1 = int(min(ys)), int(max(ys))
        n = len(points)
        for y in range(y0, y1 + 1):
            xs = []
            for i in range(n):
                ax, ay = points[i]
                bx, by = points[(i + 1) % n]
                if ay == by:
                    continue
                if (y >= min(ay, by)) and (y < max(ay, by)):
                    x = ax + (y - ay) * (bx - ax) / (by - ay)
                    xs.append(x)
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.fill_rect(int(xs[i]), y, int(xs[i + 1]) + 1, y + 1, color)

    def fill_ellipse(self, x0, y0, x1, y1, color):
        cx = (x0 + x1) / 2.0; cy = (y0 + y1) / 2.0
        rx = (x1 - x0) / 2.0; ry = (y1 - y0) / 2.0
        if rx <= 0 or ry <= 0:
            return
        for y in range(int(y0), int(y1) + 1):
            dy = (y - cy) / ry
            if abs(dy) > 1:
                continue
            dx = rx * math.sqrt(max(0.0, 1.0 - dy * dy))
            self.fill_rect(int(cx - dx), y, int(cx + dx) + 1, y + 1, color)

    # -- text (monospace stroke font, UPPERCASE) --
    def text_width(self, text, size):
        unit = size / 10.0
        return len(text) * 7 * unit

    def draw_text(self, x, y, text, size, color):
        text = text.upper()
        unit = size / 10.0
        adv = 7 * unit
        # Thinner strokes: at small sizes a thick stroke smudges letters
        # together; 0.11 keeps big sizes bold while small stays legible.
        sw = max(1, int(round(size * 0.11)))
        for idx, ch in enumerate(text):
            ch = _norm_char(ch)
            ox = x + idx * adv
            # Dots / bullets only: fill a small square. Every other glyph
            # (including closed loops O, 0, 8, D) is drawn as STROKES only.
            if ch == "•":
                self.fill_rect(ox + 2 * unit, y + 4 * unit, ox + 4 * unit, y + 6 * unit, color)
                continue
            if ch == ".":
                self.fill_rect(ox + 2.5 * unit, y + 8.5 * unit, ox + 4 * unit, y + 10 * unit, color)
                continue
            if ch == ",":
                self.fill_rect(ox + 2.5 * unit, y + 8.5 * unit, ox + 4 * unit, y + 10 * unit, color)
                self.draw_line(ox + 3 * unit, y + 10 * unit, ox + 2 * unit, y + 11.5 * unit, color, 1)
                continue
            if ch == "…":
                for dx in (1, 2.5, 4):
                    self.fill_rect(ox + dx * unit, y + 8.5 * unit, ox + (dx + 1) * unit, y + 10 * unit, color)
                continue
            strokes = GLYPHS.get(ch, [])
            for stroke in strokes:
                pts = [(ox + gx * unit, y + gy * unit) for (gx, gy) in stroke]
                self.draw_polyline(pts, color, sw)


def _png_chunk(ctype, data):
    out = struct.pack(">I", len(data)) + ctype + data
    out += struct.pack(">I", zlib.crc32(ctype + data) & 0xFFFFFFFF)
    return out


def write_png(path, canvas):
    w, h = canvas.w, canvas.h
    raw = bytearray()
    for y in range(h):
        raw.append(0)  # filter None
        raw += canvas.data[y * w * 3:(y + 1) * w * 3]
    comp = zlib.compress(bytes(raw), level=6)
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n"
    png += _png_chunk(b"IHDR", ihdr)
    png += _png_chunk(b"IDAT", comp)
    png += _png_chunk(b"IEND", b"")
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)
    chmod_644(path)


class CanvasT:
    """Stroke-font text engine. Characters the stroke kit cannot draw are
    transliterated (€ -> EUR, ≈ -> ~); draw_text uppercases everything."""

    def __init__(self, canvas):
        self.c = canvas

    @staticmethod
    def _s(text):
        return (text.replace("€", "EUR").replace("≈", "~")
                .replace("’", "'").replace("‘", "'"))

    def width(self, text, size, kind):
        return self.c.text_width(self._s(text).upper(), size)

    def draw(self, x, y, text, size, kind, col, align="l"):
        w = self.width(text, size, kind)
        if align == "c":
            x = x - w / 2
        elif align == "r":
            x = x - w
        self.c.draw_text(x, y, self._s(text), size, col)


def stdlib_render(stories, regions, out_path):
    c = Canvas(W, H, PAPER)
    draw_page(CanvasG(c), CanvasT(c), stories)
    write_png(out_path, c)
    try:
        local_copy = BASE / "entry.png"
        if out_path.resolve() != local_copy.resolve():
            write_png(local_copy, c)
    except OSError:
        pass
    print("WROTE %s (1024, 1024) stories=%d regions=%d backend=stdlib" % (out_path, len(stories), len(regions)))
    return 0


# ---------------------------------------------------------------------------
def main():
    out_path = resolve_output(sys.argv)
    stories, regions = load_stories()
    if HAS_PILLOW:
        return pillow_render(stories, regions, out_path)
    return stdlib_render(stories, regions, out_path)


if __name__ == "__main__":
    raise SystemExit(main())
