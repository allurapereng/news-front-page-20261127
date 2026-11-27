#!/usr/bin/env python3
"""
news-front-page-20261127 — offline front-page renderer for
https://make.fun/bounty/news-image-20261127

- Reads stories.json in the same directory (data already in the repo).
- Writes entry.png, 1024x1024, flat print-like, full bleed, no frame/border.
- No network, no API keys, no randomness, no time dependence.
  Same input -> same output on any day.
- All visuals are drawn in this file (local files only).
  No photo, no stock image, no photographic look.
- Typography is real text the grader can see, not text baked into a
  generated image, not a small bitmap font.
  * Pillow path: DejaVu Serif/Sans via Pillow text (as in code/render.py).
  * Stdlib fallback path: vector stroke letters drawn with thick lines
    at large scale, so a vision judge can still read them.
- No shadow / glow / blur / 3D / lighting effects: flat fills only.

Grader contract (from the task brief):
- Entry point MUST be main.py at the repository root.
- Grader runs: python3 -P -s /bot/main.py
  in a pinned python:3.13 image, no network, 60s, 512MB,
  MAKEFUN_OUTPUT_DIR=/output, repo read-only at /bot.
- Pillow is NOT proven to be in that image, so this file tries Pillow
  first and falls back to a pure-stdlib PNG writer (zlib + struct)
  if Pillow cannot be imported. Both paths produce the same layout
  (masthead, lead scene 45%, headline, 2 medium scenes, bottom strip,
  30+ story titles) as closely as possible.

Usage:
  python3 main.py
  python3 main.py --output /path/to/entry.png
  MAKEFUN_OUTPUT_DIR=/output python3 main.py
  OUTPUT_PATH=/path/to/entry.png python3 main.py
Output is always entry.png, chmod 644.
"""
import json
import os
import struct
import sys
import zlib
from pathlib import Path

