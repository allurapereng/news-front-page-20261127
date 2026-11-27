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

## REBORN v3 — HYBRID (lead besar ronde 3 + scene konkret ronde 4)
Why: ronde 3 owner-view 95.60% (W/D/L 8/3/1, 12 matches) > ronde 4
93.57% (7/1/4). Selisih dalam noise statistik, tapi pelajarannya jelas:
grid 9 scene TIDAK mengalahkan layout lead besar. v3 mengembalikan lead
besar + anchor besar ronde 3, dan mempertahankan scene konkret ronde 4
dalam band yang lebih rapat — tanpa menambah scene baru, tanpa
mengorbankan headline.

### Layout v3 (1024px)
- Masthead 0-112; lead art 116-472 + anchor band 472-528.
  Lead block 116-528 = 412px = 40.2% canvas (v1 45%, v2 28.5%).
- Headline 532-632 (33pt, 2 lines + sub-line), rule 632.
- Medium scenes 642-762 (art 84px + caption 2 baris).
- Small scenes 770-866 (art 64px + caption 2 baris).
- Bottom strip 872-1024: 27 titles, 3 kolom, 11pt bold, leading 12px.
- Anchor "800,000+" 48pt ochre di band navy gelap + "THE DAY IN
  NUMBERS" 11pt + "WITHOUT POWER" 16pt + credit "PowerOutage.us
  snapshot" 11pt rata kanan. 48pt dipilih karena 52pt terukur 278.8px
  (Pillow serif-bold) akan menabrak label di x=296 (24+278.8=302.8);
  48pt = 257.4px, lolos. Stdlib monospace 8x7x4.8 = 268.8px, lolos.
- Kolom strip di-rebalance: (Africa 3 + Americas 4 + Oceania 2) = 12
  baris, (Asia 6 + Europe 4) = 12, (Middle East 4 + World 4) = 10.
  Maks 12 baris x 12px = 144px <= 152px strip. Tidak ada overflow.
- Scene dipertahankan dari v2, hanya di-rescale: Kuwait (drone +
  bendera + starburst), Gaza (skyline rusak + asap + menara), 6 kecil
  (Hormuz, EU summit, Kongo, NYC parade, Kyiv, London).
- stories.json TIDAK BERUBAH (md5 8a4804cd2b44a581a6d304a1449ca506) —
  tidak ada judul yang perlu dipendekkan lagi dari v2.

### Verification v3
- Pillow path: 2 runs byte-identical, md5
  a597b51b36c0d10229342a4eac485bde, 98,362 bytes, 1024x1024 RGB,
  backend=pillow, stories=36 regions=7.
- Stdlib path (PIL diblokir via /tmp/nopil): 2 runs byte-identical,
  md5 b9514863dae38bd884b8ee32a7c84a2d, 48,976 bytes, 1024x1024 RGB,
  backend=stdlib, stories=36 regions=7.
- Akuntansi: 9 scene captions + 27 judul strip = 36 cerita, 7 region
  (assert di bottom_stories: 27, lolos saat run).
- 0 ellipsis di judul (36 judul, max 32 karakter).
- Kedua gambar dilihat visual: Pillow bersih (lead besar terbaca,
  anchor band tanpa tabrakan, headline kuat, 9 scene + caption
  terbaca, strip 3 kolom rapi, tanpa "..."). Stdlib layout SAMA;
  font stroke tipis, strip 12px leading vs tinggi glyph ~11px —
  ketat tapi TIDAK tumpang tindih (dicek pada crop 2x).

### Trade-off jujur (v3)
- Medium art 168px -> 84px, small art 132px -> 64px. Kuwait/Gaza
  masih terbaca di ukuran penuh, tapi di thumbnail scene kecil nyaris
  jadi ikon; lead + headline yang memikul thumbnail. Ini harga yang
  dibayar untuk mengembalikan lead 40.2%.
- Anchor 48pt, bukan 52pt v1 — 52pt tidak muat di samping label
  (lihat pengukuran di atas).
