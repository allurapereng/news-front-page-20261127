# TEST_LOG — submission/ for news-image-20261127
Date: 2026-11-27 (local VM time, after fix)
Grader contract tested against: `python3 -P -s main.py`, no network,
MAKEFUN_OUTPUT_DIR=/output, repo read-only at /bot (simulated with
MAKEFUN_OUTPUT_DIR=/tmp/... and a Pillow-free venv).
NOT submitted to make.fun.

## Files tested
- main.py (Pillow-first + pure-stdlib fallback)
- stories.json — 36 stories, 7 regions, md5 450bcded683d23741385afdbccae5825
  (identical to code/stories.json)
- code/render.py — NOT modified (md5 9f1a7a01d806c11df976bbbc2dc075eb,
  timestamp 09:31, before this fix task)

## Test 1 — Pillow path (Pillow 10.2.0 present, this VM, Python 3.12.3)
Command (run twice, fresh output/ each time):
  cd submission && python3 -P -s main.py
Result:
  WROTE .../submission/output/image.png (1024, 1024) stories=36 regions=7 backend=pillow
  Run 1 md5: b98d3acc1703a59e5dbf87e576c17820
  Run 2 md5: b98d3acc1703a59e5dbf87e576c17820
  Deterministic: YES (identical md5)
  Size: 1024x1024 RGB, 97,435 bytes, chmod 644
  Time: ~0.26 s per run (limit 60 s)
  Note: md5 is IDENTICAL to the original code/render.py v2 output
  (final_submission.md: b98d3acc...), confirming the Pillow path is a
  faithful copy of the original logic.
  MAKEFUN_OUTPUT_DIR test: MAKEFUN_OUTPUT_DIR=/tmp/grader-out python3 -P -s main.py
  -> wrote /tmp/grader-out/image.png, same md5, chmod 644. PASS.

## Test 2 — Stdlib fallback path (Pillow hidden, venv without Pillow)
Command:
  python3 -m venv /tmp/venv-nopil
  /tmp/venv-nopil/bin/python -c "import PIL"  -> ModuleNotFoundError: No module named 'PIL' (confirmed)
  MAKEFUN_OUTPUT_DIR=/tmp/fb1 /tmp/venv-nopil/bin/python -P -s main.py
  MAKEFUN_OUTPUT_DIR=/tmp/fb2 /tmp/venv-nopil/bin/python -P -s main.py
Result:
  WROTE /tmp/fb1/image.png (1024, 1024) stories=36 regions=7 backend=stdlib
  WROTE /tmp/fb2/image.png (1024, 1024) stories=36 regions=7 backend=stdlib
  Run 1 md5: d1dde1d8c22a6e99c232a07d0595d200
  Run 2 md5: d1dde1d8c22a6e99c232a07d0595d200
  Deterministic: YES (identical md5)
  Size: 1024x1024 RGB, 49,579 bytes, chmod 644
  Time: ~0.23-0.25 s per run (limit 60 s)
  Valid PNG: verified — PNG signature, IHDR 1024x1024, opens in Pillow
  as RGB, pixel checks: (10,10) paper (246,241,231), (512,300) navy2
  (16,28,54), (512,550) paper.
  Visual check (fallback_preview.png, inspected during testing, then
  removed from the repo): masthead, headline
  "THANKSGIVING STORM CUTS POWER / TO NEARLY A MILLION", subhead,
  "800,000+", Kuwait/Gaza captions, and bottom columns are all readable
  as thick vector stroke letters.

## Bug found and fixed during fallback testing
- v1 fallback filled every closed glyph loop (O, 0, 8, D) as a solid
  rectangle, so "800,000+" and "NOVEMBER" rendered as black blocks
  (md5 98d4aab1a67a93ecd62f9f49bc2a36b4).
- Fix: draw ALL letter glyphs as strokes only; fill only tiny dots /
  bullets (".", ",", "•", "…"). Stroke width reduced from size*0.14
  to size*0.11 so 11pt column text does not smudge.
- After fix md5 changed to d1dde1d8c22a6e99c232a07d0595d200 and the
  fallback image is visually readable (see above).

