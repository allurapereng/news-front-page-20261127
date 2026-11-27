#!/usr/bin/env python3
"""
news-front-page-20261127 — offline front-page renderer for
https://make.fun/bounty/news-image-20261127

v9 design: the v8 card-grid newspaper (navy claim-labelling strip, big
serif date masthead, region pills, by-field band, 13 illustrated story
cards beside a "THE DAY IN NUMBERS" panel, 23 one-line briefs, a
"WHERE IT HAPPENED" pin map, a DATE CHECK box and a HOW SURE legend),
restyled to a modern, high-fidelity look. Every story, headline, body
and number comes from stories.json in this repo (36 verified stories,
27 Nov 2026) — content and layout geometry are unchanged from v8.

What changed visually in v9:
- A dark futuristic theme: a deep navy-black page gradient, dark glass
  cards with luminous borders and soft glows, near-white text and
  neon-bright accents. The champion entries' glowing dark data look is
  the reference; the AI-concept depth (strong light/shadow, glowing
  fire and charts, water reflections) is the direction.
- The Pillow path renders at 4x supersampling (4096x4096) and downscales
  to 1024x1024 with LANCZOS, so edges and type are crisp, never jagged.
- Card scenes are rich, shaded, dimensional illustrations drawn
  procedurally in this file: layered gradient skies and seas, objects
  built from light/top/side faces, soft shadows, glows, water
  reflections, lit windows, and small in-scene data details (a glowing
  chart over the Brent barrels, a dotted tanker route, a floodlit
  stadium). No external assets, no network, no randomness.

Grader contract (from the task brief):
- Entry point MUST be main.py at the repository root.
- Grader runs: python3 -P -s /bot/main.py
  in a pinned python:3.13 image, no network, 60s, 512MB,
  MAKEFUN_OUTPUT_DIR=/output, repo read-only at /bot.
- Pillow is NOT proven to be in that image, so this file tries Pillow
  first and falls back to a pure-stdlib PNG writer (zlib + struct)
  if Pillow cannot be imported. The fallback renders the same layout
  at 1x with flat fills (effects degrade to approximations or no-ops).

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
SS = 4  # Pillow supersampling factor

# Dark futuristic palette (neon accents on deep navy-black)
PAPER = (6, 13, 26)            # #060D1A page base
PAPER_BOT = (11, 27, 48)       # #0B1B30 page gradient foot
CARD_BG = (14, 34, 55)         # #0E2237 dark glass card
CARD_BG2 = (18, 42, 66)        # lighter glass for panels
INK = (234, 242, 250)          # #EAF2FA near-white text
NAVY_TOP = (13, 34, 58)        # strip / panel gradient head
NAVY_BOT = (8, 20, 38)         # strip / panel gradient foot
NAVY = NAVY_TOP
RED = (255, 59, 87)            # #FF3B57
BLUE = (77, 141, 255)          # #4D8DFF
TEAL = (45, 212, 191)          # #2DD4BF
GREEN = (52, 211, 153)         # #34D399
ORANGE = (251, 146, 60)        # #FB923C
PURPLE = (167, 139, 250)       # #A78BFA
GOLD = (255, 197, 61)          # #FFC53D
GREY_BODY = (159, 179, 200)    # #9FB3C8 muted text
HAIRLINE = (43, 74, 104)       # luminous card border
WHITE = (255, 255, 255)
GREY_SRC = (120, 140, 163)
MAP_BG = (9, 23, 41)           # dark map sea
MAP_LAND = (33, 66, 84)        # dark teal land

REGION_COLORS = {
    "Middle East": RED,
    "Europe": BLUE,
    "North America": PURPLE,
    "East Asia": ORANGE,
    "Africa": GREEN,
    "Oceania": TEAL,
    "South Asia": (232, 121, 249),     # #E879F9
    "Southeast Asia": (163, 230, 53),  # #A3E635
    "South America": (56, 189, 248),   # #38BDF8
    "World": (148, 163, 184),          # #94A3B8
}
STATUS_COLORS = {
    "OFFICIAL": BLUE,
    "REPORTED": GREEN,
    "CONFIRMED": TEAL,
    "CLAIM": ORANGE,
}

BASE = Path(__file__).resolve().parent

try:
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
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


def _shade(col, f):
    """Scale a colour: f < 1 darker, f > 1 lighter (clamped)."""
    return tuple(max(0, min(255, int(round(c * f)))) for c in col)


# ---------------------------------------------------------------------------
# Text helpers shared by both backends. A text engine T provides:
#   T.width(text, size, kind) -> pixels (in 1024-space)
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
# Graphics adapters. Both backends expose the same primitives in 1024-space
# with half-open rectangles: rect(x0, y0, x1, y1) fills [x0, x1) x [y0, y1).
# PillowG additionally renders at SSx and offers rich effects (soft shadows,
# glows, alpha shapes, rounded corners); CanvasG approximates or skips them.
# ---------------------------------------------------------------------------
class PillowG:
    def __init__(self, img, s=SS):
        self.img = img
        self.s = s
        self.d = ImageDraw.Draw(img)

    # -- basic shapes -------------------------------------------------------
    def rect(self, x0, y0, x1, y1, col):
        s = self.s
        self.d.rectangle([x0 * s, y0 * s, x1 * s - 1, y1 * s - 1], fill=col)

    def outline(self, x0, y0, x1, y1, col, w=1):
        s = self.s
        self.d.rectangle([x0 * s, y0 * s, x1 * s - 1, y1 * s - 1],
                         outline=col, width=max(1, int(round(w * s))))

    def poly(self, pts, col):
        s = self.s
        self.d.polygon([(a * s, b * s) for a, b in pts], fill=col)

    def ellipse(self, x0, y0, x1, y1, col):
        s = self.s
        self.d.ellipse([x0 * s, y0 * s, x1 * s - 1, y1 * s - 1], fill=col)

    def line(self, pts, col, w=1):
        s = self.s
        self.d.line([(a * s, b * s) for a, b in pts], fill=col,
                    width=max(1, int(round(w * s))), joint="curve")

    def vgrad(self, x0, y0, x1, y1, c1, c2):
        s = self.s
        h = max(1, int(round((y1 - y0) * s)))
        wpx = max(1, int(round((x1 - x0) * s)))
        strip = Image.new("RGB", (1, h))
        px = strip.load()
        for i in range(h):
            px[0, i] = _lerp(c1, c2, i / max(1, h - 1))
        strip = strip.resize((wpx, h))
        self.img.paste(strip, (int(round(x0 * s)), int(round(y0 * s))))

    def pill(self, x0, y0, x1, y1, col):
        s = self.s
        try:
            self.d.rounded_rectangle([x0 * s, y0 * s, x1 * s - 1, y1 * s - 1],
                                     radius=(y1 - y0) * s // 2, fill=col)
        except AttributeError:
            self.d.rectangle([x0 * s, y0 * s, x1 * s - 1, y1 * s - 1], fill=col)

    # -- rich effects --------------------------------------------------------
    def _patch(self, x0, y0, x1, y1, fn, blur=0.0):
        """Composite an RGBA overlay drawn by fn(d, ox, oy) over a region.
        fn receives a draw object for the patch plus the patch origin in
        scaled pixels, so it can draw in absolute scaled coordinates."""
        s = self.s
        pad = int(blur * s) + 2 if blur else 0
        X0 = max(0, int(x0 * s) - pad)
        Y0 = max(0, int(y0 * s) - pad)
        X1 = min(self.img.width, int(math.ceil(x1 * s)) + pad)
        Y1 = min(self.img.height, int(math.ceil(y1 * s)) + pad)
        if X1 <= X0 or Y1 <= Y0:
            return
        ov = Image.new("RGBA", (X1 - X0, Y1 - Y0), (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)
        fn(d, X0, Y0)
        if blur:
            ov = ov.filter(ImageFilter.GaussianBlur(blur * s))
        base = self.img.crop((X0, Y0, X1, Y1)).convert("RGBA")
        self.img.paste(Image.alpha_composite(base, ov).convert("RGB"), (X0, Y0))

    def arect(self, x0, y0, x1, y1, col, alpha):
        if alpha >= 255:
            self.rect(x0, y0, x1, y1, col)
            return
        s = self.s

        def fn(d, ox, oy):
            d.rectangle([x0 * s - ox, y0 * s - oy, x1 * s - 1 - ox,
                         y1 * s - 1 - oy], fill=col + (alpha,))
        self._patch(x0, y0, x1, y1, fn)

    def aellipse(self, x0, y0, x1, y1, col, alpha):
        if alpha >= 255:
            self.ellipse(x0, y0, x1, y1, col)
            return
        s = self.s

        def fn(d, ox, oy):
            d.ellipse([x0 * s - ox, y0 * s - oy, x1 * s - 1 - ox,
                       y1 * s - 1 - oy], fill=col + (alpha,))
        self._patch(x0, y0, x1, y1, fn)

    def apoly(self, pts, col, alpha):
        if alpha >= 255:
            self.poly(pts, col)
            return
        s = self.s
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]

        def fn(d, ox, oy):
            d.polygon([(a * s - ox, b * s - oy) for a, b in pts],
                      fill=col + (alpha,))
        self._patch(min(xs), min(ys), max(xs), max(ys), fn)

    def rrect(self, x0, y0, x1, y1, rad, col):
        s = self.s
        self.d.rounded_rectangle([x0 * s, y0 * s, x1 * s - 1, y1 * s - 1],
                                 radius=rad * s, fill=col)

    def ring(self, x0, y0, x1, y1, col, w=1):
        s = self.s
        self.d.ellipse([x0 * s, y0 * s, x1 * s - 1, y1 * s - 1],
                       outline=col, width=max(1, int(round(w * s))))

    def glow(self, cx, cy, r, col, alpha=110):
        """A soft radial light spot (blurred disc, composited)."""
        s = self.s

        def fn(d, ox, oy):
            d.ellipse([(cx - r) * s - ox, (cy - r) * s - oy,
                       (cx + r) * s - ox, (cy + r) * s - oy],
                      fill=col + (alpha,))
        self._patch(cx - r, cy - r, cx + r, cy + r, fn, blur=r * 0.5)

    def shadow_rr(self, x0, y0, x1, y1, rad=5, blur=5.0, alpha=80, dy=3):
        """Soft drop shadow under a rounded rectangle."""
        s = self.s

        def fn(d, ox, oy):
            d.rounded_rectangle([x0 * s - ox, (y0 + dy) * s - oy,
                                 x1 * s - ox, (y1 + dy) * s - oy],
                                radius=rad * s, fill=(8, 18, 32, alpha))
        self._patch(x0 - blur, y0, x1 + blur, y1 + dy + blur, fn, blur=blur)

    def shadow_ellipse(self, cx, cy, rx, ry, alpha=70, blur=3.0):
        """Soft elliptical ground shadow."""
        s = self.s

        def fn(d, ox, oy):
            d.ellipse([(cx - rx) * s - ox, (cy - ry) * s - oy,
                       (cx + rx) * s - ox, (cy + ry) * s - oy],
                      fill=(8, 14, 24, alpha))
        self._patch(cx - rx, cy - ry, cx + rx, cy + ry, fn, blur=blur)


class CanvasG:
    """Adapter over the stdlib Canvas (defined below). Rich effects are
    approximated with flat fills or skipped; layout is identical."""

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

    # -- rich effects, approximated ------------------------------------------
    def _amix(self, col, alpha):
        # No alpha in the stdlib canvas: pre-blend toward white.
        return _lerp((255, 255, 255), col, alpha / 255.0)

    def arect(self, x0, y0, x1, y1, col, alpha):
        self.rect(x0, y0, x1, y1, col if alpha >= 255 else self._amix(col, alpha))

    def aellipse(self, x0, y0, x1, y1, col, alpha):
        self.ellipse(x0, y0, x1, y1,
                     col if alpha >= 255 else self._amix(col, alpha))

    def apoly(self, pts, col, alpha):
        self.poly(pts, col if alpha >= 255 else self._amix(col, alpha))

    def rrect(self, x0, y0, x1, y1, rad, col):
        self.rect(x0, y0, x1, y1, col)

    def ring(self, x0, y0, x1, y1, col, w=1):
        self.ellipse(x0, y0, x1, y1, col)
        self.ellipse(x0 + w, y0 + w, x1 - w, y1 - w, PAPER)

    def glow(self, cx, cy, r, col, alpha=110):
        pass  # no glow in the fallback

    def shadow_rr(self, x0, y0, x1, y1, rad=5, blur=5.0, alpha=80, dy=3):
        self.rect(x0 + 1, y0 + dy, x1 + 1, y1 + dy, (3, 7, 14))

    def shadow_ellipse(self, cx, cy, rx, ry, alpha=70, blur=3.0):
        self.ellipse(cx - rx, cy - ry, cx + rx, cy + ry, (4, 9, 18))


# ---------------------------------------------------------------------------
# Scenes: rich, shaded, dimensional illustrations inside a card's scene box
# (x, y, w, h). All geometry stays inside the box; coordinates are fractions
# of the box. Layered gradients, light/top/side faces, soft shadows, glows,
# reflections and small data details — all procedural, all deterministic.
# ---------------------------------------------------------------------------
def _fx(x, w, f):
    return x + f * w


def _fy(y, h, f):
    return y + f * h


def _box3d(g, x, y, w, h, d, top, front, side):
    """A box with a front face, a top face slanting up-right by d, and a
    right side face — the basic dimensional building block."""
    g.rect(x, y, x + w, y + h, front)
    g.poly([(x, y), (x + d, y - d), (x + w + d, y - d), (x + w, y)], top)
    g.poly([(x + w, y), (x + w + d, y - d), (x + w + d, y + h - d),
            (x + w, y + h)], side)


def _cloud(g, cx, cy, s, col, alpha=255):
    """A puffy cloud from overlapping ellipses (s = overall width)."""
    g.aellipse(cx - 0.50 * s, cy - 0.16 * s, cx + 0.50 * s, cy + 0.16 * s, col, alpha)
    g.aellipse(cx - 0.34 * s, cy - 0.28 * s, cx + 0.04 * s, cy + 0.08 * s, col, alpha)
    g.aellipse(cx - 0.04 * s, cy - 0.33 * s, cx + 0.34 * s, cy + 0.06 * s, col, alpha)
    g.aellipse(cx + 0.12 * s, cy - 0.24 * s, cx + 0.52 * s, cy + 0.10 * s, col, alpha)


def _flame(g, cx, base, w, h):
    """Layered flame: outer orange, mid red-orange, gold heart, white core,
    with a glow at its base."""
    g.glow(cx, base - h * 0.35, w * 1.15, ORANGE, 90)
    g.poly([(cx - w / 2, base), (cx, base - h), (cx + w / 2, base)], ORANGE)
    g.poly([(cx - w * 0.32, base), (cx + w * 0.04, base - h * 0.72),
            (cx + w * 0.32, base)], (255, 106, 43))
    g.poly([(cx - w * 0.18, base), (cx, base - h * 0.45),
            (cx + w * 0.18, base)], GOLD)
    g.poly([(cx - w * 0.08, base), (cx, base - h * 0.26),
            (cx + w * 0.08, base)], (255, 244, 214))


def _smoke(g, cx, cy, s, col=(168, 172, 180)):
    """A drifting smoke plume: ellipses growing and fading upward."""
    for i, (dx, dy, sc, a) in enumerate([(0.0, 0.0, 0.55, 150),
                                         (0.16, -0.22, 0.75, 115),
                                         (0.36, -0.46, 0.95, 80),
                                         (0.58, -0.70, 1.15, 50)]):
        g.aellipse(cx + (dx - sc / 2) * s, cy + (dy - sc * 0.22) * s,
                   cx + (dx + sc / 2) * s, cy + (dy + sc * 0.22) * s, col, a)


def scene_storm(g, T, x, y, w, h):
    # night storm sky, deep blue gradient with a moonlit break
    g.vgrad(x, y, x + w, y + h, (24, 38, 72), (8, 14, 30))
    g.glow(_fx(x, w, 0.16), _fy(y, h, 0.30), w * 0.10, (170, 195, 235), 70)
    g.ellipse(_fx(x, w, 0.10), _fy(y, h, 0.05), _fx(x, w, 0.20), _fy(y, h, 0.26), (216, 228, 244))
    g.aellipse(_fx(x, w, 0.115), _fy(y, h, 0.07), _fx(x, w, 0.155), _fy(y, h, 0.16), (188, 204, 226), 120)
    # layered storm clouds, dark bellies with lit tops
    _cloud(g, _fx(x, w, 0.30), _fy(y, h, 0.44), w * 0.52, (52, 64, 92))
    _cloud(g, _fx(x, w, 0.32), _fy(y, h, 0.38), w * 0.46, (86, 100, 128), 160)
    _cloud(g, _fx(x, w, 0.78), _fy(y, h, 0.41), w * 0.44, (44, 56, 84))
    _cloud(g, _fx(x, w, 0.80), _fy(y, h, 0.36), w * 0.38, (74, 88, 116), 150)
    # rain streaks
    for i in range(18):
        rx = x + (i * 23) % max(10, int(w * 0.92))
        ry = y + h * 0.34 + (i * 13) % max(6, int(h * 0.30))
        g.line([(rx, ry), (rx - 3, ry + 8)], (148, 170, 205), 1)
    # lightning: pale halo bolt behind, gold bolt in front, glow at the core
    bolt = [(0.55, 0.14), (0.45, 0.50), (0.52, 0.50), (0.42, 0.90),
            (0.64, 0.42), (0.55, 0.42), (0.66, 0.14)]
    g.glow(_fx(x, w, 0.53), _fy(y, h, 0.48), w * 0.13, (255, 214, 90), 120)
    g.poly([(_fx(x, w, a + 0.012), _fy(y, h, b)) for a, b in bolt], (255, 236, 170))
    g.poly([(_fx(x, w, a), _fy(y, h, b)) for a, b in bolt], GOLD)
    # houses as dark 3D blocks with lit windows; wet ground sheen below
    g.rect(x, _fy(y, h, 0.80), x + w, y + h, (6, 10, 20))
    g.line([(x, _fy(y, h, 0.815)), (x + w, _fy(y, h, 0.815))], (64, 88, 122), 1)
    _box3d(g, _fx(x, w, 0.03), _fy(y, h, 0.62), w * 0.20, h * 0.20, w * 0.03,
           (26, 34, 52), (16, 22, 38), (10, 15, 26))
    _box3d(g, _fx(x, w, 0.68), _fy(y, h, 0.66), w * 0.17, h * 0.16, w * 0.03,
           (26, 34, 52), (16, 22, 38), (10, 15, 26))
    for a, b in [(0.07, 0.68), (0.14, 0.68), (0.72, 0.71)]:
        g.rect(_fx(x, w, a), _fy(y, h, b), _fx(x, w, a + 0.035), _fy(y, h, b + 0.08), (255, 205, 110))
    g.arect(_fx(x, w, 0.06), _fy(y, h, 0.84), _fx(x, w, 0.20), _fy(y, h, 0.88), (255, 205, 110), 46)
    # tilted power pole with crossarm and a sagging wire
    ink = (4, 7, 13)
    g.line([(_fx(x, w, 0.86), _fy(y, h, 1.0)), (_fx(x, w, 0.80), _fy(y, h, 0.30))], ink, 4)
    g.line([(_fx(x, w, 0.70), _fy(y, h, 0.38)), (_fx(x, w, 0.90), _fy(y, h, 0.33))], ink, 3)
    g.line([(_fx(x, w, 0.05), _fy(y, h, 1.0)), (_fx(x, w, 0.05), _fy(y, h, 0.36))], ink, 4)
    g.line([(_fx(x, w, 0.05), _fy(y, h, 0.38)), (_fx(x, w, 0.40), _fy(y, h, 0.52)),
            (_fx(x, w, 0.76), _fy(y, h, 0.40))], (110, 132, 165), 1)


def scene_gaza(g, T, x, y, w, h):
    # dusk: ember horizon under a violet sky, low sun glow
    g.vgrad(x, y, x + w, y + h, (58, 44, 78), (196, 106, 70))
    g.vgrad(x, _fy(y, h, 0.62), x + w, y + h, (196, 106, 70), (94, 52, 52))
    g.glow(_fx(x, w, 0.80), _fy(y, h, 0.52), w * 0.16, (255, 176, 102), 130)
    g.ellipse(_fx(x, w, 0.74), _fy(y, h, 0.40), _fx(x, w, 0.88), _fy(y, h, 0.62), (244, 196, 138))
    # smoke plumes behind the skyline
    _smoke(g, _fx(x, w, 0.30), _fy(y, h, 0.42), w * 0.30, (120, 108, 116))
    _smoke(g, _fx(x, w, 0.62), _fy(y, h, 0.36), w * 0.24, (132, 120, 124))
    # skyline of shaded blocks, nearer = darker, with lit windows
    blocks = [(0.00, 0.52, 0.17, 0.30), (0.18, 0.42, 0.15, 0.40), (0.34, 0.56, 0.18, 0.26),
              (0.53, 0.46, 0.16, 0.36), (0.70, 0.54, 0.15, 0.28), (0.86, 0.44, 0.14, 0.38)]
    for a, b, bw_, bh in blocks:
        bx, by = _fx(x, w, a), _fy(y, h, b)
        _box3d(g, bx, by, w * bw_, h * bh, w * 0.025,
               (52, 44, 58), (34, 29, 42), (24, 20, 32))
    wins = [(0.04, 0.60), (0.09, 0.72), (0.22, 0.52), (0.27, 0.66), (0.38, 0.64),
            (0.44, 0.74), (0.57, 0.56), (0.62, 0.68), (0.74, 0.62), (0.90, 0.54),
            (0.94, 0.68), (0.05, 0.84), (0.59, 0.80), (0.76, 0.76)]
    for a, b in wins:
        g.rect(_fx(x, w, a), _fy(y, h, b), _fx(x, w, a + 0.028), _fy(y, h, b + 0.075), (255, 209, 120))
    # a distant fire glow between blocks, rubble line at the base
    g.glow(_fx(x, w, 0.50), _fy(y, h, 0.86), w * 0.07, (255, 130, 60), 110)
    g.rect(x, _fy(y, h, 0.97), x + w, y + h, (16, 13, 20))
    for i in range(7):
        rx = 0.04 + i * 0.14
        g.poly([(_fx(x, w, rx), _fy(y, h, 1.0)), (_fx(x, w, rx + 0.03), _fy(y, h, 0.955)),
                (_fx(x, w, rx + 0.07), _fy(y, h, 1.0))], (26, 22, 30))


def scene_nz(g, T, x, y, w, h):
    # deep dusk: navy gradient sky, moon glow, parliament in navy shades
    g.vgrad(x, y, x + w, y + h, (14, 28, 56), (44, 70, 110))
    g.vgrad(x, _fy(y, h, 0.55), x + w, _fy(y, h, 0.82), (44, 70, 110), (70, 96, 130))
    g.glow(_fx(x, w, 0.88), _fy(y, h, 0.14), w * 0.11, (190, 212, 242), 90)
    g.ellipse(_fx(x, w, 0.845), _fy(y, h, 0.05), _fx(x, w, 0.925), _fy(y, h, 0.21), (216, 228, 244))
    g.aellipse(_fx(x, w, 0.855), _fy(y, h, 0.065), _fx(x, w, 0.89), _fy(y, h, 0.14), (168, 188, 216), 130)
    _cloud(g, _fx(x, w, 0.20), _fy(y, h, 0.14), w * 0.30, (40, 58, 88), 220)
    _cloud(g, _fx(x, w, 0.62), _fy(y, h, 0.10), w * 0.22, (50, 70, 102), 170)
    # dark lawn with a moonlit path
    g.vgrad(x, _fy(y, h, 0.80), x + w, y + h, (22, 52, 34), (14, 36, 24))
    g.apoly([(_fx(x, w, 0.44), _fy(y, h, 1.0)), (_fx(x, w, 0.56), _fy(y, h, 1.0)),
             (_fx(x, w, 0.52), _fy(y, h, 0.86)), (_fx(x, w, 0.48), _fy(y, h, 0.86))],
            (150, 168, 190), 110)
    # parliament: navy-shaded dome and body, columns, lit windows, steps
    wall = (36, 56, 86)
    trim = (62, 88, 122)
    shade = (24, 40, 64)
    g.shadow_ellipse(_fx(x, w, 0.50), _fy(y, h, 0.90), w * 0.30, h * 0.05, 70)
    g.ellipse(_fx(x, w, 0.385), _fy(y, h, 0.13), _fx(x, w, 0.615), _fy(y, h, 0.39), trim)
    g.aellipse(_fx(x, w, 0.50), _fy(y, h, 0.13), _fx(x, w, 0.615), _fy(y, h, 0.39), shade, 120)
    g.rect(_fx(x, w, 0.475), _fy(y, h, 0.03), _fx(x, w, 0.525), _fy(y, h, 0.15), trim)
    g.ellipse(_fx(x, w, 0.478), _fy(y, h, 0.015), _fx(x, w, 0.522), _fy(y, h, 0.05), GOLD)
    g.glow(_fx(x, w, 0.50), _fy(y, h, 0.60), w * 0.20, (255, 205, 110), 40)
    _box3d(g, _fx(x, w, 0.28), _fy(y, h, 0.36), w * 0.40, h * 0.44, w * 0.035,
           trim, wall, shade)
    for i in range(5):
        cx = 0.325 + i * 0.082
        g.rect(_fx(x, w, cx), _fy(y, h, 0.44), _fx(x, w, cx + 0.042), _fy(y, h, 0.74), (52, 76, 108))
        g.rect(_fx(x, w, cx + 0.042), _fy(y, h, 0.44), _fx(x, w, cx + 0.052), _fy(y, h, 0.74), shade)
        g.rect(_fx(x, w, cx + 0.010), _fy(y, h, 0.52), _fx(x, w, cx + 0.032), _fy(y, h, 0.66), (255, 205, 110))
    g.rect(_fx(x, w, 0.24), _fy(y, h, 0.80), _fx(x, w, 0.76), _fy(y, h, 0.86), trim)
    g.rect(_fx(x, w, 0.20), _fy(y, h, 0.86), _fx(x, w, 0.80), _fy(y, h, 0.92), shade)
    # hemicycle of glowing seat dots along the front
    for i in range(9):
        cx = 0.10 + i * 0.10
        col = RED if i % 2 == 0 else BLUE
        g.glow(_fx(x, w, cx), _fy(y, h, 0.925), w * 0.035, col, 110)
        g.ellipse(_fx(x, w, cx - 0.016), _fy(y, h, 0.895), _fx(x, w, cx + 0.016), _fy(y, h, 0.955), col)
        g.ellipse(_fx(x, w, cx - 0.006), _fy(y, h, 0.905), _fx(x, w, cx + 0.006), _fy(y, h, 0.925), (240, 246, 255))


def scene_kuwait(g, T, x, y, w, h):
    # dusk desert: navy sky melting into an ember horizon, low sun
    g.vgrad(x, y, x + w, y + h, (22, 30, 58), (96, 54, 40))
    g.vgrad(x, _fy(y, h, 0.42), x + w, _fy(y, h, 0.74), (96, 54, 40), (228, 126, 56))
    g.glow(_fx(x, w, 0.85), _fy(y, h, 0.60), w * 0.15, (255, 160, 70), 120)
    g.ellipse(_fx(x, w, 0.795), _fy(y, h, 0.50), _fx(x, w, 0.915), _fy(y, h, 0.70), (255, 176, 92))
    # dunes as dark silhouettes with an ember rim along the far crest
    g.poly([(x, _fy(y, h, 0.78)), (_fx(x, w, 0.38), _fy(y, h, 0.64)),
            (_fx(x, w, 0.75), _fy(y, h, 0.78)), (x + w, _fy(y, h, 0.72)),
            (x + w, y + h), (x, y + h)], (78, 54, 42))
    g.poly([(x, _fy(y, h, 0.88)), (_fx(x, w, 0.45), _fy(y, h, 0.76)),
            (x + w, _fy(y, h, 0.86)), (x + w, y + h), (x, y + h)], (54, 38, 32))
    g.line([(x, _fy(y, h, 0.78)), (_fx(x, w, 0.38), _fy(y, h, 0.64)),
            (_fx(x, w, 0.75), _fy(y, h, 0.78))], (255, 158, 76), 1)
    # air-defence launcher: near-silhouette with ember rim light
    olive = (34, 36, 26)
    rim = (255, 170, 90)
    g.shadow_ellipse(_fx(x, w, 0.46), _fy(y, h, 0.90), w * 0.24, h * 0.05, 70)
    _box3d(g, _fx(x, w, 0.27), _fy(y, h, 0.66), w * 0.36, h * 0.15, w * 0.04,
           _shade(olive, 1.35), olive, _shade(olive, 0.7))
    g.poly([(_fx(x, w, 0.36), _fy(y, h, 0.68)), (_fx(x, w, 0.47), _fy(y, h, 0.30)),
            (_fx(x, w, 0.55), _fy(y, h, 0.33)), (_fx(x, w, 0.48), _fy(y, h, 0.68))],
           _shade(olive, 0.85))
    g.line([(_fx(x, w, 0.36), _fy(y, h, 0.68)), (_fx(x, w, 0.47), _fy(y, h, 0.30))], rim, 1)
    g.poly([(_fx(x, w, 0.475), _fy(y, h, 0.30)), (_fx(x, w, 0.545), _fy(y, h, 0.115)),
            (_fx(x, w, 0.575), _fy(y, h, 0.135)), (_fx(x, w, 0.53), _fy(y, h, 0.325))],
           (58, 60, 52))
    g.line([(_fx(x, w, 0.475), _fy(y, h, 0.30)), (_fx(x, w, 0.545), _fy(y, h, 0.115))], rim, 1)
    for wx_ in (0.335, 0.545):
        g.ellipse(_fx(x, w, wx_), _fy(y, h, 0.775), _fx(x, w, wx_ + 0.095), _fy(y, h, 0.925), (10, 10, 12))
        g.ellipse(_fx(x, w, wx_ + 0.028), _fy(y, h, 0.815), _fx(x, w, wx_ + 0.067), _fy(y, h, 0.885), (84, 80, 68))
    # drone silhouette with motion ticks
    dron = [(0.72, 0.14), (0.84, 0.20), (0.72, 0.26), (0.60, 0.20)]
    g.poly([(_fx(x, w, a), _fy(y, h, b)) for a, b in dron], (12, 12, 16))
    g.line([(_fx(x, w, 0.63), _fy(y, h, 0.10)), (_fx(x, w, 0.81), _fy(y, h, 0.10))], (12, 12, 16), 2)
    g.line([(_fx(x, w, 0.52), _fy(y, h, 0.20)), (_fx(x, w, 0.58), _fy(y, h, 0.20))], (216, 138, 74), 1)
    g.line([(_fx(x, w, 0.48), _fy(y, h, 0.26)), (_fx(x, w, 0.56), _fy(y, h, 0.26))], (216, 138, 74), 1)


def scene_hormuz(g, T, x, y, w, h):
    # bright strait: sky band, sandy coast, teal sea with sun glitter
    g.vgrad(x, y, x + w, _fy(y, h, 0.30), (140, 196, 235), (196, 228, 244))
    g.vgrad(x, _fy(y, h, 0.30), x + w, y + h, (24, 116, 168), (10, 58, 104))
    g.glow(_fx(x, w, 0.13), _fy(y, h, 0.13), w * 0.09, (255, 240, 190), 120)
    g.ellipse(_fx(x, w, 0.09), _fy(y, h, 0.04), _fx(x, w, 0.17), _fy(y, h, 0.22), (255, 244, 200))
    # coast headland, top-left, with a shaded cliff face
    g.poly([(x, y), (_fx(x, w, 0.38), y), (_fx(x, w, 0.30), _fy(y, h, 0.20)),
            (_fx(x, w, 0.16), _fy(y, h, 0.34)), (x, _fy(y, h, 0.40))], (238, 208, 152))
    g.poly([(x, _fy(y, h, 0.40)), (_fx(x, w, 0.16), _fy(y, h, 0.34)),
            (_fx(x, w, 0.20), _fy(y, h, 0.44)), (x, _fy(y, h, 0.50))], (206, 172, 118))
    # dotted shipping route across the strait
    for i in range(6):
        fx_ = 0.30 + i * 0.115
        fy_ = 0.46 + 0.05 * math.sin(i * 1.1)
        g.ellipse(_fx(x, w, fx_ - 0.008), _fy(y, h, fy_ - 0.02), _fx(x, w, fx_ + 0.008), _fy(y, h, fy_ + 0.02), (190, 226, 245))
    # tanker: shaded hull, deck, container boxes, bridge, funnel, smoke wisp
    g.shadow_ellipse(_fx(x, w, 0.58), _fy(y, h, 0.78), w * 0.32, h * 0.045, 60)
    g.poly([(_fx(x, w, 0.27), _fy(y, h, 0.52)), (_fx(x, w, 0.90), _fy(y, h, 0.52)),
            (_fx(x, w, 0.85), _fy(y, h, 0.70)), (_fx(x, w, 0.33), _fy(y, h, 0.70))], (172, 34, 46))
    g.rect(_fx(x, w, 0.315), _fy(y, h, 0.655), _fx(x, w, 0.865), _fy(y, h, 0.70), (110, 20, 30))
    g.rect(_fx(x, w, 0.33), _fy(y, h, 0.455), _fx(x, w, 0.84), _fy(y, h, 0.52), (206, 211, 219))
    conts = [(0.36, (196, 84, 60)), (0.455, (64, 110, 178)), (0.55, (58, 148, 110))]
    for fx_, cc in conts:
        _box3d(g, _fx(x, w, fx_), _fy(y, h, 0.375), w * 0.085, h * 0.085, w * 0.014,
               _shade(cc, 1.3), cc, _shade(cc, 0.7))
    g.rect(_fx(x, w, 0.665), _fy(y, h, 0.27), _fx(x, w, 0.735), _fy(y, h, 0.455), (226, 230, 236))
    g.rect(_fx(x, w, 0.665), _fy(y, h, 0.27), _fx(x, w, 0.735), _fy(y, h, 0.315), (120, 168, 205))
    g.rect(_fx(x, w, 0.745), _fy(y, h, 0.315), _fx(x, w, 0.775), _fy(y, h, 0.455), (44, 48, 56))
    _smoke(g, _fx(x, w, 0.76), _fy(y, h, 0.30), w * 0.10, (210, 214, 220))
    # hull reflection and wake foam
    g.apoly([(_fx(x, w, 0.35), _fy(y, h, 0.72)), (_fx(x, w, 0.83), _fy(y, h, 0.72)),
             (_fx(x, w, 0.78), _fy(y, h, 0.80)), (_fx(x, w, 0.40), _fy(y, h, 0.80))],
            (172, 34, 46), 52)
    for f, ln in [(0.755, 0.30), (0.815, 0.22), (0.875, 0.15)]:
        g.line([(_fx(x, w, 0.26), _fy(y, h, f)), (_fx(x, w, 0.26 + ln), _fy(y, h, f))], (178, 214, 236), 1)
    # naval mine with spikes and a glint, right
    cx, cy = _fx(x, w, 0.925), _fy(y, h, 0.60)
    r = max(4.0, w * 0.042)
    for a in range(0, 360, 45):
        rad = math.radians(a)
        g.line([(cx, cy), (cx + (r + 4) * math.cos(rad), cy + (r + 4) * math.sin(rad))], (20, 26, 34), 2)
    g.ellipse(cx - r, cy - r, cx + r, cy + r, (24, 30, 40))
    g.ellipse(cx - r * 0.55, cy - r * 0.62, cx - r * 0.05, cy - r * 0.12, (150, 165, 185))


def scene_brent(g, T, x, y, w, h):
    # dark trading-floor backdrop with a glowing gold chart
    g.vgrad(x, y, x + w, y + h, (13, 30, 54), (7, 15, 30))
    for f in (0.26, 0.50, 0.74):
        g.line([(x, _fy(y, h, f)), (x + w, _fy(y, h, f))], (34, 56, 84), 1)
    for f in (0.52, 0.68, 0.84):
        g.line([(_fx(x, w, f), y), (_fx(x, w, f), y + h)], (26, 44, 68), 1)
    # oil barrels as shaded cylinders with ring bands and highlights
    for fx_ in (0.06, 0.185, 0.31):
        bx, bw_ = _fx(x, w, fx_), w * 0.105
        by, bh = _fy(y, h, 0.60), h * 0.36
        g.shadow_ellipse(bx + bw_ / 2, _fy(y, h, 0.965), bw_ * 0.55, h * 0.03, 60)
        g.rect(bx, by, bx + bw_, by + bh, (52, 82, 110))
        g.rect(bx, by, bx + bw_ * 0.38, by + bh, (72, 106, 138))
        g.rect(bx + bw_ * 0.80, by, bx + bw_, by + bh, (34, 56, 80))
        g.ellipse(bx, by - h * 0.035, bx + bw_, by + h * 0.035, (92, 128, 158))
        for rf in (0.30, 0.62):
            g.rect(bx, by + bh * rf, bx + bw_, by + bh * rf + 1.6, (30, 48, 70))
        g.line([(bx + bw_ * 0.16, by + h * 0.03), (bx + bw_ * 0.16, by + bh - 2)], (140, 175, 200), 1)
    # glowing area chart: soft gold fill, halo line, core line, data dots
    pts = [(0.50, 0.84), (0.615, 0.65), (0.705, 0.71), (0.83, 0.43), (0.945, 0.25)]
    P = [(_fx(x, w, a), _fy(y, h, b)) for a, b in pts]
    g.apoly(P + [(_fx(x, w, 0.945), y + h), (_fx(x, w, 0.50), y + h)], GOLD, 34)
    g.glow(P[-1][0], P[-1][1], w * 0.075, GOLD, 130)
    g.line(P, (255, 176, 32), 5)
    g.line(P, GOLD, 3)
    g.line(P, (255, 226, 140), 1)
    for px_, py_ in P:
        g.ellipse(px_ - 2.6, py_ - 2.6, px_ + 2.6, py_ + 2.6, (255, 214, 96))
        g.ellipse(px_ - 1.2, py_ - 1.2, px_ + 1.2, py_ + 1.2, (255, 244, 200))
    g.poly([(_fx(x, w, 0.945), _fy(y, h, 0.25)), (_fx(x, w, 0.875), _fy(y, h, 0.27)),
            (_fx(x, w, 0.93), _fy(y, h, 0.355))], GOLD)


def scene_ebola(g, T, x, y, w, h):
    # savanna dusk: slate sky over an ember horizon, dusky green ground
    g.vgrad(x, y, x + w, _fy(y, h, 0.72), (52, 68, 102), (198, 128, 82))
    g.vgrad(x, _fy(y, h, 0.72), x + w, y + h, (46, 78, 42), (26, 48, 26))
    g.glow(_fx(x, w, 0.90), _fy(y, h, 0.55), w * 0.11, (255, 170, 90), 110)
    g.ellipse(_fx(x, w, 0.862), _fy(y, h, 0.47), _fx(x, w, 0.942), _fy(y, h, 0.63), (255, 192, 112))
    # clinic tent: dusk canvas walls, shaded roof, bold red cross
    g.shadow_ellipse(_fx(x, w, 0.35), _fy(y, h, 0.90), w * 0.26, h * 0.045, 65)
    g.rect(_fx(x, w, 0.14), _fy(y, h, 0.52), _fx(x, w, 0.52), _fy(y, h, 0.88), (216, 205, 188))
    g.poly([(_fx(x, w, 0.52), _fy(y, h, 0.52)), (_fx(x, w, 0.60), _fy(y, h, 0.46)),
            (_fx(x, w, 0.60), _fy(y, h, 0.88)), (_fx(x, w, 0.52), _fy(y, h, 0.88))], (188, 176, 158))
    g.poly([(_fx(x, w, 0.09), _fy(y, h, 0.52)), (_fx(x, w, 0.33), _fy(y, h, 0.25)),
            (_fx(x, w, 0.57), _fy(y, h, 0.52))], (226, 216, 198))
    g.poly([(_fx(x, w, 0.33), _fy(y, h, 0.25)), (_fx(x, w, 0.57), _fy(y, h, 0.52)),
            (_fx(x, w, 0.65), _fy(y, h, 0.46)), (_fx(x, w, 0.41), _fy(y, h, 0.25))], (172, 160, 142))
    g.rect(_fx(x, w, 0.315), _fy(y, h, 0.575), _fx(x, w, 0.365), _fy(y, h, 0.755), RED)
    g.rect(_fx(x, w, 0.29), _fy(y, h, 0.63), _fx(x, w, 0.39), _fy(y, h, 0.70), RED)
    g.rect(_fx(x, w, 0.44), _fy(y, h, 0.62), _fx(x, w, 0.50), _fy(y, h, 0.88), (74, 66, 56))
    # acacia tree: dark trunk, dusky layered canopy
    g.shadow_ellipse(_fx(x, w, 0.81), _fy(y, h, 0.90), w * 0.13, h * 0.04, 60)
    g.line([(_fx(x, w, 0.81), _fy(y, h, 0.90)), (_fx(x, w, 0.81), _fy(y, h, 0.52))], (62, 46, 32), 4)
    g.line([(_fx(x, w, 0.81), _fy(y, h, 0.60)), (_fx(x, w, 0.69), _fy(y, h, 0.44))], (62, 46, 32), 2)
    g.line([(_fx(x, w, 0.81), _fy(y, h, 0.60)), (_fx(x, w, 0.93), _fy(y, h, 0.44))], (62, 46, 32), 2)
    g.ellipse(_fx(x, w, 0.60), _fy(y, h, 0.30), _fx(x, w, 1.0), _fy(y, h, 0.52), (40, 78, 40))
    g.ellipse(_fx(x, w, 0.65), _fy(y, h, 0.26), _fx(x, w, 0.95), _fy(y, h, 0.44), (54, 98, 50))
    # grass tufts
    for i in range(8):
        gx = 0.05 + i * 0.12
        g.line([(_fx(x, w, gx), _fy(y, h, 0.97)), (_fx(x, w, gx - 0.008), _fy(y, h, 0.90))], (38, 80, 38), 1)
        g.line([(_fx(x, w, gx), _fy(y, h, 0.97)), (_fx(x, w, gx + 0.010), _fy(y, h, 0.905))], (38, 80, 38), 1)


def scene_nfl(g, T, x, y, w, h):
    # floodlit night stadium: glowing bowl, striped field, crowd speckle
    g.vgrad(x, y, x + w, y + h, (13, 24, 52), (6, 11, 24))
    for fx_ in (0.10, 0.90):
        g.glow(_fx(x, w, fx_), _fy(y, h, 0.10), w * 0.085, (220, 235, 255), 130)
    g.ellipse(_fx(x, w, 0.02), _fy(y, h, 0.14), _fx(x, w, 0.98), _fy(y, h, 1.0), (172, 184, 204))
    g.ellipse(_fx(x, w, 0.055), _fy(y, h, 0.20), _fx(x, w, 0.945), _fy(y, h, 0.97), (128, 140, 162))
    # crowd: deterministic speckle in the bowl ring
    for i in range(90):
        fx_ = 0.07 + 0.86 * ((i * 37) % 100) / 100.0
        fy_ = 0.235 + 0.10 * ((i * 53) % 100) / 100.0
        cc = [(255, 209, 120), (160, 190, 235), (240, 240, 245), (255, 150, 130)][i % 4]
        g.rect(_fx(x, w, fx_), _fy(y, h, fy_), _fx(x, w, fx_) + 1.6, _fy(y, h, fy_) + 1.6, cc)
    # field with mow stripes and yard lines
    g.ellipse(_fx(x, w, 0.14), _fy(y, h, 0.34), _fx(x, w, 0.86), _fy(y, h, 0.94), (22, 138, 72))
    g.ellipse(_fx(x, w, 0.20), _fy(y, h, 0.40), _fx(x, w, 0.80), _fy(y, h, 0.90), (28, 156, 82))
    for f in (0.335, 0.455, 0.575, 0.695):
        g.line([(_fx(x, w, f), _fy(y, h, 0.44)), (_fx(x, w, f), _fy(y, h, 0.86))], (232, 246, 236), 1)
    g.ring(_fx(x, w, 0.44), _fy(y, h, 0.52), _fx(x, w, 0.56), _fy(y, h, 0.78), (232, 246, 236), 1)
    # floodlight pylons and heads
    for fx_ in (0.075, 0.865):
        g.line([(_fx(x, w, fx_ + 0.028), _fy(y, h, 0.30)), (_fx(x, w, fx_ + 0.028), _fy(y, h, 0.10))], (150, 162, 182), 2)
        g.rrect(_fx(x, w, fx_), _fy(y, h, 0.015), _fx(x, w, fx_ + 0.06), _fy(y, h, 0.105), 2, (240, 246, 252))
    # the ball: shaded, with a white stripe and a highlight
    g.shadow_ellipse(_fx(x, w, 0.50), _fy(y, h, 0.80), w * 0.045, h * 0.03, 60)
    g.ellipse(_fx(x, w, 0.462), _fy(y, h, 0.60), _fx(x, w, 0.538), _fy(y, h, 0.76), (156, 94, 52))
    g.aellipse(_fx(x, w, 0.462), _fy(y, h, 0.60), _fx(x, w, 0.50), _fy(y, h, 0.76), (110, 62, 34), 130)
    g.rect(_fx(x, w, 0.494), _fy(y, h, 0.615), _fx(x, w, 0.506), _fy(y, h, 0.745), (245, 245, 245))
    g.ellipse(_fx(x, w, 0.478), _fy(y, h, 0.625), _fx(x, w, 0.50), _fy(y, h, 0.665), (216, 160, 110))


def scene_eu(g, T, x, y, w, h):
    # morning over Brussels: gradient sky, glassy summit block, EU flag
    g.vgrad(x, y, x + w, y + h, (148, 190, 232), (226, 240, 250))
    g.glow(_fx(x, w, 0.10), _fy(y, h, 0.12), w * 0.09, (255, 240, 190), 100)
    _cloud(g, _fx(x, w, 0.30), _fy(y, h, 0.12), w * 0.26, (255, 255, 255), 210)
    # plaza
    g.rect(x, _fy(y, h, 0.90), x + w, y + h, (168, 176, 188))
    g.line([(x, _fy(y, h, 0.905)), (x + w, _fy(y, h, 0.905))], (140, 150, 164), 1)
    # summit building: 3D block, glass window grid with lit panes
    g.shadow_ellipse(_fx(x, w, 0.31), _fy(y, h, 0.93), w * 0.30, h * 0.04, 50)
    _box3d(g, _fx(x, w, 0.05), _fy(y, h, 0.30), w * 0.50, h * 0.62, w * 0.04,
           (168, 180, 196), (188, 198, 212), (150, 162, 178))
    g.rect(_fx(x, w, 0.05), _fy(y, h, 0.245), _fx(x, w, 0.59), _fy(y, h, 0.30), (140, 152, 170))
    for r in range(3):
        for cix in range(5):
            wx = 0.09 + cix * 0.093
            wy = 0.375 + r * 0.175
            lit = (r * 5 + cix) % 4 == 1
            g.rect(_fx(x, w, wx), _fy(y, h, wy), _fx(x, w, wx + 0.058), _fy(y, h, wy + 0.105),
                   (255, 224, 150) if lit else (228, 238, 248))
            g.line([(_fx(x, w, wx), _fy(y, h, wy)), (_fx(x, w, wx + 0.058), _fy(y, h, wy))], (250, 252, 255), 1)
    # EU flag: pole, waving shaded field, circle of gold stars
    g.line([(_fx(x, w, 0.76), _fy(y, h, 0.06)), (_fx(x, w, 0.76), _fy(y, h, 0.94))], (52, 62, 78), 2)
    g.ellipse(_fx(x, w, 0.745), _fy(y, h, 0.03), _fx(x, w, 0.775), _fy(y, h, 0.075), GOLD)
    flag = [(_fx(x, w, 0.76), _fy(y, h, 0.08)), (_fx(x, w, 0.86), _fy(y, h, 0.05)),
            (_fx(x, w, 0.99), _fy(y, h, 0.10)), (_fx(x, w, 0.99), _fy(y, h, 0.42)),
            (_fx(x, w, 0.87), _fy(y, h, 0.38)), (_fx(x, w, 0.76), _fy(y, h, 0.44))]
    g.poly(flag, BLUE)
    g.apoly([(_fx(x, w, 0.845), _fy(y, h, 0.062)), (_fx(x, w, 0.885), _fy(y, h, 0.075)),
             (_fx(x, w, 0.885), _fy(y, h, 0.385)), (_fx(x, w, 0.845), _fy(y, h, 0.40))],
            (20, 60, 180), 90)
    ccx, ccy = _fx(x, w, 0.875), _fy(y, h, 0.245)
    rr = w * 0.072
    for i in range(12):
        rad = math.radians(i * 30 - 90)
        sx, sy = ccx + rr * math.cos(rad), ccy + rr * math.sin(rad)
        g.ellipse(sx - 1.7, sy - 1.7, sx + 1.7, sy + 1.7, GOLD)
    # two small trees on the plaza
    for fx_ in (0.63, 0.70):
        g.line([(_fx(x, w, fx_), _fy(y, h, 0.94)), (_fx(x, w, fx_), _fy(y, h, 0.82))], (96, 76, 54), 2)
        g.ellipse(_fx(x, w, fx_ - 0.035), _fy(y, h, 0.68), _fx(x, w, fx_ + 0.035), _fy(y, h, 0.84), (88, 156, 84))


def scene_bangkok(g, T, x, y, w, h):
    # night refinery: silhouetted towers and tank, lit windows, big flame
    g.vgrad(x, y, x + w, y + h, (10, 18, 36), (28, 34, 50))
    g.glow(_fx(x, w, 0.14), _fy(y, h, 0.28), w * 0.13, (255, 140, 60), 110)
    _smoke(g, _fx(x, w, 0.55), _fy(y, h, 0.16), w * 0.34, (100, 104, 116))
    g.rect(x, _fy(y, h, 0.90), x + w, y + h, (22, 24, 32))
    g.arect(_fx(x, w, 0.06), _fy(y, h, 0.905), _fx(x, w, 0.30), _fy(y, h, 0.94), (255, 150, 70), 60)
    dark = (28, 33, 45)

    def tower(fx_, fw, top, base):
        bx = _fx(x, w, fx_)
        g.rect(bx, _fy(y, h, top), bx + w * fw, _fy(y, h, base), dark)
        g.rect(bx, _fy(y, h, top), bx + w * fw * 0.34, _fy(y, h, base), (48, 57, 74))
        g.ellipse(bx, _fy(y, h, top) - h * 0.03, bx + w * fw, _fy(y, h, top) + h * 0.03, (60, 69, 86))
        for rf in (0.3, 0.55, 0.8):
            g.line([(bx, _fy(y, h, top + (base - top) * rf)),
                    (bx + w * fw, _fy(y, h, top + (base - top) * rf))], (16, 20, 28), 1)
        # lit windows down the tower's lit face, red beacon on top
        for k in range(3):
            wy = top + (base - top) * (0.22 + 0.26 * k)
            g.rect(bx + w * fw * 0.12, _fy(y, h, wy), bx + w * fw * 0.30, _fy(y, h, wy + 0.055), (255, 205, 110))
        g.glow(bx + w * fw / 2, _fy(y, h, top) - h * 0.045, w * 0.02, (255, 90, 90), 120)
        g.ellipse(bx + w * fw / 2 - 1.5, _fy(y, h, top) - h * 0.045 - 1.5,
                  bx + w * fw / 2 + 1.5, _fy(y, h, top) - h * 0.045 + 1.5, (255, 110, 110))

    tower(0.09, 0.10, 0.34, 0.94)
    tower(0.25, 0.085, 0.24, 0.94)
    tower(0.40, 0.05, 0.42, 0.94)
    g.line([(_fx(x, w, 0.19), _fy(y, h, 0.52)), (_fx(x, w, 0.45), _fy(y, h, 0.52))], dark, 3)
    g.line([(_fx(x, w, 0.19), _fy(y, h, 0.60)), (_fx(x, w, 0.45), _fy(y, h, 0.60))], (52, 60, 76), 2)
    # storage tank: shaded cylinder, domed top, lit portholes
    g.shadow_ellipse(_fx(x, w, 0.68), _fy(y, h, 0.945), w * 0.24, h * 0.035, 65)
    g.rect(_fx(x, w, 0.46), _fy(y, h, 0.56), _fx(x, w, 0.90), _fy(y, h, 0.94), (42, 49, 63))
    g.rect(_fx(x, w, 0.46), _fy(y, h, 0.56), _fx(x, w, 0.56), _fy(y, h, 0.94), (64, 74, 92))
    g.rect(_fx(x, w, 0.82), _fy(y, h, 0.56), _fx(x, w, 0.90), _fy(y, h, 0.94), (26, 31, 41))
    g.ellipse(_fx(x, w, 0.46), _fy(y, h, 0.50), _fx(x, w, 0.90), _fy(y, h, 0.63), (76, 86, 104))
    for k in range(4):
        px_ = 0.50 + k * 0.095
        g.ellipse(_fx(x, w, px_), _fy(y, h, 0.70), _fx(x, w, px_ + 0.026), _fy(y, h, 0.755), (255, 205, 110))
    # larger layered flame on the first tower, with an extra glow
    g.glow(_fx(x, w, 0.14), _fy(y, h, 0.24), w * 0.085, (255, 150, 60), 120)
    _flame(g, _fx(x, w, 0.14), _fy(y, h, 0.335), w * 0.105, h * 0.32)


def scene_korea(g, T, x, y, w, h):
    # night at the central bank: navy pediment and columns, lit windows
    g.vgrad(x, y, x + w, y + h, (12, 24, 46), (30, 48, 78))
    g.glow(_fx(x, w, 0.92), _fy(y, h, 0.10), w * 0.09, (190, 208, 238), 80)
    g.ellipse(_fx(x, w, 0.885), _fy(y, h, 0.03), _fx(x, w, 0.945), _fy(y, h, 0.17), (208, 222, 240))
    _cloud(g, _fx(x, w, 0.18), _fy(y, h, 0.10), w * 0.24, (42, 58, 86), 190)
    wall = (32, 50, 76)
    shade = (20, 34, 54)
    g.shadow_ellipse(_fx(x, w, 0.34), _fy(y, h, 0.965), w * 0.32, h * 0.035, 60)
    _box3d(g, _fx(x, w, 0.07), _fy(y, h, 0.40), w * 0.52, h * 0.50, w * 0.03,
           shade, wall, (24, 40, 62))
    g.poly([(_fx(x, w, 0.05), _fy(y, h, 0.40)), (_fx(x, w, 0.34), _fy(y, h, 0.21)),
            (_fx(x, w, 0.63), _fy(y, h, 0.40))], shade)
    g.poly([(_fx(x, w, 0.05), _fy(y, h, 0.40)), (_fx(x, w, 0.34), _fy(y, h, 0.21)),
            (_fx(x, w, 0.40), _fy(y, h, 0.40))], (48, 68, 98))
    g.glow(_fx(x, w, 0.34), _fy(y, h, 0.315), w * 0.05, GOLD, 110)
    g.ellipse(_fx(x, w, 0.315), _fy(y, h, 0.285), _fx(x, w, 0.365), _fy(y, h, 0.345), GOLD)
    for i in range(4):
        cx = 0.125 + i * 0.118
        g.rect(_fx(x, w, cx), _fy(y, h, 0.46), _fx(x, w, cx + 0.055), _fy(y, h, 0.85), (46, 68, 100))
        g.rect(_fx(x, w, cx + 0.038), _fy(y, h, 0.46), _fx(x, w, cx + 0.055), _fy(y, h, 0.85), shade)
        g.rect(_fx(x, w, cx + 0.008), _fy(y, h, 0.54), _fx(x, w, cx + 0.030), _fy(y, h, 0.68), (255, 205, 110))
    g.rect(_fx(x, w, 0.05), _fy(y, h, 0.90), _fx(x, w, 0.63), _fy(y, h, 0.965), shade)
    # gold coins at the bank's foot, catching the light
    g.glow(_fx(x, w, 0.20), _fy(y, h, 0.90), w * 0.06, GOLD, 60)
    for fx_, fy_ in [(0.16, 0.90), (0.24, 0.925), (0.20, 0.865)]:
        g.ellipse(_fx(x, w, fx_), _fy(y, h, fy_), _fx(x, w, fx_ + 0.055), _fy(y, h, fy_ + 0.045), GOLD)
        g.ring(_fx(x, w, fx_ + 0.008), _fy(y, h, fy_ + 0.007), _fx(x, w, fx_ + 0.047), _fy(y, h, fy_ + 0.038), (206, 148, 20), 1)
    # big % with a soft shadow and a warm glow; glowing extruded arrow
    g.glow(_fx(x, w, 0.665), _fy(y, h, 0.30), w * 0.11, (255, 170, 60), 80)
    T.draw(_fx(x, w, 0.615), _fy(y, h, 0.155), "%", int(h * 0.36), "serif_b", (5, 9, 16))
    T.draw(_fx(x, w, 0.60), _fy(y, h, 0.13), "%", int(h * 0.36), "serif_b", ORANGE)
    arrow = [(0.76, 0.90), (0.76, 0.64), (0.685, 0.64), (0.83, 0.43),
             (0.975, 0.64), (0.90, 0.64), (0.90, 0.90)]
    g.glow(_fx(x, w, 0.83), _fy(y, h, 0.66), w * 0.10, GREEN, 90)
    g.poly([(_fx(x, w, a + 0.014), _fy(y, h, b + 0.03)) for a, b in arrow], (8, 66, 40))
    g.poly([(_fx(x, w, a), _fy(y, h, b)) for a, b in arrow], GREEN)
    g.poly([(_fx(x, w, 0.83), _fy(y, h, 0.43)), (_fx(x, w, 0.975), _fy(y, h, 0.64)),
            (_fx(x, w, 0.90), _fy(y, h, 0.64))], (110, 231, 183))


def scene_egypt(g, T, x, y, w, h):
    # night road: a burning fuel tanker lit by its own flame
    g.vgrad(x, y, x + w, _fy(y, h, 0.78), (8, 14, 30), (24, 32, 50))
    g.glow(_fx(x, w, 0.11), _fy(y, h, 0.13), w * 0.09, (190, 208, 238), 70)
    g.ellipse(_fx(x, w, 0.065), _fy(y, h, 0.04), _fx(x, w, 0.155), _fy(y, h, 0.22), (206, 220, 238))
    g.rect(x, _fy(y, h, 0.78), x + w, y + h, (36, 36, 42))
    g.line([(x, _fy(y, h, 0.79)), (x + w, _fy(y, h, 0.79))], (96, 88, 80), 1)
    g.arect(_fx(x, w, 0.24), _fy(y, h, 0.83), _fx(x, w, 0.52), _fy(y, h, 0.88), (255, 140, 60), 80)
    # flame and smoke behind the tank; the flame lights the scene
    _smoke(g, _fx(x, w, 0.40), _fy(y, h, 0.30), w * 0.30, (142, 138, 140))
    g.glow(_fx(x, w, 0.375), _fy(y, h, 0.32), w * 0.13, (255, 140, 50), 110)
    _flame(g, _fx(x, w, 0.375), _fy(y, h, 0.44), w * 0.11, h * 0.30)
    # tanker truck: cylindrical tank, flame-lit top band, dark belly, cab
    dark = (40, 42, 48)
    g.shadow_ellipse(_fx(x, w, 0.52), _fy(y, h, 0.815), w * 0.38, h * 0.04, 80)
    g.rect(_fx(x, w, 0.21), _fy(y, h, 0.44), _fx(x, w, 0.60), _fy(y, h, 0.65), (104, 112, 126))
    g.rect(_fx(x, w, 0.21), _fy(y, h, 0.44), _fx(x, w, 0.60), _fy(y, h, 0.50), (158, 168, 182))
    g.arect(_fx(x, w, 0.21), _fy(y, h, 0.44), _fx(x, w, 0.60), _fy(y, h, 0.475), (255, 160, 80), 90)
    g.rect(_fx(x, w, 0.21), _fy(y, h, 0.585), _fx(x, w, 0.60), _fy(y, h, 0.65), (58, 64, 74))
    g.ellipse(_fx(x, w, 0.145), _fy(y, h, 0.44), _fx(x, w, 0.275), _fy(y, h, 0.65), (88, 96, 108))
    g.ellipse(_fx(x, w, 0.535), _fy(y, h, 0.44), _fx(x, w, 0.665), _fy(y, h, 0.65), (76, 84, 96))
    g.rect(_fx(x, w, 0.30), _fy(y, h, 0.475), _fx(x, w, 0.315), _fy(y, h, 0.615), (48, 54, 62))
    g.rect(_fx(x, w, 0.47), _fy(y, h, 0.475), _fx(x, w, 0.485), _fy(y, h, 0.615), (48, 54, 62))
    _box3d(g, _fx(x, w, 0.665), _fy(y, h, 0.485), w * 0.155, h * 0.165, w * 0.025,
           _shade(dark, 1.5), dark, _shade(dark, 0.7))
    g.rect(_fx(x, w, 0.685), _fy(y, h, 0.50), _fx(x, w, 0.75), _fy(y, h, 0.555), (168, 204, 232))
    g.glow(_fx(x, w, 0.83), _fy(y, h, 0.68), w * 0.05, (255, 220, 150), 100)
    for wx_ in (0.245, 0.685):
        g.ellipse(_fx(x, w, wx_), _fy(y, h, 0.625), _fx(x, w, wx_ + 0.10), _fy(y, h, 0.79), (12, 12, 14))
        g.ellipse(_fx(x, w, wx_ + 0.03), _fy(y, h, 0.675), _fx(x, w, wx_ + 0.07), _fy(y, h, 0.74), (96, 100, 108))
    # dust at the wheels, lit by the firelight
    g.aellipse(_fx(x, w, 0.16), _fy(y, h, 0.70), _fx(x, w, 0.30), _fy(y, h, 0.82), (190, 128, 78), 60)


def scene_uk(g, T, x, y, w, h):
    # grey-blue London morning: shaded skyline, clock tower, Thames, chart
    g.vgrad(x, y, x + w, _fy(y, h, 0.80), (132, 158, 192), (198, 216, 230))
    _cloud(g, _fx(x, w, 0.22), _fy(y, h, 0.10), w * 0.30, (226, 233, 240), 190)
    _cloud(g, _fx(x, w, 0.78), _fy(y, h, 0.07), w * 0.24, (216, 225, 234), 160)
    # Thames band with building reflections
    g.vgrad(x, _fy(y, h, 0.80), x + w, y + h, (84, 116, 148), (58, 88, 118))
    for fx_, ln in [(0.06, 0.10), (0.24, 0.07), (0.42, 0.12), (0.62, 0.08), (0.80, 0.10), (0.93, 0.06)]:
        g.arect(_fx(x, w, fx_), _fy(y, h, 0.83), _fx(x, w, fx_ + 0.012), _fy(y, h, 0.83 + ln), (210, 226, 240), 70)
    dark = (50, 63, 84)
    lite = (66, 80, 102)

    def bldg(a, b, c, col):
        _box3d(g, _fx(x, w, a), _fy(y, h, b), w * (c - a) * 0.92, h * (0.80 - b), w * 0.018,
               _shade(col, 1.3), col, _shade(col, 0.72))
        for i in range(3):
            for j in range(2):
                if (i * 2 + j) % 3 == 0:
                    g.rect(_fx(x, w, a + 0.012 + i * (c - a) * 0.28), _fy(y, h, b + 0.05 + j * 0.09),
                           _fx(x, w, a + 0.032 + i * (c - a) * 0.28), _fy(y, h, b + 0.10 + j * 0.09),
                           (255, 224, 150))

    bldg(0.00, 0.56, 0.14, dark)
    bldg(0.155, 0.64, 0.295, lite)
    bldg(0.555, 0.60, 0.695, dark)
    bldg(0.715, 0.66, 0.855, lite)
    bldg(0.87, 0.58, 1.00, dark)
    # clock tower with a lit clock face and spire
    _box3d(g, _fx(x, w, 0.365), _fy(y, h, 0.26), w * 0.085, h * 0.54, w * 0.018,
           _shade(dark, 1.3), dark, _shade(dark, 0.72))
    g.poly([(_fx(x, w, 0.35), _fy(y, h, 0.26)), (_fx(x, w, 0.407), _fy(y, h, 0.08)),
            (_fx(x, w, 0.465), _fy(y, h, 0.26))], _shade(dark, 0.8))
    ccx, ccy = _fx(x, w, 0.407), _fy(y, h, 0.345)
    cr = w * 0.030
    g.ellipse(ccx - cr, ccy - cr, ccx + cr, ccy + cr, (246, 247, 249))
    g.line([(ccx, ccy), (ccx, ccy - cr * 0.62)], (10, 24, 42), 1)
    g.line([(ccx, ccy), (ccx + cr * 0.5, ccy + cr * 0.2)], (10, 24, 42), 1)
    # downward chart line with glow and data dots
    pts = [(0.575, 0.14), (0.695, 0.31), (0.795, 0.25), (0.925, 0.47)]
    P = [(_fx(x, w, a), _fy(y, h, b)) for a, b in pts]
    g.glow(P[-1][0], P[-1][1], w * 0.06, BLUE, 110)
    g.line(P, BLUE, 3)
    g.line(P, (170, 205, 255), 1)
    for px_, py_ in P:
        g.ellipse(px_ - 2.2, py_ - 2.2, px_ + 2.2, py_ + 2.2, (170, 205, 255))
    g.poly([(_fx(x, w, 0.925), _fy(y, h, 0.47)), (_fx(x, w, 0.85), _fy(y, h, 0.445)),
            (_fx(x, w, 0.90), _fy(y, h, 0.375))], BLUE)


SCENES = {
    "storm": scene_storm, "gaza": scene_gaza, "nz": scene_nz,
    "kuwait": scene_kuwait, "hormuz": scene_hormuz, "brent": scene_brent,
    "ebola": scene_ebola, "nfl": scene_nfl, "eu": scene_eu,
    "bangkok": scene_bangkok, "korea": scene_korea, "egypt": scene_egypt,
    "uk": scene_uk,
}


# ---------------------------------------------------------------------------
# Page composition (shared by both backends) — v8 geometry, dark theme.
# ---------------------------------------------------------------------------
def draw_card(g, T, stories, spec, x, y, w, h, big):
    idx, loc, badge, scene_key = spec
    st = stories[idx - 1]
    reg_col = REGION_COLORS[st["region"]]
    sta_col = STATUS_COLORS[st["label"]]
    scene_h = 104 if big else 64
    # dark glass panel on a soft shadow, with a luminous border
    g.shadow_rr(x, y, x + w, y + h, rad=6, blur=5, alpha=110, dy=3)
    g.rrect(x, y, x + w, y + h, 6, CARD_BG)
    SCENES[scene_key](g, T, x, y, w, scene_h)
    g.outline(x, y, x + w, y + scene_h, HAIRLINE, 1)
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
    g.pill(px, py, px + pw, py + pill_h, NAVY_TOP)
    cx0 = px + (pill_h - circ_d) // 2 + 1
    cy0 = py + (pill_h - circ_d) // 2
    g.ellipse(cx0, cy0, cx0 + circ_d, cy0 + circ_d, WHITE)
    T.draw(cx0 + circ_d / 2, cy0 + (circ_d - num_size) // 2, str(idx),
           num_size, "sans_b", (10, 24, 42), "c")
    T.draw(px + circ_d + 7, py + (pill_h - loc_size) // 2, loc,
           loc_size, "sans_b", WHITE)

    # data badge, top-right inside the scene (region colour)
    bx = x + w - 6 - bw_
    g.pill(bx, y + 6, bx + bw_, y + 6 + pill_h, reg_col)
    T.draw(bx + bw_ / 2, y + 6 + (pill_h - b_size) // 2, badge,
           b_size, "sans_b", (8, 16, 30), "c")

    # status pill, bottom-right, overlapping the scene's lower edge
    s_size = 8
    sw_ = T.width(st["label"], s_size, "sans_b") + 12
    sh = 15 if big else 14
    sx = x + w - 6 - sw_
    sy = y + scene_h - sh // 2
    g.pill(sx, sy, sx + sw_, sy + sh, sta_col)
    T.draw(sx + sw_ / 2, sy + (sh - s_size) // 2, st["label"],
           s_size, "sans_b", (8, 16, 30), "c")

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
    g.shadow_rr(x, y, x + w, y + h, rad=6, blur=5, alpha=110, dy=3)
    g.vgrad(x, y, x + w, y + h, NAVY_TOP, NAVY_BOT)
    # subtle sheen across the top of the panel
    g.apoly([(x, y), (x + w * 0.62, y), (x + w * 0.30, y + h * 0.30), (x, y + h * 0.30)],
            (120, 180, 255), 26)
    g.outline(x, y, x + w, y + h, HAIRLINE, 1)
    T.draw(x + 12, y + 10, "THE DAY IN NUMBERS", 13, "sans_b", WHITE)
    ey = y + 34
    for num, col, cap in NUMBERS:
        g.glow(x + 30, ey + 9, 15, col, 46)
        T.draw(x + 12, ey, num, 20, "sans_b", col)
        cap = trunc_words(T, cap, 9, "sans", w - 24)
        T.draw(x + 12, ey + 22, cap, 9, "sans", (203, 219, 235))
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
    # soft shadow under the landmasses, then the land itself
    for poly in continents:
        g.poly([(mx0 + fx * mw + 1.5, my0 + fy * mh + 2) for fx, fy in poly], (4, 12, 22))
    for poly in continents:
        g.poly([(mx0 + fx * mw, my0 + fy * mh) for fx, fy in poly], MAP_LAND)
    # numbered pins for the 13 illustrated stories, each with a faint glow
    for idx, (fx, fy) in PINS.items():
        cx, cy = mx0 + fx * mw, my0 + fy * mh
        r = 7
        col = REGION_COLORS[stories[idx - 1]["region"]]
        g.glow(cx, cy, 10, col, 60)
        g.ellipse(cx - r, cy - r, cx + r, cy + r, col)
        T.draw(cx, cy - 3, str(idx), 7, "sans_b", (8, 16, 30), "c")
    T.draw(x + 8, y + h - 13, "pins = illustrated stories", 8, "sans", GREY_BODY)


def draw_page(g, T, stories):
    # deep navy-black page gradient
    g.vgrad(0, 0, W, H, PAPER, PAPER_BOT)

    # top strip: what this page is, and its coverage (gradient + sheen)
    g.vgrad(16, 16, 1008, 40, NAVY_TOP, NAVY_BOT)
    g.apoly([(16, 16), (640, 16), (430, 40), (16, 40)], (120, 180, 255), 22)
    g.outline(16, 16, 1008, 40, HAIRLINE, 1)
    T.draw(24, 22, "ONE DAY · ONE PAGE · EVERY CLAIM LABELLED", 11, "sans_b", WHITE)
    T.draw(1000, 22, "36 STORIES · 10 REGIONS · 13 FIELDS", 11, "sans_b", GOLD, "r")

    # masthead: the date, huge bright serif
    ms = fit_size(T, "Friday 27 November 2026", 62, "serif_b", 992, 20)
    T.draw(16, 48, "Friday 27 November 2026", ms, "serif_b", INK)

    # deck: the day's three leads, coral italic serif
    ds = fit_size(T, DECK, 16, "serif_i", 992, 9)
    T.draw(16, 120, DECK, ds, "serif_i", RED)

    # region pills, centred, on soft shadows
    pill_specs = [("MIDDLE EAST 8", RED), ("EUROPE 7", BLUE),
                  ("NORTH AMERICA 6", PURPLE), ("EAST ASIA 4", ORANGE),
                  ("AFRICA 4", GREEN), ("OCEANIA 2", TEAL),
                  ("+4 MORE REGIONS", (96, 128, 164))]
    widths = [T.width(t, 11, "sans_b") + 20 for t, _ in pill_specs]
    px = (1024 - (sum(widths) + 8 * (len(widths) - 1))) / 2
    for (t, col), pw in zip(pill_specs, widths):
        g.shadow_rr(px, 150, px + pw, 176, rad=13, blur=4, alpha=90, dy=2)
        g.pill(px, 150, px + pw, 176, col)
        T.draw(px + pw / 2, 157, t, 11, "sans_b", (8, 16, 30), "c")
        px += pw + 8

    # by-field band: gold label chip with generous padding, then the item
    # line starting clear of the chip and fitted to end inside the frame
    g.vgrad(16, 184, 1008, 208, NAVY_TOP, NAVY_BOT)
    g.outline(16, 184, 1008, 208, HAIRLINE, 1)
    chip_w = 132
    g.rect(24, 190, 24 + chip_w, 202, GOLD)
    T.draw(24 + 10, 191, "BY FIELD", 10, "sans_b", (8, 16, 30), "l")
    fx = 24 + chip_w + 12
    fs = fit_size(T, FIELD_TEXT, 10, "sans", 1000 - fx, 7)
    T.draw(fx, 191, FIELD_TEXT, fs, "sans", (203, 219, 235))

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
    g.outline(8, 8, 1016, 1016, HAIRLINE, 2)


# ---------------------------------------------------------------------------
# Pillow backend — renders at SSx, downscales with LANCZOS.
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
    """Text engine working in 1024-space; fonts are loaded at SSx size."""

    def __init__(self, img, s=SS):
        self.d = ImageDraw.Draw(img)
        self.s = s

    def width(self, text, size, kind):
        f = _font(kind, max(1, int(round(size * self.s))))
        return self.d.textlength(text, font=f) / self.s

    def draw(self, x, y, text, size, kind, col, align="l"):
        w = self.width(text, size, kind)
        if align == "c":
            x = x - w / 2
        elif align == "r":
            x = x - w
        f = _font(kind, max(1, int(round(size * self.s))))
        self.d.text((x * self.s, y * self.s), text, font=f, fill=col)


def pillow_render(stories, regions, out_path):
    big = Image.new("RGB", (W * SS, H * SS), PAPER)
    draw_page(PillowG(big, SS), PillowT(big, SS), stories)
    img = big.resize((W, H), Image.LANCZOS)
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