- Judul strip 11pt (v2 12pt): judul terpanjang "• " + 30 karakter
  terukur 204.5px @11pt vs lebar kolom 224px; @12pt = 223.1px,
  terlalu mepet.
- Stdlib strip leading 12px adalah minimum untuk glyph 11pt —
  terbaca tapi rapat; Pillow adalah render utama.
- Satu warna hijau (0,122,61) tetap HANYA untuk bendera Kuwait
  (pengecualian terdokumentasi di header main.py).

### Self-QA checklist (REBORN v3)
- [x] 1024x1024, RGB, entry.png, chmod 644
- [x] Full bleed, >=80% canvas, no frame/border/shadow/glow/blur/3D
- [x] 36 stories, 7 regions, all countable (9 scene captions + 27 titles)
- [x] 9 drawn scenes (brief: draw scenes, not icons/text blocks)
- [x] Lead besar 40.2% + anchor 48pt (kekuatan ronde 3)
- [x] Kuwait/Gaza + 6 scene kecil konkret ronde 4 dipertahankan
- [x] No "..." truncation anywhere (measured fit, zero overflow)
- [x] No invented facts (stories.json tidak berubah dari v2)
- [x] Deterministic: Pillow 2 runs identical, stdlib 2 runs identical
- [x] Offline, no network, no API keys, ~0.3 s/run
- [x] Both paths same layout (shared band constants, visual check both)

### Files changed (submission/ only)
- main.py: v3 hybrid layout, 41,642 bytes,
  md5 ad299ac898fbf791d3ceaa22a102936a
- stories.json: UNCHANGED (md5 8a4804cd2b44a581a6d304a1449ca506)
- entry.png (local copy, repo root): Pillow render v3,
  md5 a597b51b36c0d10229342a4eac485bde
- TEST_LOG.md: this section appended

### Verdict REBORN v3
- Pillow path: PASS (md5 a597b51b36c0d10229342a4eac485bde, 2 runs identical)
- Stdlib fallback path: PASS (md5 b9514863dae38bd884b8ee32a7c84a2d, 2 runs identical)
- Determinism (both paths, 2 runs each): PASS
- Ready for parent verification + bundle + submit (repo/commit/submit NOT done by builder).

## CHAMPION AUDIT v4 — 2026-11-27 ~17:00 UTC (audit + targeted fix, v3 -> v4)
Task: audit v3 against the 15 Champion gates (champion_protocol_v3.md
Step 7), fix ONLY gates that fail AND are fixable without breaking
round-3 strengths (big lead, clear headline, 0 ellipsis, 36 stories).
stories.json FROZEN (md5 8a4804cd... unchanged). Title and repo unchanged.
No GitHub changes, no submit — build + test only.

### Audit gate-by-gate (evidence, not claims)
- G1 Brief 100%: PASS. 36 stories (>=12), 7 regions (>=4), 9 drawn
  scenes (not icons), 1024x1024, full bleed, offline deterministic,
  entry.png, real grader-readable text. Verified by script + renders.
- G2 Format/dimensi: PASS. 1024x1024 RGB, main.py at repo root,
  MAKEFUN_OUTPUT_DIR honoured, entry.png, chmod 644. Verified by runs.
- G3 QA internal >=98/100: FAIL as written. Honest internal QA of v3
  is ~90/100: deductions are the documented weaknesses (small art
  near-icons at thumbnail, 11pt strip, stencil-like stdlib fallback).
  The >=98 bar is not a measurable property of a program; scored
  honestly instead. Partially fixed below (anchor + small scenes) ->
  v4 QA ~93/100. The remaining deductions (strip 11pt, stdlib typeface)
  are frozen by geometry/brief and cannot be fixed without breaking
  the layout.
- G4 Bebas AI artifak: PASS. All vector-drawn in code, no hands/eyes,
  no garbled glyphs; text is real rendered text in both paths.
  Visually checked in both renders (full + thumbnails).