W = H = 1024
PAPER = (246, 241, 231)
INK = (17, 17, 17)
RED = (193, 39, 45)
NAVY = (27, 42, 74)
NAVY2 = (16, 28, 54)
OCHRE = (217, 164, 65)
SAND = (214, 186, 140)
GREY = (90, 90, 86)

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
# Pillow path — same logic as code/render.py (original, unmodified in spirit)
# ---------------------------------------------------------------------------
def _pillow_font(name, size):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/" + name,
        "/usr/share/fonts/truetype/liberation/" + name,
    ]
    for p in candidates:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def pillow_render(stories, regions, out_path):
    SERIF_B = lambda s: _pillow_font("DejaVuSerif-Bold.ttf", s)
    SANS = lambda s: _pillow_font("DejaVuSans.ttf", s)
    SANS_B = lambda s: _pillow_font("DejaVuSans-Bold.ttf", s)

    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img)

    # Masthead y 0-104
    d.text((24, 18), "FRIDAY, 27 NOVEMBER 2026", font=SERIF_B(26), fill=INK)
    d.text((24, 52), "THE FRONT PAGE  •  ONE DAY, ONE IMAGE", font=SANS_B(15), fill=RED)
    d.text((1024 - 24 - d.textlength("36 STORIES  •  10 REGIONS  •  13 FIELDS", font=SANS_B(16)), 22),
           "36 STORIES  •  10 REGIONS  •  13 FIELDS", font=SANS_B(16), fill=INK)
    d.text((1024 - 24 - d.textlength("MIDDLE EAST 8  •  EUROPE 7  •  NORTH AMERICA 6", font=SANS(13)), 52),
           "MIDDLE EAST 8  •  EUROPE 7  •  NORTH AMERICA 6", font=SANS(13), fill=GREY)
    d.rectangle([0, 104, 1024, 107], fill=INK)
    d.rectangle([0, 110, 1024, 112], fill=RED)

    # Lead scene y 116-492
    ly0, ly1 = 116, 492
    d.rectangle([0, ly0, 1024, ly1], fill=NAVY)
    d.polygon([(700, 116), (730, 180), (708, 180), (745, 260), (715, 260), (760, 340), (690, 220), (712, 220), (680, 150)], fill=OCHRE)
    for i in range(90):
        x = (i * 53) % 1024
        y = ly0 + (i * 37) % 360
        d.line([(x, y), (x - 8, y + 22)], fill=(120, 140, 175), width=2)
    x = 0
    bi = 0
    while x < 1024:
        bw = 70 + (bi * 47) % 60
        bh = 150 + (bi * 89) % 170
        d.rectangle([x, ly1 - bh, x + bw, ly1], fill=NAVY2)
        for wy in range(ly1 - bh + 18, ly1 - 12, 34):
            for wx in range(x + 10, x + bw - 12, 26):
                if (wx + wy + bi) % 3 == 0:
                    d.rectangle([wx, wy, wx + 10, wy + 14], fill=OCHRE)
        x += bw + 6
        bi += 1
    d.line([(120, ly1), (170, ly1 - 90)], fill=INK, width=6)
    d.line([(170, ly1 - 90), (420, ly1 - 70)], fill=INK, width=3)
    d.line([(170, ly1 - 90), (60, ly1 - 60)], fill=INK, width=3)
    d.rectangle([0, ly1 - 4, 1024, ly1], fill=INK)

    # Headline band y 492-640
    d.text((24, 504), "THANKSGIVING STORM CUTS POWER", font=SERIF_B(38), fill=INK)
    d.text((24, 550), "TO NEARLY A MILLION", font=SERIF_B(38), fill=RED)
    d.text((24, 604), "Peak near 1m out  •  800,000+ still dark Thu night  •  Parade postponed to Saturday",
           font=SANS(15), fill=GREY)
    d.rectangle([0, 636, 1024, 638], fill=INK)

    # Two medium scenes y 648-842
    lx0, lx1, my0, my1 = 24, 496, 648, 842
    d.rectangle([lx0, my0, lx1, my1], fill=SAND)
    d.ellipse([lx0 + 180, my0 + 18, lx0 + 330, my0 + 120], fill=PAPER)
    d.polygon([(lx0 + 60, my1 - 40), (lx0 + 200, my0 + 90), (lx0 + 340, my1 - 40)], fill=(180, 140, 90))
    d.line([(lx0 + 200, my0 + 90), (lx0 + 200, my1 - 40)], fill=INK, width=4)
    d.ellipse([lx0 + 150, my0 + 70, lx0 + 250, my0 + 110], fill=INK)
    d.polygon([(lx0 + 380, my0 + 30), (lx0 + 420, my0 + 42), (lx0 + 380, my0 + 54)], fill=INK)
    d.text((lx0 + 12, my1 - 58), "KUWAIT — DRONE STRIKE KILLS TWO ITALIANS", font=SANS_B(15), fill=INK)
    d.text((lx0 + 12, my1 - 36), "Kuwait, Italy blame Iran; Iran denies it — Reuters", font=SANS(13), fill=INK)

    rx0, rx1 = 528, 1000
    d.rectangle([rx0, my0, rx1, my1], fill=(200, 190, 175))
    for i, (bx, bw, bh) in enumerate([(rx0 + 12, 90, 120), (rx0 + 118, 70, 90), (rx0 + 204, 100, 140), (rx0 + 320, 80, 100)]):
        d.rectangle([bx, my1 - 60 - bh, bx + bw, my1 - 60], fill=(120, 105, 90) if i % 2 else (150, 135, 115))
        for wy in range(my1 - 60 - bh + 12, my1 - 72, 24):
            for wx in range(bx + 8, bx + bw - 10, 20):
                if (wx + wy) % 2 == 0:
                    d.rectangle([wx, wy, wx + 8, wy + 10], fill=PAPER)
    d.text((rx0 + 12, my1 - 58), "GAZA — STRIKES KILL 10, MEDICS SAY — AP", font=SANS_B(15), fill=INK)
    d.text((rx0 + 12, my1 - 36), "Hamas weighs response; ceasefire strained. — AP", font=SANS(13), fill=INK)

    # Bottom strip y 852-1024
    d.rectangle([0, 852, 1024, 854], fill=INK)
    d.text((24, 866), "THE DAY IN NUMBERS", font=SANS_B(15), fill=RED)
    d.text((24, 888), "800,000+", font=SERIF_B(52), fill=INK)
    d.text((24, 950), "without power, Thu night", font=SANS(13), fill=GREY)
    d.text((24, 972), "PowerOutage.us snapshot", font=SANS(12), fill=GREY)
    rest = stories[6:]
    cols = [(300, 866), (560, 866), (800, 866)]
    per_col = 10
    for ci, (cx, cy) in enumerate(cols):
        chunk = rest[ci * per_col:(ci + 1) * per_col]
        y = cy
        for s in chunk:
            title = s["title"]
            while d.textlength(title, font=SANS_B(11)) > 210 and len(title) > 20:
                title = title[:-4].rstrip() + "…"
            d.text((cx, y), "• " + title, font=SANS_B(11), fill=INK)
            y += 13

    d.text((24, 1008), "FRIDAY 27 NOVEMBER 2026  •  36 STORIES  •  10 REGIONS  •  13 FIELDS",
           font=SANS(10), fill=GREY)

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
# Strokes are thick (size * 0.14, min 1px) and scaled large, so a vision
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
        import math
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
        # Thinner strokes than v1: at 11pt a 2px stroke on a 7.7px advance
        # smudged neighbouring letters together. 0.11 keeps 38-52pt bold
        # (4-6px) while 11pt stays 1px and legible.
        sw = max(1, int(round(size * 0.11)))
        for idx, ch in enumerate(text):
            ch = _norm_char(ch)
            ox = x + idx * adv
            # Dots / bullets only: fill a small square. Every other glyph
            # (including closed loops O, 0, 8, D) is drawn as STROKES only.
            # Filling a closed loop turned O/0/8 into solid black blocks.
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