## What the fallback does NOT match exactly
- Pillow uses proportional DejaVu Serif/Sans; fallback is monospace
  stroke capitals. Same layout, same coordinates, same stories and
  order, same colours — but small-column titles truncate more
  aggressively (monospace is wider) and the typeface looks like a
  stencil / poster font rather than a serif newspaper font.
- This is an intentional trade-off: if Pillow is present, the grader
  gets the exact original image (md5 b98d3acc...). If Pillow is absent,
  the grader still gets a valid, readable 1024x1024 front page instead
  of a ModuleNotFoundError crash.

## Round 3 fix — 2026-11-27 04:21 CST (entry.png, gate dev)
- Cause: round 2 entry 01a21c7e (29/29 checks pass, stage scored) failed the dev gate: "Wrote /output/entry.png" earned 0/1 — main.py wrote image.png, gate expects entry.png, so the house judge did not rate it.
- Fix: every output reference in main.py changed image.png -> entry.png (resolve_output MAKEFUN_OUTPUT_DIR + default output/, both local copies, docstring). No pixel/logic change.
- Re-test 2026-11-27 04:21 CST, `python3 -P -s main.py`:
  - Pillow: MAKEFUN_OUTPUT_DIR=/tmp/r3pillow -> WROTE /tmp/r3pillow/entry.png (1024, 1024) stories=36 regions=7 backend=pillow, md5 b98d3acc1703a59e5dbf87e576c17820 (IDENTICAL to before — pixels unchanged), 97,435 bytes, chmod 644.
  - Stdlib (Pillow blocked): MAKEFUN_OUTPUT_DIR=/tmp/r3stdlib -> WROTE /tmp/r3stdlib/entry.png (1024, 1024) backend=stdlib, md5 d1dde1d8c22a6e99c232a07d0595d200 (identical to before), 49,579 bytes.
- Verdict round 3: PASS both paths, output filename now entry.png as the gate requires.

## Caveats / limits
- Grader image is pinned python:3.13; local tests ran on Python 3.12.3
  (this VM) and a 3.12 venv without Pillow. Pure-stdlib code uses only
  json/os/struct/sys/zlib/pathlib/math — all in 3.13 stdlib.
- 512MB / 60s: both paths use ~0.25s and a single 3MB bytearray; well
  inside limits.
- Read-only repo: main.py only writes to the resolved output path
  (MAKEFUN_OUTPUT_DIR / --output / OUTPUT_PATH / output/) and tries a
  local entry.png copy only inside try/except OSError, so a read-only
  /bot cannot crash it.
- .makefun/owner.json: deliberately NOT created (needs the correct
  wallet address). See README.md "Before submit".

## Verdict
- Pillow path: PASS
- Stdlib fallback path: PASS
- Determinism (both paths, 2 runs each): PASS

---

## REBORN v2 — 2026-11-27 ~14:40 CST (rebuild, NOT submitted yet)
Reason: round-3 entry (01a21c8d) is live and scored (dev gate 4/4, judge
win rate 95.5969%, 8W/3D/1L) but provisional Top 10 sit at 98.9–99.1%.
QA critique (post_mortem.md): 30 bottom titles unreadable at thumbnail,
Kuwait scene most abstract, titles truncated with "…". This rebuild
closes those gaps before the 2026-11-29T00:00:00Z deadline. No GitHub
changes, no submit — build + test only.

### What changed (main.py rewritten, stories.json titles shortened)
1. KUWAIT redrawn (was abstract beige box): desert horizon + sun,
   quad-rotor drone silhouette (body + 4 arms + 4 rotor discs),
   flat ochre/red starburst on the ground, Italy tricolour + Kuwait
   flags on the ground line. Reads as "drone strike in desert".
2. GAZA redrawn (was 4 grey blocks): broken skyline with jagged tops,
   rubble triangles at bases, 2 flat grey smoke columns (kept inside
   the art box), minaret silhouette. Flat, tasteful, no gore.