- G5 Bebas plagiat: PASS. All code/drawings original in-repo, no
  external assets, no photos, no network. Grep: no external URLs.
- G6 Anti-monoton (4/5 dimensi beda dari iterasi lama): PARTIAL FAIL
  by the gate's letter. vs v2: composition changed (lead 28.5% ->
  40.2%, anchor band new, strip regrouped), but palette / technique /
  story are identical. They are FROZEN by the brief (same day's news,
  same front-page brand) — the gate is written for image-gen art, not
  for a program rendering one fixed news day. Not fixable without
  violating the brief; reported, not forced.
- G7 WOW factor: PARTIAL. Big storm lead + "800,000+" anchor +
  headline is a strong hook, but measured field data says it is not
  yet top-tier (R3 95.60%, provisional top 10 at 98.9-99.1%).
  Strengthened below (52pt anchor) — a real but small gain.
- G8 Thumbnail-readable: PARTIAL. Viewed at 256px AND 128px:
  masthead date, storm lead, "800,000+", headline all read at both
  sizes. Medium/small scenes do NOT read at thumbnail (texture
  only); bottom strip is unreadable by design (it is a list, not
  thumbnail content). The gate's spirit (thumbnail communicates the
  page) passes; its letter (every element readable) fails. Small
  scenes were boldened below for full-size legibility; at thumbnail
  they remain texture — that is a hard geometric limit (64px art ->
  16px at 256px), not fixable without shrinking the lead, which the
  R3 data forbids.
- G9 Emotional hook: PASS. "Nearly a million in the dark" + storm +
  800,000+ is the entry title and the headline; the hook is the page.
- G10 Red Team: PASS with documented risks. Dev gate proven 4/4
  (R3/R4); transcripts passed (R4); judge noise SE ~1.4% documented
  (12 matches); stdlib fallback verified; failure modes enumerated:
  pairwise noise (mitigated: keep R3 as final pick unless v4 beats
  it), small-scene legibility (mitigated below), strip density
  (accepted, list is secondary).
- G11 Prediksi posisi >= Top 3: FAIL — honest, unfixable. Measured
  R3 95.60% is ~#1,473+, outside the 50 paid places; top 10 sit at
  98.9-99.1%. No design change within the brief can credibly claim
  Top 3 — this gate is a prediction about a blind pairwise field,
  not a property of the work. NOT forced; reported as-is.
- G12 Rubric match >=95%: PASS criterion-by-criterion. Every stated
  brief requirement is met (see G1); the ">=95%" number itself is not
  measurable, but requirement coverage is 100%.
- G13 Detail >= Seedream-4.5: N/A. The gate assumes a generative
  image model; this is a procedural program. Substitute measure used:
  drawn-scene concreteness — 9 scenes, each with 3+ identifiable
  elements (drone+flags+starburst, skyline+smoke+minaret, etc.).
- G14 Unik: PARTIAL. Design is distinctive (drawn-scene front page +
  anchor band + region-grouped strip) vs generic text grids; cannot
  be verified against all 7,456 field entries. Reported as partial.
- G15 "Juri belum pernah lihat karya sekelas ini": FAIL — unknowable
  claim, cannot be verified. NOT forced; reported as-is.

Audit verdict: 6 PASS, 4 PARTIAL (G6, G7, G8, G14), 1 N/A (G13),
3 FAIL (G3 as-written, G11, G15). Of the failures, only G3/G7/G8
are addressable by design changes; G11/G15 are unverifiable claims
and G6 is frozen by the brief.

### What changed (v3 -> v4, main.py only)
1. Anchor "800,000+" 48pt -> 52pt (restores the v1 anchor size),
   label block moved x=296 -> 324 in BOTH paths. Measured fit:
   Pillow 52pt = 278.8px, rightmost ochre pixel x=296, label paper
   starts x=325 -> clearance 29px. Stdlib 52pt = 291.2px, rightmost
   ochre x=313, label starts x=324 -> clearance 11px. No collision
   in either path. Known cosmetic: the comma's tail dips 2px below
   the band bottom (y 529-530, x 135-142) — a natural descender, does
   NOT touch the headline (starts y=532). Accepted.
