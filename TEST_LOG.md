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