3. 9 drawn scenes (was 3): lead storm-city + Kuwait + Gaza + 6 small
   scenes, each with a short caption — (a) Hormuz tankers (sea +
   tanker + spiked mine), (b) EU summit (5 flags + long table +
   chairs), (c) Ebola Congo (Africa outline + red clinic cross),
   (d) Thanksgiving parade (ochre balloon + basket + 3-piece band),
   (e) Kyiv (skyline + ochre shield with cross), (f) UK migration
   (plane silhouette + red downward arrow).
4. Layout rebalance: masthead 0–104 (kept), lead 116–408 = 292px /
   28.5% (was 45%), headline band 412–514, medium scenes 522–690,
   small scenes 698–830, bottom strip 844–1024. NO "..." anywhere:
   all 36 titles shortened in stories.json (facts/summaries/sources/
   urls untouched; region_counts and total unchanged) — bottom-list
   titles max 29 chars, all titles max 32 chars. Bottom strip lists
   the 27 non-scene stories grouped by REGION with bold red region
   headers, 12pt bold (Pillow) / 11pt (stdlib), full titles.
   Story accounting verified by script: 9 scene + 27 bottom = 36,
   zero overlap. "THE DAY IN NUMBERS 800,000+" anchor kept.
5. Kept what works: masthead, lead storm-city scene, headline
   "THANKSGIVING STORM CUTS POWER TO NEARLY A MILLION", palette,
   36 stories / 7 regions, determinism, offline, entry.png output,
   both render paths, same layout in both paths.
6. Fit safety: both paths now SHRINK a title 1pt at a time if it
   ever exceeds its box (fit_bold / fit_size) instead of truncating
   with "…". Measured fit-check (script, both paths): ZERO overflow
   at nominal sizes — no shrinking triggered. The "…" glyph still
   exists in the stdlib GLYPHS table but no rendered string contains
   it (verified) and no truncation code remains in either path.
7. New stdlib "$" glyph added (Brent title "Brent oil up to $96.57").
8. Flag green (0,122,61) used ONLY for the two small Kuwait-scene
   flags (Italy/Kuwait need it); documented in the code header.

### Test 1 — Pillow path (Pillow 10.2.0, Python 3.12.3)
Commands (2 runs, fresh dirs):
  MAKEFUN_OUTPUT_DIR=/tmp/rb-p1 python3 -P -s main.py
  MAKEFUN_OUTPUT_DIR=/tmp/rb-p2 python3 -P -s main.py
Result:
  WROTE /tmp/rb-p1/entry.png (1024, 1024) stories=36 regions=7 backend=pillow
  WROTE /tmp/rb-p2/entry.png (1024, 1024) stories=36 regions=7 backend=pillow
  Run 1 md5: 0f5ac6d946ace4e00f68decf37074a4f
  Run 2 md5: 0f5ac6d946ace4e00f68decf37074a4f
  Deterministic: YES. Size: 1024x1024 RGB, 105,496 bytes, chmod 644.
  Time: ~0.25 s per run (limit 60 s).
  Intermediate md5 before headline-spacing fix: e681ebef… (superseded);
  before numbers-size fix: 879a8bdd… (superseded).

### Test 2 — Stdlib fallback path (Pillow hidden, /tmp/venv-nopil2)
Venv recreated (old /tmp/venv-nopil was cleaned): `python3 -m venv
/tmp/venv-nopil2`; `import PIL` -> ModuleNotFoundError (confirmed).
Commands (2 runs):
  MAKEFUN_OUTPUT_DIR=/tmp/rb-s1 /tmp/venv-nopil2/bin/python -P -s main.py
  MAKEFUN_OUTPUT_DIR=/tmp/rb-s2 /tmp/venv-nopil2/bin/python -P -s main.py
Result:
  WROTE /tmp/rb-s1/entry.png (1024, 1024) stories=36 regions=7 backend=stdlib
  WROTE /tmp/rb-s2/entry.png (1024, 1024) stories=36 regions=7 backend=stdlib
  Run 1 md5: f742cae226b376d086e8b6305253aa30
  Run 2 md5: f742cae226b376d086e8b6305253aa30
  Deterministic: YES. Size: 1024x1024 RGB, 49,544 bytes, chmod 644.
  Valid PNG: opens in Pillow as RGB; pixel checks match Pillow path
  ((10,10) paper, (512,200) navy, (300,560) sand, (700,560) Gaza
  building, (594,740) parade navy — identical in both paths).