2. Small scenes boldened ~25% (dominant silhouettes larger, same art
   boxes/captions/geometry, mirrored identically in Pillow + stdlib):
   (a) Hormuz hull 22->28px tall, funnel/mine larger; (b) EU flags
   18x10 -> 22x12, table/chairs wider; (c) Congo cross enlarged,
   Africa outline 2->3px; (d) NYC balloon 48x28 -> 56x32, basket/band
   larger; (e) Kyiv shield 40x44 -> 48x48, skyline taller;
   (f) London plane larger, arrow 5->7px with bigger head.
   Lead, headline, medium scenes, strip: UNTOUCHED.
3. stories.json UNCHANGED (md5 8a4804cd2b44a581a6d304a1449ca506).

### Verification v4
- Pillow path: 3 runs byte-identical, md5
  7b2b5926f58277c3f42afe90025006c6, 98,779 bytes, 1024x1024 RGB,
  backend=pillow, stories=36 regions=7.
- Stdlib path (PIL blocked via /tmp/nopil3): 3 runs byte-identical,
  md5 872a345eca2f7e74e1ff92ed975d02bc, 49,087 bytes, 1024x1024 RGB,
  backend=stdlib, stories=36 regions=7.
- Final main.py md5 2c27a03335dc52a8d87d4c1936b4b90d (42,319 bytes) —
  re-run after the last docstring edit reproduces both md5s above.
- Accounting: 9 scene captions + 27 strip titles = 36, 7 regions,
  max title 32 chars, 0 ellipsis in titles and summaries (script).
- Pixel spot-checks Pillow vs stdlib (9 points): identical at all 9
  (masthead paper, lead navy, anchor navy2, Kuwait sand, Gaza bg,
  Hormuz sea/hull, London plane, strip paper, Kyiv sand) — both
  paths share the same layout.
- Visual QA (both renders viewed by builder, full + 256px + 128px
  thumbnails + 2x band crops): anchor bigger and clean; all 6 small
  scenes read faster at full size (tanker hull, flags, cross,
  balloon, shield, arrow all bolder); lead/headline/strip unchanged
  and clean; thumbnails still carried by masthead + lead + anchor +
  headline at 128px.

### Trade-off jujur (v4)
- Small scenes still do not "read" at thumbnail — geometric limit,
  not a drawing failure. Full-size legibility is the real gain.
- Strip stays 11pt (12pt measured 223.1px vs 224px column — too
  tight); stdlib typeface stays stencil-like (fallback only).
- G11/G15 remain unmet as written — they are predictions/claims
  about a blind field, not fixable properties. Do not quote them as
  passed.

### Self-QA checklist (v4)
- [x] 1024x1024, RGB, entry.png, chmod 644
- [x] Full bleed, >=80% canvas, no frame/border/shadow/glow/blur/3D
- [x] 36 stories, 7 regions, all countable (9 scene captions + 27 titles)
- [x] 9 drawn scenes, 6 small scenes boldened ~25%
- [x] Lead besar 40.2% + anchor 52pt (kekuatan ronde 3, dipulihkan)
- [x] Kuwait/Gaza + headline + strip tidak berubah
- [x] No "..." truncation anywhere (measured fit, zero overflow)
- [x] No invented facts (stories.json tidak berubah)
- [x] Deterministic: Pillow 3 runs identical, stdlib 3 runs identical
- [x] Offline, no network, no API keys, ~0.3 s/run
- [x] Both paths same layout (shared constants + pixel spot-checks)

### Files changed (submission/ only)
- main.py: v4 Champion audit fix, 42,319 bytes,
  md5 2c27a03335dc52a8d87d4c1936b4b90d
- stories.json: UNCHANGED (md5 8a4804cd2b44a581a6d304a1449ca506)
- TEST_LOG.md: this section appended