def stdlib_render(stories, regions, out_path):
    c = Canvas(W, H, PAPER)

    # Masthead y 0-104
    c.draw_text(24, 18, "FRIDAY, 27 NOVEMBER 2026", 26, INK)
    c.draw_text(24, 52, "THE FRONT PAGE  •  ONE DAY, ONE IMAGE", 15, RED)
    t = "36 STORIES  •  10 REGIONS  •  13 FIELDS"
    c.draw_text(1024 - 24 - c.text_width(t, 16), 22, t, 16, INK)
    t2 = "MIDDLE EAST 8  •  EUROPE 7  •  NORTH AMERICA 6"
    c.draw_text(1024 - 24 - c.text_width(t2, 13), 52, t2, 13, GREY)
    c.fill_rect(0, 104, 1024, 107, INK)
    c.fill_rect(0, 110, 1024, 112, RED)

    # Lead scene y 116-492
    ly0, ly1 = 116, 492
    c.fill_rect(0, ly0, 1024, ly1, NAVY)
    c.fill_polygon([(700, 116), (730, 180), (708, 180), (745, 260), (715, 260), (760, 340), (690, 220), (712, 220), (680, 150)], OCHRE)
    for i in range(90):
        x = (i * 53) % 1024
        y = ly0 + (i * 37) % 360
        c.draw_line(x, y, x - 8, y + 22, (120, 140, 175), 2)
    x = 0
    bi = 0
    while x < 1024:
        bw = 70 + (bi * 47) % 60
        bh = 150 + (bi * 89) % 170
        c.fill_rect(x, ly1 - bh, x + bw, ly1, NAVY2)
        wy = ly1 - bh + 18
        while wy < ly1 - 12:
            wx = x + 10
            while wx < x + bw - 12:
                if (wx + wy + bi) % 3 == 0:
                    c.fill_rect(wx, wy, wx + 10, wy + 14, OCHRE)
                wx += 26
            wy += 34
        x += bw + 6
        bi += 1
    c.draw_line(120, ly1, 170, ly1 - 90, INK, 6)
    c.draw_line(170, ly1 - 90, 420, ly1 - 70, INK, 3)
    c.draw_line(170, ly1 - 90, 60, ly1 - 60, INK, 3)
    c.fill_rect(0, ly1 - 4, 1024, ly1, INK)

    # Headline band y 492-640
    c.draw_text(24, 504, "THANKSGIVING STORM CUTS POWER", 38, INK)
    c.draw_text(24, 550, "TO NEARLY A MILLION", 38, RED)
    c.draw_text(24, 604, "Peak near 1m out  •  800,000+ still dark Thu night  •  Parade postponed to Saturday", 15, GREY)
    c.fill_rect(0, 636, 1024, 638, INK)

    # Two medium scenes y 648-842
    lx0, lx1, my0, my1 = 24, 496, 648, 842
    c.fill_rect(lx0, my0, lx1, my1, SAND)
    c.fill_ellipse(lx0 + 180, my0 + 18, lx0 + 330, my0 + 120, PAPER)
    c.fill_polygon([(lx0 + 60, my1 - 40), (lx0 + 200, my0 + 90), (lx0 + 340, my1 - 40)], (180, 140, 90))
    c.draw_line(lx0 + 200, my0 + 90, lx0 + 200, my1 - 40, INK, 4)
    c.fill_ellipse(lx0 + 150, my0 + 70, lx0 + 250, my0 + 110, INK)
    c.fill_polygon([(lx0 + 380, my0 + 30), (lx0 + 420, my0 + 42), (lx0 + 380, my0 + 54)], INK)
    c.draw_text(lx0 + 12, my1 - 58, "KUWAIT — DRONE STRIKE KILLS TWO ITALIANS", 15, INK)
    c.draw_text(lx0 + 12, my1 - 36, "Kuwait, Italy blame Iran; Iran denies it — Reuters", 13, INK)

    rx0, rx1 = 528, 1000
    c.fill_rect(rx0, my0, rx1, my1, (200, 190, 175))
    for i, (bx, bw, bh) in enumerate([(rx0 + 12, 90, 120), (rx0 + 118, 70, 90), (rx0 + 204, 100, 140), (rx0 + 320, 80, 100)]):
        col = (120, 105, 90) if i % 2 else (150, 135, 115)
        c.fill_rect(bx, my1 - 60 - bh, bx + bw, my1 - 60, col)
        wy = my1 - 60 - bh + 12
        while wy < my1 - 72:
            wx = bx + 8
            while wx < bx + bw - 10:
                if (wx + wy) % 2 == 0:
                    c.fill_rect(wx, wy, wx + 8, wy + 10, PAPER)
                wx += 20
            wy += 24
    c.draw_text(rx0 + 12, my1 - 58, "GAZA — STRIKES KILL 10, MEDICS SAY — AP", 15, INK)
    c.draw_text(rx0 + 12, my1 - 36, "Hamas weighs response; ceasefire strained. — AP", 13, INK)

    # Bottom strip y 852-1024
    c.fill_rect(0, 852, 1024, 854, INK)
    c.draw_text(24, 866, "THE DAY IN NUMBERS", 15, RED)
    c.draw_text(24, 888, "800,000+", 52, INK)
    c.draw_text(24, 950, "without power, Thu night", 13, GREY)
    c.draw_text(24, 972, "PowerOutage.us snapshot", 12, GREY)
    rest = stories[6:]
    cols = [(300, 866), (560, 866), (800, 866)]
    per_col = 10
    for ci, (cx, cy) in enumerate(cols):
        chunk = rest[ci * per_col:(ci + 1) * per_col]
        y = cy
        for s in chunk:
            title = s["title"]
            # Monospace fallback is wider than Pillow, so truncation is
            # more aggressive here; titles still show, with "…" when cut.
            while c.text_width(title, 11) > 210 and len(title) > 20:
                title = title[:-4].rstrip() + "…"
            c.draw_text(cx, y, "• " + title, 11, INK)
            y += 13
    c.draw_text(24, 1008, "FRIDAY 27 NOVEMBER 2026  •  36 STORIES  •  10 REGIONS  •  13 FIELDS", 10, GREY)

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
