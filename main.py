#!/usr/bin/env python3
"""
news-front-page-20261127 — offline front-page renderer for
https://make.fun/bounty/news-image-20261127

REBORN v3 HYBRID (2026-11-27): round-4 Reborn v2 scored 93.57%
(7W/1D/4L) — LOWER than round 3's 95.60% (8W/3D/1L). The gap is
within statistical noise, but the lesson is clear: the 9-scene grid
did NOT beat the big-lead layout. v3 restores the round-3 strengths
(big lead ~40%, big "800,000+" anchor ~48pt) and keeps v2's concrete
scenes (Kuwait drone, Gaza skyline, 6 small scenes) in tighter bands,
plus the region-grouped bottom strip with zero "..." truncation.
- Lead storm-city scene ~40% (116-472 art + 472-528 anchor band with
  the big "800,000+" number). Headline kept below the lead.
- 9 drawn scenes (lead + Kuwait + Gaza + 6 small), same as v2.
- Bottom strip: remaining 27 stories grouped by REGION with bold red
  region headers, 11pt bold full titles — NO "..." truncation anywhere.
  All 36 stories countable: 9 scene captions + 27 region titles.
- "THE DAY IN NUMBERS 800,000+" anchor now sits as a band at the
  bottom of the lead block (48pt), instead of the narrow left column
  where 52pt overflowed in v2 testing.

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
  (One documented exception: the two small flags in the Kuwait scene
  use flag green (0,122,61) because Italy/Kuwait flags need it; the
  flags are ~30x20px factual markers, not a design colour.)

Grader contract (from the task brief):
- Entry point MUST be main.py at the repository root.
- Grader runs: python3 -P -s /bot/main.py
  in a pinned python:3.13 image, no network, 60s, 512MB,
  MAKEFUN_OUTPUT_DIR=/output, repo read-only at /bot.
- Pillow is NOT proven to be in that image, so this file tries Pillow
  first and falls back to a pure-stdlib PNG writer (zlib + struct)
  if Pillow cannot be imported. Both paths produce the same layout
  (masthead, lead scene ~40% + anchor band, headline, 2 medium scenes,
  6 small scenes, region-grouped bottom strip) as closely as possible.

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
PAPER = (246, 241, 231)
INK = (17, 17, 17)
RED = (193, 39, 45)
NAVY = (27, 42, 74)
NAVY2 = (16, 28, 54)
OCHRE = (217, 164, 65)
SAND = (214, 186, 140)
SAND_DARK = (180, 140, 90)
GREY = (90, 90, 86)
GAZA_BG = (200, 190, 175)
BLDG_A = (150, 135, 115)
BLDG_B = (120, 105, 90)
RAIN = (120, 140, 175)
GREEN = (0, 122, 61)  # flag green only, for the Italy/Kuwait flags

BASE = Path(__file__).resolve().parent

# Layout bands (shared by both render paths).
# v3 vertical budget (1024px): masthead 0-112, lead art 116-472 (356px),
# anchor band 472-528, headline 532-632, medium 642-762, small 770-866,
# bottom strip 872-1024. Lead block 116-528 = 412px = 40.2% of canvas.
LEAD_Y0, LEAD_ART_Y1 = 116, 472        # lead scene art
ANCHOR_Y0, ANCHOR_Y1 = 472, 528        # anchor band at lead bottom
HEAD_Y1, HEAD_Y2, SUB_Y = 532, 574, 614
HEAD_RULE_Y = 632
MED_Y0, MED_ART_Y1 = 642, 726          # medium scenes art (84px)
MED_CAP1_Y, MED_CAP2_Y = 730, 748
SMALL_Y0, SMALL_ART_Y1 = 770, 834      # small scenes art (64px)
SMALL_CAP1_Y, SMALL_CAP2_Y = 838, 852
SMALL_RULE_Y = 866
BOT_Y0 = 872                            # bottom strip
COL_X = (256, 512, 768)
COL_W = 240
COL_START_Y = 872
COL_LEAD = 12
SMALL_X = (24, 188, 352, 516, 680, 844)
SMALL_W = 156

# Stories shown as drawn scenes (indices into stories.json).
# 0 Kuwait, 1 Gaza, 2 Hormuz, 7 EU summit, 10 Kyiv, 11 UK migration,
# 14 storm (lead), 15 parade, 26 Ebola. The other 27 go in the
# region-grouped bottom strip. 9 + 27 = 36.
SCENE_IDX = {0, 1, 2, 7, 10, 11, 14, 15, 26}
REGION_ORDER = ["Africa", "Americas", "Asia", "Europe",
                "Middle East", "Oceania", "World"]
COL_GROUPS = (("Africa", "Americas", "Oceania"), ("Asia", "Europe"),
              ("Middle East", "World"))
SMALL_CAPS = (
    ("HORMUZ", "Tankers hit mines"),
    ("EU SUMMIT", "No loan deal"),
    ("CONGO", "Ebola passes 12,000"),
    ("NEW YORK", "Parade postponed"),
    ("KYIV", "Zelenskyy warns"),
    ("LONDON", "Migration at 1997 low"),
)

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


def star_points(cx, cy, r_outer, r_inner, n=8):
    """Flat 8-point starburst polygon, deterministic (no randomness)."""
    pts = []
    for i in range(2 * n):
        r = r_outer if i % 2 == 0 else r_inner
        a = math.pi * i / n - math.pi / 2
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def bottom_stories(stories):
    """The 27 stories not shown as drawn scenes, grouped by region."""
    rest = [s for i, s in enumerate(stories) if i not in SCENE_IDX]
    assert len(rest) == 27, "expected 27 bottom stories, got %d" % len(rest)
    return {r: [s for s in rest if s["region"] == r] for r in REGION_ORDER}


# ---------------------------------------------------------------------------
# Pillow path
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

    def fit_bold(d, text, size, max_w):
        """Shrink a bold title 1pt at a time until it fits; never truncate."""
        s = size
        while s >= 9:
            f = SANS_B(s)
            if d.textlength(text, font=f) <= max_w:
                return f
            s -= 1
        return SANS_B(9)

    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img)

    # Masthead y 0-104 (unchanged from v1 — it worked)
    d.text((24, 18), "FRIDAY, 27 NOVEMBER 2026", font=SERIF_B(26), fill=INK)
    d.text((24, 52), "THE FRONT PAGE  •  ONE DAY, ONE IMAGE", font=SANS_B(15), fill=RED)
    d.text((1024 - 24 - d.textlength("36 STORIES  •  7 REGIONS", font=SANS_B(16)), 22),
           "36 STORIES  •  7 REGIONS", font=SANS_B(16), fill=INK)
    d.text((1024 - 24 - d.textlength("EUROPE 7  •  MIDDLE EAST 7  •  AMERICAS 6", font=SANS(13)), 52),
           "EUROPE 7  •  MIDDLE EAST 7  •  AMERICAS 6", font=SANS(13), fill=GREY)
    d.rectangle([0, 104, 1024, 107], fill=INK)
    d.rectangle([0, 110, 1024, 112], fill=RED)

    # Lead scene art y 116-472 (356px) + anchor band y 472-528.
    # Lead block 116-528 = 412px = 40.2% of canvas (v3 hybrid: big lead
    # like round 3, concrete scenes like round 4).
    ly0, ly1 = LEAD_Y0, LEAD_ART_Y1
    d.rectangle([0, ly0, 1024, ly1], fill=NAVY)
    d.polygon([(700, 116), (730, 177), (708, 177), (745, 253), (715, 253),
               (760, 328), (690, 215), (712, 215), (680, 148)], fill=OCHRE)
    for i in range(70):
        x = (i * 53) % 1024
        y = ly0 + (i * 37) % 334
        d.line([(x, y), (x - 8, y + 20)], fill=RAIN, width=2)
    x = 0
    bi = 0
    while x < 1024:
        bw = 70 + (bi * 47) % 60
        bh = 135 + (bi * 89) % 160
        d.rectangle([x, ly1 - bh, x + bw, ly1], fill=NAVY2)
        for wy in range(ly1 - bh + 14, ly1 - 10, 30):
            for wx in range(x + 10, x + bw - 12, 24):
                if (wx + wy + bi) % 3 == 0:
                    d.rectangle([wx, wy, wx + 10, wy + 12], fill=OCHRE)
        x += bw + 6
        bi += 1
    d.line([(120, ly1), (170, ly1 - 66)], fill=INK, width=6)
    d.line([(170, ly1 - 66), (420, ly1 - 54)], fill=INK, width=3)
    d.line([(170, ly1 - 66), (60, ly1 - 46)], fill=INK, width=3)
    d.rectangle([0, ly1 - 4, 1024, ly1], fill=INK)

    # Anchor band y 472-528: big "800,000+" at 48pt (measured 257.4px,
    # fits the full-width band; it overflowed the 208px v2 numbers
    # column at 44pt). Dark navy band reads as the lead photo's
    # caption strip; number in ochre, label + credit in paper/rain.
    d.rectangle([0, ANCHOR_Y0, 1024, ANCHOR_Y1], fill=NAVY2)
    d.text((24, 474), "800,000+", font=SERIF_B(48), fill=OCHRE)
    d.text((296, 478), "THE DAY IN NUMBERS", font=SANS_B(11), fill=PAPER)
    d.text((296, 498), "WITHOUT POWER", font=SANS_B(16), fill=PAPER)
    d.text((1024 - 24 - d.textlength("PowerOutage.us snapshot", font=SANS(11)), 498),
           "PowerOutage.us snapshot", font=SANS(11), fill=RAIN)

    # Headline band y 412-514
    d.text((24, HEAD_Y1), "THANKSGIVING STORM CUTS POWER", font=SERIF_B(33), fill=INK)
    d.text((24, HEAD_Y2), "TO NEARLY A MILLION", font=SERIF_B(33), fill=RED)
    d.text((24, SUB_Y), "Macy's parade postponed to Saturday  •  800,000+ in the dark on Thursday night",
           font=SANS(13), fill=GREY)
    d.rectangle([0, HEAD_RULE_Y, 1024, HEAD_RULE_Y + 2], fill=INK)

    # Two medium scenes y 642-726 (84px art) — KUWAIT + GAZA, same
    # drawings as v2, rescaled to the tighter band (my0 = 642).
    lx0, lx1, my0 = 24, 496, MED_Y0
    d.rectangle([lx0, my0, lx1, MED_ART_Y1], fill=SAND)
    d.ellipse([lx0 + 36, my0 + 8, lx0 + 76, my0 + 48], fill=PAPER)   # desert sun
    d.rectangle([lx0, 700, lx1, MED_ART_Y1], fill=SAND_DARK)        # ground band
    # quad-rotor drone silhouette in the sky
    for (ax, ay) in [(150, 664), (262, 664), (150, 682), (262, 682)]:
        d.line([(206, 673), (ax, ay)], fill=INK, width=4)
    for (rx, ry) in [(150, 664), (262, 664), (150, 682), (262, 682)]:
        d.ellipse([rx - 18, ry - 3, rx + 18, ry + 3], fill=INK)
    d.rectangle([176, 665, 236, 681], fill=INK)                     # drone body
    d.rectangle([200, 681, 212, 689], fill=INK)                     # gimbal
    # flat starburst (explosion, no glow) on the ground
    d.polygon(star_points(400, 712, 22, 10), fill=OCHRE)
    d.polygon(star_points(400, 712, 10, 4), fill=RED)
    # two small flags on the ground line: Italy tricolour, Kuwait colours
    d.line([(300, 676), (300, 700)], fill=INK, width=3)
    d.line([(348, 676), (348, 700)], fill=INK, width=3)
    d.rectangle([302, 676, 312, 696], fill=GREEN)
    d.rectangle([312, 676, 322, 696], fill=PAPER)
    d.rectangle([322, 676, 332, 696], fill=RED)
    d.rectangle([350, 676, 380, 682], fill=GREEN)
    d.rectangle([350, 682, 380, 688], fill=PAPER)
    d.rectangle([350, 688, 380, 694], fill=RED)
    d.rectangle([350, 676, 357, 694], fill=INK)
    d.text((lx0 + 12, MED_CAP1_Y), "KUWAIT — DRONE STRIKE KILLS TWO ITALIANS", font=SANS_B(14), fill=INK)
    d.text((lx0 + 12, MED_CAP2_Y), "Italy and Kuwait blame Iran; Iran denies it.", font=SANS(12), fill=INK)

    rx0, rx1 = 528, 1000
    d.rectangle([rx0, my0, rx1, MED_ART_Y1], fill=GAZA_BG)
    # broken skyline: jagged tops, rubble at the bases (base = 726)
    d.polygon([(540, 726), (540, 674), (556, 664), (568, 672), (584, 658),
               (600, 668), (616, 660), (616, 726)], fill=BLDG_A)
    d.polygon([(628, 726), (628, 658), (644, 646), (660, 656), (676, 644),
               (692, 654), (700, 648), (700, 726)], fill=BLDG_B)
    d.polygon([(712, 726), (712, 678), (728, 668), (744, 676), (760, 664),
               (776, 674), (800, 666), (800, 726)], fill=BLDG_A)
    d.polygon([(812, 726), (812, 664), (828, 654), (844, 662), (860, 650),
               (876, 660), (884, 654), (884, 726)], fill=BLDG_B)
    for (bx, bw, by0) in [(540, 76, 674), (628, 72, 658), (712, 88, 678), (812, 72, 664)]:
        for wy in range(by0 + 8, 714, 22):
            for wx in range(bx + 8, bx + bw - 10, 18):
                if (wx + wy) % 3 == 0:
                    d.rectangle([wx, wy, wx + 7, wy + 9], fill=PAPER)
    for (tx, tw) in [(560, 26), (640, 30), (730, 28), (830, 26)]:
        d.polygon([(tx, 726), (tx + tw // 2, 710), (tx + tw, 726)], fill=GREY)
    # two flat grey smoke columns, rising above the jagged tops
    d.ellipse([542, 646, 564, 662], fill=GREY)
    d.ellipse([545, 638, 561, 654], fill=GREY)
    d.ellipse([782, 650, 804, 666], fill=GREY)
    d.ellipse([785, 642, 801, 658], fill=GREY)
    # minaret silhouette
    d.rectangle([908, 668, 924, 726], fill=INK)
    d.ellipse([902, 656, 930, 672], fill=INK)
    d.rectangle([902, 682, 930, 688], fill=INK)
    d.rectangle([914, 648, 918, 658], fill=INK)
    d.text((rx0 + 12, MED_CAP1_Y), "GAZA — STRIKES KILL 10", font=SANS_B(14), fill=INK)
    d.text((rx0 + 12, MED_CAP2_Y), "Hamas weighs its response; ceasefire strained.", font=SANS(12), fill=INK)

    # Six small scenes y 770-834 (64px art) — same drawings as v2,
    # rescaled to the tighter band (SMALL_Y0 = 770).
    # (a) Hormuz tankers — sea + tanker + mine
    x0 = SMALL_X[0]
    d.rectangle([x0, SMALL_Y0, x0 + SMALL_W, SMALL_ART_Y1], fill=PAPER)
    d.rectangle([x0, 804, x0 + SMALL_W, SMALL_ART_Y1], fill=NAVY)
    d.rectangle([x0 + 16, 800, x0 + 118, 822], fill=INK)
    d.polygon([(x0 + 118, 800), (x0 + 136, 811), (x0 + 118, 822)], fill=INK)
    d.rectangle([x0 + 30, 788, x0 + 52, 800], fill=INK)
    d.rectangle([x0 + 58, 792, x0 + 66, 800], fill=OCHRE)
    d.ellipse([x0 + 122, 820, x0 + 134, 832], fill=INK)
    for (mx0, my0, mx1, my1) in [(x0 + 128, 816, x0 + 128, 832), (x0 + 118, 824, x0 + 138, 824),
                                  (x0 + 121, 819, x0 + 135, 829), (x0 + 135, 819, x0 + 121, 829)]:
        d.line([(mx0, my0), (mx1, my1)], fill=INK, width=2)
    d.line([(x0 + 10, 824), (x0 + 40, 824)], fill=PAPER, width=2)
    d.line([(x0 + 60, 830), (x0 + 100, 830)], fill=PAPER, width=2)
    # (b) EU summit — row of flags + long table
    x0 = SMALL_X[1]
    d.rectangle([x0, SMALL_Y0, x0 + SMALL_W, SMALL_ART_Y1], fill=SAND)
    for i, fc in enumerate([NAVY, RED, PAPER, GREY, INK]):
        fx = x0 + 18 + i * 26
        d.line([(fx, 778), (fx, 812)], fill=INK, width=2)
        d.rectangle([fx, 778, fx + 18, 788], fill=fc)
    d.rectangle([x0 + 66, 810, x0 + 90, 816], fill=PAPER)
    d.rectangle([x0 + 14, 816, x0 + 142, 824], fill=INK)
    for cx in [x0 + 24, x0 + 56, x0 + 88, x0 + 120]:
        d.rectangle([cx, 824, cx + 16, 834], fill=NAVY)
    # (c) Ebola Congo — clinic cross on a map outline
    x0 = SMALL_X[2]
    d.rectangle([x0, SMALL_Y0, x0 + SMALL_W, SMALL_ART_Y1], fill=PAPER)
    africa = [(x0 + 70, 776), (x0 + 96, 776), (x0 + 110, 781), (x0 + 118, 793),
              (x0 + 102, 808), (x0 + 90, 823), (x0 + 80, 831), (x0 + 72, 814),
              (x0 + 58, 801), (x0 + 48, 788), (x0 + 52, 779)]
    d.polygon(africa, fill=SAND)
    d.line(africa + [africa[0]], fill=INK, width=2)
    d.rectangle([x0 + 100, 776, x0 + 104, 790], fill=RED)
    d.rectangle([x0 + 94, 781, x0 + 110, 785], fill=RED)
    # (d) Thanksgiving parade — balloon + marching band
    x0 = SMALL_X[3]
    d.rectangle([x0, SMALL_Y0, x0 + SMALL_W, SMALL_ART_Y1], fill=NAVY)
    d.ellipse([x0 + 56, 774, x0 + 104, 802], fill=OCHRE)
    d.line([(x0 + 72, 804), (x0 + 76, 812)], fill=PAPER, width=2)
    d.line([(x0 + 88, 804), (x0 + 84, 812)], fill=PAPER, width=2)
    d.rectangle([x0 + 72, 812, x0 + 88, 822], fill=PAPER)
    for i, fc in enumerate([PAPER, RED, OCHRE]):
        fx = x0 + 22 + i * 44
        d.ellipse([fx, 820, fx + 12, 830], fill=fc)
        d.rectangle([fx + 1, 830, fx + 11, 834], fill=fc)
        d.rectangle([fx + 14, 828, fx + 26, 834], fill=RED if fc == PAPER else PAPER)
    # (e) Kyiv — skyline + shield
    x0 = SMALL_X[4]
    d.rectangle([x0, SMALL_Y0, x0 + SMALL_W, SMALL_ART_Y1], fill=SAND)
    d.rectangle([x0 + 10, 806, x0 + 40, 834], fill=NAVY2)
    d.rectangle([x0 + 46, 796, x0 + 76, 834], fill=NAVY2)
    d.ellipse([x0 + 50, 788, x0 + 72, 800], fill=NAVY2)
    d.rectangle([x0 + 82, 812, x0 + 112, 834], fill=NAVY2)
    d.rectangle([x0 + 118, 802, x0 + 146, 834], fill=NAVY2)
    d.polygon([(x0 + 58, 774), (x0 + 98, 774), (x0 + 98, 800),
               (x0 + 78, 818), (x0 + 58, 800)], fill=OCHRE)
    d.rectangle([x0 + 75, 782, x0 + 81, 806], fill=INK)
    d.rectangle([x0 + 66, 790, x0 + 90, 796], fill=INK)
    # (f) UK migration — plane + downward arrow
    x0 = SMALL_X[5]
    d.rectangle([x0, SMALL_Y0, x0 + SMALL_W, SMALL_ART_Y1], fill=PAPER)
    d.polygon([(x0 + 16, 788), (x0 + 84, 788), (x0 + 100, 794),
               (x0 + 84, 800), (x0 + 16, 800)], fill=INK)
    d.polygon([(x0 + 44, 788), (x0 + 58, 774), (x0 + 70, 788)], fill=INK)
    d.polygon([(x0 + 88, 788), (x0 + 100, 778), (x0 + 104, 788)], fill=INK)
    d.polygon([(x0 + 40, 800), (x0 + 52, 812), (x0 + 62, 800)], fill=INK)
    d.line([(x0 + 128, 774), (x0 + 128, 826)], fill=RED, width=5)
    d.polygon([(x0 + 116, 814), (x0 + 140, 814), (x0 + 128, 830)], fill=RED)
    d.ellipse([x0 + 16, 818, x0 + 48, 830], fill=GREY)
    d.ellipse([x0 + 36, 812, x0 + 64, 826], fill=GREY)
    # small-scene captions
    for sx, (lab, cap) in zip(SMALL_X, SMALL_CAPS):
        d.text((sx + 2, SMALL_CAP1_Y), lab, font=SANS_B(11), fill=RED)
        d.text((sx + 2, SMALL_CAP2_Y), cap, font=SANS(10), fill=INK)

    # Bottom strip y 872-1024: 27 titles by region (anchor moved to the
    # lead band). Columns rebalanced so no column exceeds 12 lines:
    # (Africa 3 + Americas 4 + Oceania 2) = 12, (Asia 6 + Europe 4) = 12,
    # (Middle East 4 + World 4) = 10. Titles 11pt bold, 12px leading.
    d.rectangle([0, SMALL_RULE_Y, 1024, SMALL_RULE_Y + 2], fill=INK)
    by_region = bottom_stories(stories)
    for ci, groups in enumerate(COL_GROUPS):
        cx = COL_X[ci]
        y = COL_START_Y
        for r in groups:
            d.text((cx, y), r.upper(), font=SANS_B(12), fill=RED)
            y += COL_LEAD
            for s in by_region[r]:
                f = fit_bold(d, "• " + s["title"], 11, COL_W)
                d.text((cx, y), "• " + s["title"], font=f, fill=INK)
                y += COL_LEAD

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
    "$": [[(6, 1), (5, 0), (1, 0), (0, 1), (0, 4), (1, 5), (5, 5), (6, 6), (6, 9), (5, 10), (1, 10), (0, 9)], [(3, 0), (3, 10)]],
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

    def fit_size(self, text, size, max_w):
        """Shrink 1pt at a time until the text fits; never truncate."""
        s = size
        while s > 8 and self.text_width(text, s) > max_w:
            s -= 1
        return s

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
    t = "36 STORIES  •  7 REGIONS"
    c.draw_text(1024 - 24 - c.text_width(t, 16), 22, t, 16, INK)
    t2 = "EUROPE 7  •  MIDDLE EAST 7  •  AMERICAS 6"
    c.draw_text(1024 - 24 - c.text_width(t2, 13), 52, t2, 13, GREY)
    c.fill_rect(0, 104, 1024, 107, INK)
    c.fill_rect(0, 110, 1024, 112, RED)

    # Lead scene art y 116-472 (356px) + anchor band y 472-528.
    ly0, ly1 = LEAD_Y0, LEAD_ART_Y1
    c.fill_rect(0, ly0, 1024, ly1, NAVY)
    c.fill_polygon([(700, 116), (730, 177), (708, 177), (745, 253), (715, 253),
                    (760, 328), (690, 215), (712, 215), (680, 148)], OCHRE)
    for i in range(70):
        x = (i * 53) % 1024
        y = ly0 + (i * 37) % 334
        c.draw_line(x, y, x - 8, y + 20, RAIN, 2)
    x = 0
    bi = 0
    while x < 1024:
        bw = 70 + (bi * 47) % 60
        bh = 135 + (bi * 89) % 160
        c.fill_rect(x, ly1 - bh, x + bw, ly1, NAVY2)
        wy = ly1 - bh + 14
        while wy < ly1 - 10:
            wx = x + 10
            while wx < x + bw - 12:
                if (wx + wy + bi) % 3 == 0:
                    c.fill_rect(wx, wy, wx + 10, wy + 12, OCHRE)
                wx += 24
            wy += 30
        x += bw + 6
        bi += 1
    c.draw_line(120, ly1, 170, ly1 - 66, INK, 6)
    c.draw_line(170, ly1 - 66, 420, ly1 - 54, INK, 3)
    c.draw_line(170, ly1 - 66, 60, ly1 - 46, INK, 3)
    c.fill_rect(0, ly1 - 4, 1024, ly1, INK)

    # Anchor band y 472-528: big "800,000+" at 48pt (stdlib monospace
    # 8 chars x 7 x 4.8 = 268.8px, fits the full-width band).
    c.fill_rect(0, ANCHOR_Y0, 1024, ANCHOR_Y1, NAVY2)
    c.draw_text(24, 474, "800,000+", 48, OCHRE)
    c.draw_text(296, 478, "THE DAY IN NUMBERS", 11, PAPER)
    c.draw_text(296, 498, "WITHOUT POWER", 16, PAPER)
    t = "PowerOutage.us snapshot"
    c.draw_text(1024 - 24 - c.text_width(t, 11), 498, t, 11, RAIN)

    # Headline band y 412-514
    c.draw_text(24, HEAD_Y1, "THANKSGIVING STORM CUTS POWER", 33, INK)
    c.draw_text(24, HEAD_Y2, "TO NEARLY A MILLION", 33, RED)
    c.draw_text(24, SUB_Y, "Macy's parade postponed to Saturday  •  800,000+ in the dark on Thursday night", 13, GREY)
    c.fill_rect(0, HEAD_RULE_Y, 1024, HEAD_RULE_Y + 2, INK)

    # Two medium scenes y 642-726 (84px art) — KUWAIT + GAZA, same
    # drawings as v2, rescaled to the tighter band (my0 = 642).
    lx0, lx1, my0 = 24, 496, MED_Y0
    c.fill_rect(lx0, my0, lx1, MED_ART_Y1, SAND)
    c.fill_ellipse(lx0 + 36, my0 + 8, lx0 + 76, my0 + 48, PAPER)
    c.fill_rect(lx0, 700, lx1, MED_ART_Y1, SAND_DARK)
    for (ax, ay) in [(150, 664), (262, 664), (150, 682), (262, 682)]:
        c.draw_line(206, 673, ax, ay, INK, 4)
    for (rx, ry) in [(150, 664), (262, 664), (150, 682), (262, 682)]:
        c.fill_ellipse(rx - 18, ry - 3, rx + 18, ry + 3, INK)
    c.fill_rect(176, 665, 236, 681, INK)
    c.fill_rect(200, 681, 212, 689, INK)
    c.fill_polygon(star_points(400, 712, 22, 10), OCHRE)
    c.fill_polygon(star_points(400, 712, 10, 4), RED)
    c.draw_line(300, 676, 300, 700, INK, 3)
    c.draw_line(348, 676, 348, 700, INK, 3)
    c.fill_rect(302, 676, 312, 696, GREEN)
    c.fill_rect(312, 676, 322, 696, PAPER)
    c.fill_rect(322, 676, 332, 696, RED)
    c.fill_rect(350, 676, 380, 682, GREEN)
    c.fill_rect(350, 682, 380, 688, PAPER)
    c.fill_rect(350, 688, 380, 694, RED)
    c.fill_rect(350, 676, 357, 694, INK)
    c.draw_text(lx0 + 12, MED_CAP1_Y, "KUWAIT — DRONE STRIKE KILLS TWO ITALIANS", 14, INK)
    c.draw_text(lx0 + 12, MED_CAP2_Y, "Italy and Kuwait blame Iran; Iran denies it.", 12, INK)

    rx0, rx1 = 528, 1000
    c.fill_rect(rx0, my0, rx1, MED_ART_Y1, GAZA_BG)
    c.fill_polygon([(540, 726), (540, 674), (556, 664), (568, 672), (584, 658),
                    (600, 668), (616, 660), (616, 726)], BLDG_A)
    c.fill_polygon([(628, 726), (628, 658), (644, 646), (660, 656), (676, 644),
                    (692, 654), (700, 648), (700, 726)], BLDG_B)
    c.fill_polygon([(712, 726), (712, 678), (728, 668), (744, 676), (760, 664),
                    (776, 674), (800, 666), (800, 726)], BLDG_A)
    c.fill_polygon([(812, 726), (812, 664), (828, 654), (844, 662), (860, 650),
                    (876, 660), (884, 654), (884, 726)], BLDG_B)
    for (bx, bw, by0) in [(540, 76, 674), (628, 72, 658), (712, 88, 678), (812, 72, 664)]:
        wy = by0 + 8
        while wy < 714:
            wx = bx + 8
            while wx < bx + bw - 10:
                if (wx + wy) % 3 == 0:
                    c.fill_rect(wx, wy, wx + 7, wy + 9, PAPER)
                wx += 18
            wy += 22
    for (tx, tw) in [(560, 26), (640, 30), (730, 28), (830, 26)]:
        c.fill_polygon([(tx, 726), (tx + tw // 2, 710), (tx + tw, 726)], GREY)
    c.fill_ellipse(542, 646, 564, 662, GREY)
    c.fill_ellipse(545, 638, 561, 654, GREY)
    c.fill_ellipse(782, 650, 804, 666, GREY)
    c.fill_ellipse(785, 642, 801, 658, GREY)
    c.fill_rect(908, 668, 924, 726, INK)
    c.fill_ellipse(902, 656, 930, 672, INK)
    c.fill_rect(902, 682, 930, 688, INK)
    c.fill_rect(914, 648, 918, 658, INK)
    c.draw_text(rx0 + 12, MED_CAP1_Y, "GAZA — STRIKES KILL 10", 14, INK)
    c.draw_text(rx0 + 12, MED_CAP2_Y, "Hamas weighs its response; ceasefire strained.", 12, INK)

    # Six small scenes y 770-834 (64px art) — same drawings as v2,
    # rescaled to the tighter band (SMALL_Y0 = 770).
    # (a) Hormuz tankers
    x0 = SMALL_X[0]
    c.fill_rect(x0, SMALL_Y0, x0 + SMALL_W, SMALL_ART_Y1, PAPER)
    c.fill_rect(x0, 804, x0 + SMALL_W, SMALL_ART_Y1, NAVY)
    c.fill_rect(x0 + 16, 800, x0 + 118, 822, INK)
    c.fill_polygon([(x0 + 118, 800), (x0 + 136, 811), (x0 + 118, 822)], INK)
    c.fill_rect(x0 + 30, 788, x0 + 52, 800, INK)
    c.fill_rect(x0 + 58, 792, x0 + 66, 800, OCHRE)
    c.fill_ellipse(x0 + 122, 820, x0 + 134, 832, INK)
    for (mx0, my0, mx1, my1) in [(x0 + 128, 816, x0 + 128, 832), (x0 + 118, 824, x0 + 138, 824),
                                  (x0 + 121, 819, x0 + 135, 829), (x0 + 135, 819, x0 + 121, 829)]:
        c.draw_line(mx0, my0, mx1, my1, INK, 2)
    c.draw_line(x0 + 10, 824, x0 + 40, 824, PAPER, 2)
    c.draw_line(x0 + 60, 830, x0 + 100, 830, PAPER, 2)
    # (b) EU summit
    x0 = SMALL_X[1]
    c.fill_rect(x0, SMALL_Y0, x0 + SMALL_W, SMALL_ART_Y1, SAND)
    for i, fc in enumerate([NAVY, RED, PAPER, GREY, INK]):
        fx = x0 + 18 + i * 26
        c.draw_line(fx, 778, fx, 812, INK, 2)
        c.fill_rect(fx, 778, fx + 18, 788, fc)
    c.fill_rect(x0 + 66, 810, x0 + 90, 816, PAPER)
    c.fill_rect(x0 + 14, 816, x0 + 142, 824, INK)
    for cx in [x0 + 24, x0 + 56, x0 + 88, x0 + 120]:
        c.fill_rect(cx, 824, cx + 16, 834, NAVY)
    # (c) Ebola Congo
    x0 = SMALL_X[2]
    c.fill_rect(x0, SMALL_Y0, x0 + SMALL_W, SMALL_ART_Y1, PAPER)
    africa = [(x0 + 70, 776), (x0 + 96, 776), (x0 + 110, 781), (x0 + 118, 793),
              (x0 + 102, 808), (x0 + 90, 823), (x0 + 80, 831), (x0 + 72, 814),
              (x0 + 58, 801), (x0 + 48, 788), (x0 + 52, 779)]
    c.fill_polygon(africa, SAND)
    c.draw_polyline(africa + [africa[0]], INK, 2)
    c.fill_rect(x0 + 100, 776, x0 + 104, 790, RED)
    c.fill_rect(x0 + 94, 781, x0 + 110, 785, RED)
    # (d) Thanksgiving parade
    x0 = SMALL_X[3]
    c.fill_rect(x0, SMALL_Y0, x0 + SMALL_W, SMALL_ART_Y1, NAVY)
    c.fill_ellipse(x0 + 56, 774, x0 + 104, 802, OCHRE)
    c.draw_line(x0 + 72, 804, x0 + 76, 812, PAPER, 2)
    c.draw_line(x0 + 88, 804, x0 + 84, 812, PAPER, 2)
    c.fill_rect(x0 + 72, 812, x0 + 88, 822, PAPER)
    for i, fc in enumerate([PAPER, RED, OCHRE]):
        fx = x0 + 22 + i * 44
        c.fill_ellipse(fx, 820, fx + 12, 830, fc)
        c.fill_rect(fx + 1, 830, fx + 11, 834, fc)
        c.fill_rect(fx + 14, 828, fx + 26, 834, RED if fc == PAPER else PAPER)
    # (e) Kyiv
    x0 = SMALL_X[4]
    c.fill_rect(x0, SMALL_Y0, x0 + SMALL_W, SMALL_ART_Y1, SAND)
    c.fill_rect(x0 + 10, 806, x0 + 40, 834, NAVY2)
    c.fill_rect(x0 + 46, 796, x0 + 76, 834, NAVY2)
    c.fill_ellipse(x0 + 50, 788, x0 + 72, 800, NAVY2)
    c.fill_rect(x0 + 82, 812, x0 + 112, 834, NAVY2)
    c.fill_rect(x0 + 118, 802, x0 + 146, 834, NAVY2)
    c.fill_polygon([(x0 + 58, 774), (x0 + 98, 774), (x0 + 98, 800),
                    (x0 + 78, 818), (x0 + 58, 800)], OCHRE)
    c.fill_rect(x0 + 75, 782, x0 + 81, 806, INK)
    c.fill_rect(x0 + 66, 790, x0 + 90, 796, INK)
    # (f) UK migration
    x0 = SMALL_X[5]
    c.fill_rect(x0, SMALL_Y0, x0 + SMALL_W, SMALL_ART_Y1, PAPER)
    c.fill_polygon([(x0 + 16, 788), (x0 + 84, 788), (x0 + 100, 794),
                    (x0 + 84, 800), (x0 + 16, 800)], INK)
    c.fill_polygon([(x0 + 44, 788), (x0 + 58, 774), (x0 + 70, 788)], INK)
    c.fill_polygon([(x0 + 88, 788), (x0 + 100, 778), (x0 + 104, 788)], INK)
    c.fill_polygon([(x0 + 40, 800), (x0 + 52, 812), (x0 + 62, 800)], INK)
    c.draw_line(x0 + 128, 774, x0 + 128, 826, RED, 5)
    c.fill_polygon([(x0 + 116, 814), (x0 + 140, 814), (x0 + 128, 830)], RED)
    c.fill_ellipse(x0 + 16, 818, x0 + 48, 830, GREY)
    c.fill_ellipse(x0 + 36, 812, x0 + 64, 826, GREY)
    # small-scene captions (11pt label / 10pt caption; monospace is wider,
    # so the 11pt label is fitted to the 156px box)
    for sx, (lab, cap) in zip(SMALL_X, SMALL_CAPS):
        ls = c.fit_size(lab, 11, SMALL_W - 4)
        c.draw_text(sx + 2, SMALL_CAP1_Y, lab, ls, RED)
        cs = c.fit_size(cap, 10, SMALL_W - 4)
        c.draw_text(sx + 2, SMALL_CAP2_Y, cap, cs, INK)

    # Bottom strip y 872-1024: 27 titles by region (anchor moved to the
    # lead band). Columns rebalanced so no column exceeds 12 lines.
    # Titles 11pt, 12px leading.
    c.fill_rect(0, SMALL_RULE_Y, 1024, SMALL_RULE_Y + 2, INK)
    by_region = bottom_stories(stories)
    for ci, groups in enumerate(COL_GROUPS):
        cx = COL_X[ci]
        y = COL_START_Y
        for r in groups:
            c.draw_text(cx, y, r.upper(), 12, RED)
            y += COL_LEAD
            for s in by_region[r]:
                t = "• " + s["title"]
                fs = c.fit_size(t, 11, COL_W)
                c.draw_text(cx, y, t, fs, INK)
                y += COL_LEAD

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