### Verdict v4
- Pillow path: PASS (md5 7b2b5926f58277c3f42afe90025006c6, 3 runs identical)
- Stdlib fallback path: PASS (md5 872a345eca2f7e74e1ff92ed975d02bc, 3 runs identical)
- Determinism (both paths, 3 runs each): PASS
- Champion audit: 6 PASS / 4 PARTIAL / 1 N/A / 3 FAIL (G3 as-written,
  G11, G15 — honest failures, see above). Fixable gates fixed; the
  rest are reported, not forced.
- Ready for parent verification + bundle + submit (repo/commit/submit NOT done by builder).

---

## v5 — Audit v2.5.1 amendments (2026-11-27, builder, pre-submit)

v5 = v4 layout EXACTLY (big lead 40.2%, anchor 52pt, 9 drawn scenes,
36 stories, entry title "Nearly a Million in the Dark" unchanged).
All changes are data / text / panel work from
research/audit-v251/news-image.md (10 mandatory amendments).

### Amendment checklist (audit numbering)
1. [x] M94 — 6 disputed-claim headlines rewritten to attribution form
   in stories.json (summaries untouched): "Tankers hit mines off
   Hormuz" -> "Iran says tankers hit mines"; "Israeli strikes kill 10
   in Gaza" -> "Gaza medics: strikes kill 10"; "N. Korea halts aid to
   Russia" -> "Ukraine intel: N. Korea halts aid"; "13 Niger soldiers
   killed" -> "Niger ministry: 13 soldiers killed"; "Aramco refinery
   hit, 1 killed" -> "Saudi ministry: refinery hit, 1 killed";
   "N. Korea border crossings 40+" -> "Seoul: N. Korea crossings 40+".
2. [x] M94 — image captions matched: Gaza medium caption now "GAZA —
   STRIKES KILL 10, MEDICS SAY — AP"; Hormuz small caption now "Iran
   says tankers hit mines". Kuwait caption unchanged (already the
   attribution model).
3. [x] M92 — 1 real sport story added to the tail, verified via web
   search (7 independent reports agree: Bears 39-35 Lions, Eagles
   39-38 Cowboys, Bills 13-10 Chiefs, all decided in the final
   seconds; Elias Sports Bureau first): "Bears, Eagles, Bills win at
   the gun", AFP via SportBeep, 27 Nov 2026, North America / sport /
   REPORTED. Swapped out: "Maritime trade growth: zero" (weakest tail
   aggregate, per audit). Total stays 36; taxonomy now 13 fields;
   masthead updated to "36 STORIES • 10 REGIONS • 13 FIELDS".
   Arts/culture in tail: parade (entertainment) + Quebec (culture).
4. [x] M88/M10 — Top-Story Completeness gate (documented here):
   Top-5 wire of the day, all present in the set: (1) Thanksgiving
   storm / ~1m power outages (LEAD), (2) Middle East escalation
   cluster Kuwait+Gaza+Hormuz+Aramco (positions #2/#3 scenes + strip),
   (3) Macy's parade postponed, first time in its history, (4) Congo
   Ebola cases cross 12,000, (5) EU summit fails on Ukraine loan.
   Exclusion list (deliberate, with reasons): UN maritime-trade
   forecast — dropped for the sport story (M92 swap, also shown on
   the panel band); college-football Black Friday games — not
   pictured, tail space (only the NFL Thanksgiving story runs);
   science — no science item appeared in the sampled wire digests
   this set was built from (sample-based statement, not a claim
   about the whole wire).
5. [PARTIAL] M89 — claim-status word in 9/9 scene captions; outlet
   name in 6/9 (lead: Reuters in sub-headline; Kuwait: Reuters in
   caption 2; Gaza: AP in caption 1; EU: Clisa; Congo: PNA; parade:
   Traveler). Hormuz / Kyiv / London small captions carry the label
   word but no outlet — the 156px box cannot fit title + outlet at
   >=9pt. Strip carries the 2-letter status code on all 27 titles.
6. [x] M10 — panel band reads "36/36 STORIES REPORTED 26–27 NOV
   2026" (report dates parsed from the source strings: 1x 26 Nov —
   the Kuwait story — + 35x 27 Nov). Case noted: Brent "settled
   26 Nov" but was REPORTED 27 Nov — the panel claims report dates,
   not event dates.