### Test 3 — Grader-style runs (Pillow)
  MAKEFUN_OUTPUT_DIR=/tmp/grader-sim python3 -P -s main.py
    -> /tmp/grader-sim/entry.png, md5 0f5ac6d946ace4e00f68decf37074a4f
  python3 -P -s main.py --output /tmp/flag-test.png
    -> md5 0f5ac6d946ace4e00f68decf37074a4f (identical)
  Default run `python3 -P -s main.py` writes submission/output/entry.png,
  md5 0f5ac6d946ace4e00f68decf37074a4f (identical). Deliverable render
  is at submission/output/entry.png.
  No network/API references in main.py (grep urllib|requests|socket|
  http.|urlopen|API_KEY -> none). No randomness, no time dependence.

### Bugs found and fixed during REBORN testing
- "800,000+" at 44pt Serif Bold measured 235.8px — overflowed the
  208px numbers block into column 1. Fix: numbers at 36pt in BOTH
  paths (Pillow 193.0px, stdlib 201.6px — both fit 208px).
- Stdlib headline lines touched: 33pt stroke glyphs are 33px tall
  with 4px strokes, so the 36px line gap left ~1px. Fix: headline
  ys moved to 412 / 454 / 494 in BOTH paths (shared constants) —
  7–8px clear gap in stdlib, airier in Pillow too.

### Visual QA (both renders viewed by builder)
- Pillow: masthead clean; lead storm-city reads (lightning, rain,
  lit windows, fallen line); headline bold and clear; Kuwait drone +
  flags + starburst read at a glance; Gaza broken skyline + smoke +
  minaret read; all 6 small scenes recognisable with captions;
  bottom region columns readable, no "...", numbers anchor clear.
  Full bleed, no frame/border/shadow/glow/blur/3D.
- Stdlib: same layout, same scenes, all text readable as stroke
  capitals; headline gap fixed; bottom columns dense but legible.
- Known trade-offs (accepted): stdlib typeface is stencil-like
  vs Pillow's DejaVu serif (same as v1); Gaza smoke columns are
  small grey puffs, not tall plumes (constrained to the art box);
  the 36pt "800,000+" is smaller than v1's 52pt (needed to fit the
  narrower numbers block beside 3 title columns).

### Self-QA checklist (REBORN v2)
- [x] 1024x1024, RGB, entry.png, chmod 644
- [x] Full bleed, >=80% canvas, no frame/border/shadow/glow/blur/3D
- [x] 36 stories, 7 regions, all countable (9 scene captions + 27 titles)
- [x] 9 drawn scenes (brief: draw scenes, not icons/text blocks)
- [x] Kuwait scene concrete (drone + flags + starburst)
- [x] Gaza scene concrete (broken skyline + smoke + minaret)
- [x] No "..." truncation anywhere (measured fit, zero overflow)
- [x] No invented facts (titles shortened only, summaries/sources/urls intact)
- [x] Deterministic: Pillow 2 runs identical, stdlib 2 runs identical
- [x] Offline, no network, no API keys, ~0.25 s/run
- [x] Both paths same layout (shared band constants, pixel spot-checks match)

### Files changed (submission/ only)
- main.py: full rewrite (REBORN v2 layout), 39,474 bytes,
  md5 03f6342339f5eada36967a986256bca2
- stories.json: titles only (md5 8a4804cd2b44a581a6d304a1449ca506)
- output/entry.png: Pillow render, md5 0f5ac6d946ace4e00f68decf37074a4f
- TEST_LOG.md: this section appended

### Verdict REBORN v2
- Pillow path: PASS (md5 0f5ac6d946ace4e00f68decf37074a4f, 2 runs identical)
- Stdlib fallback path: PASS (md5 f742cae226b376d086e8b6305253aa30, 2 runs identical)
- Determinism (both paths, 2 runs each): PASS
- Ready for parent verification + submit (repo/commit/submit NOT done by builder).