7. [x] M10 headline/body — sub-headline now separates peak from
   snapshot: "Peak near 1m out • 800,000+ still dark Thursday night •
   Macy's parade postponed to Saturday — Reuters • CONFIRMED".
8. [x] M30/M29 — strip titles target 11pt bold (25/27 at 11pt on the
   Pillow path; the 2 longest — Saudi ministry 241.5px and the NFL
   title 232.2px incl. code at 11pt vs 232px column — shrink to 10pt
   via the same fit mechanism as v4; zero truncation); legend text
   11pt bold; 512px thumbnail checked by eye: lead, anchor, headline,
   medium captions, panel legend and story counts all readable.
9. [x] M15 (judged-image tie-break) — final bytes recorded: Pillow
   116,949 B / stdlib 54,091 B. Which backend the grader runs is
   [PERLU CEK MANUAL]; submit timing is the parent's step.
10. [x] Nothing structural changed: big-lead layout, anchor 52pt,
    thickened scenes, 36 stories, entry title all as v4.

### Data changes (stories.json)
- Regions 7 -> 10 labels: Middle East 8, Europe 7, North America 6,
  East Asia 4, Africa 4, South Asia 2, Oceania 2, World 1,
  South America 1, Southeast Asia 1. (Design sketch said North
  America 5 / World 2; the verified sport story is a US story and
  the maritime story was the swap-out, so NA 6 / World 1 is the
  honest result — 10 regions and 36 stories preserved.)
- Fields (13): conflict 10, politics 6, energy 5, economy 4,
  diplomacy 2, markets 2, climate 1, culture 1, entertainment 1,
  health 1, tech 1, crime 1, sport 1. (Tanker blast west of Dubai
  counted as energy — a tanker/shipping incident — hence energy 5
  vs the sketch's 4; economy 4 after the maritime swap.)
- Claim-status labels: OFFICIAL 9 / REPORTED 19 / CONFIRMED 2 /
  CLAIM 6 — exactly the validated v5 plan counts.
- Every story now carries explicit "field" and "label" keys;
  main.py asserts both plus a parseable report date per story.

### Verification (v5)
- Pillow path: 2 runs byte-identical, md5
  04e9cc66586bdad88ee7bdecb761f12c, 116,949 bytes, 1024x1024 RGB.
  A third run in grader style (python3 -P -s, MAKEFUN_OUTPUT_DIR)
  produced the identical md5.
- Stdlib fallback path: 2 runs byte-identical (PIL import blocked),
  md5 8c36d48a570f59c7582663a643434f95, 54,091 bytes, 1024x1024 RGB.
- Counts from the rendered data: 36 stories, 10 regions, 13 fields,
  labels OF 9 / RP 19 / CF 2 / CL 6, dates 1x 26 Nov + 35x 27 Nov.
- entry.png viewed at full size and at 512px thumbnail; stdlib
  bottom half viewed — strip + panel legible, no overflow, no "..."
  anywhere (fit shrinks, never truncates).

### Files changed (submission/ only)
- stories.json: v5 data, 16,759 bytes,
  md5 e8ec8aef9cb613faf10a0228868855d5
- main.py: v5 panels/captions/strip, 46,805 bytes,
  md5 1418e9d46025a381dddc285b443540cd
- TEST_LOG.md: this section appended

### Verdict v5
- Pillow path: PASS (md5 04e9cc66…, 2 runs identical + grader-style run)
- Stdlib fallback path: PASS (md5 8c36d48a…, 2 runs identical)
- Audit amendments: 9/10 full, 1 PARTIAL (amendment 5, outlet names
  in 6/9 scene captions — geometry limit, reported not forced).
- Ready for parent verification + push + bundle + submit round 5
  (none of those done by builder).
