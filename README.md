# VALEV — Valorant kill-prop EV engine (v7.28)

A local program that fetches real vlr.gg box scores, models kill props with your
v6 hit-rate engine, and tells you what to bet. Runs on your PC (or a $6 server).
Zero AI in the data path — every number is parsed from real match data.

## Pre-veto battle plan (v7.15) — no more waiting on the veto

Drop the odds screenshots in and the engine now prices **every map the veto
could land on**, up front: for each map in the current pool it runs the same
combo-first model you'd get after the veto (each player's usual agent THERE),
against every line it read. You get:

- **🔥 FIRE NOW** — bets that are EV+ with medium/high-trust samples across
  ≥55% of the *likely* vetoes (weighted by how often both teams actually play
  each map), never negative on any trusted map, covered on ≥70% of likely
  vetoes, AND whose edge survives a Wilson lower-bound on the model % (so a
  hot 6-map sample can't fake it). These are safe to place before the veto.
- **IF <MAP> sheets** — one ranked bet sheet per map ("if Breeze: bipo (Raze)
  OVER 13.5 @1.63 — model 68%, HIGH, stake ฿…"), each with a ⭐ that locks
  that map in the cart. The second the veto drops, your bets are already sorted.
- **Best-edge matrix** — players × maps at a glance, veto odds under each map.
- **📋 copy this plan** — the whole thing as text for your notes.
- Everything is still gated **medium/high confidence + EV ≥ 3%**, and each bet
  shows ✓ solid (edge holds at the conservative %) or "point-est only".

The OCR now also understands **Map 1 / Map 2 / Maps 1–2** section headers, so
the same 14.5 on two maps is two separate bets, and Maps 1–2 totals are routed
to the two-map resampler instead of being mispriced as single-map lines. Every
over/under pair is vig-checked: a pair that implies <100% is flagged ⚠ misread.

## Run it

**Windows:** double-click `start-windows.bat` (needs Python from python.org —
tick "Add to PATH" when installing). A browser tab opens by itself. No password.

**Mac/Linux:** `python3 server.py`

**On a server (24/7, iPhone, real HTTPS):** see `deploy/DEPLOY.md`.

## Screenshot the odds — multi-image (v7.13)

Drop in **several screenshots at once** (Ctrl+click, or tap multiple). Phone
screenshots work fine — screenshot the board on your phone, move the images to
the PC, select them all. VALEV reads each one and **merges** them: new lines for
the same player get combined, new players get added, duplicates are ignored. So
a whole match spread across 4-8 screenshots analyses as one. The results header
shows how many players were merged from how many images.

## Screenshot the odds (v7.12) — the real speed fix

Stop typing lines. **Capture the whole odds board in one image and drop it in.**
See OCR-SETUP-WINDOWS.txt for the 5-minute one-time install (Tesseract + two
Python packages). After that: open a match, use the purple SCREENSHOT THE ODDS
box, choose your full-page screenshot, and it reads every player's every line at
once, then shows you exactly which bets to place — ranked, with stake — and an
"add to cart" button on each. OCR fills the odds ONLY; the model is untouched,
and every number it read is shown so you verify before betting.

To capture the full board in one image (Chrome, PC): F12 -> Ctrl+Shift+P -> type
"screenshot" -> "Capture full size screenshot". Grabs the entire scrolling page.

## The fast workflow (v7.11)

1. Open a match, hit **⚡ FETCH REAL MATCH LOGS** (pulls everyone's last 40 maps;
   cached 12h so it's instant after).
2. **⭐ SHORTLIST** interesting players (pre-veto). They collect in the **CART**
   tab across all matches.
3. When the veto drops, tap the map — every card re-prices to the combo.
4. **FAST MODE:** in the checker, paste the book's whole line grid (13.5/14.5/15.5,
   Map 1/Map 2 — all at once). The tool tests every line and tells you which one
   and which side is the bet, or "next player." No more type-one-line-get-SKIP.
5. Or read the **TARGET PRICE** headline: it tells you the break-even odds
   *before* you check the book. Glance once, done.
6. **🎯 BET QUEUE** (Cart tab): shows only EV+ bets with side, odds, ¼-Kelly
   stake. Place on your book, tap ✓ placed → auto-logs to the bet sheet.

## New in v7.28 — variance armor (no, not AI agents)

- **Per-bet stake alarm.** Any single stake above ~5% of the current
  bankroll gets a red alarm with the math — oversizing is how perfect models
  go broke. (The screenshots that prompted this had 35–50% single-bet
  stakes on a fresh bankroll.)
- **Tilt guard.** Three consecutive settled losses raise a banner showing
  how often a 0–3 stretch happens at your model's own average win rate,
  with one instruction: don't raise stakes to chase; at 6 straight, pause
  and re-verify inputs instead.
- **Variance reality panel** on the bet sheet: probability of a 2W–3L-or-
  worse start, and the longest losing streak to *expect* per 100 bets, at
  your model's average — so a normal streak stops feeling like a broken
  model.
- Why not "AI agents"? An LLM narrating matches adds confident,
  uncalibrated vibes and breaks the every-number-traceable guarantee. The
  edge lives in verified data + capped stakes + surviving variance.

## New in v7.27 — the professional-bettor pass

- **CLV tracking (the pro metric).** Each bet-sheet row has a "close" field:
  type the closing odds on your side and the stats show avg CLV and how
  often you beat the close. Consistently beating the close is the single
  best proof you're a winning bettor — it shows up hundreds of bets before
  profit does.
- **Model calibration table.** Settled bets are bucketed by what the model
  claimed (50–60 / 60–70 / 70%+) vs what actually happened — the model gets
  audited by your own results, in the open.
- **No-vig fair odds.** When both sides are typed, cards show the market's
  vig-stripped probability next to the model's; a 20pp+ disagreement raises
  an amber "check your inputs" flag — huge gaps are usually a wrong
  map/agent/stat, not free money.
- **Cart RISK CHECK.** Three+ teammate kill OVERs in one match get flagged
  as correlated (they ride the same rounds count — closer to one big pace
  bet than three edges), and any match eating >10% of the bankroll gets an
  exposure warning.
- **Stand-in/bench detector.** A player whose log has zero of the team's
  last 3 team-maps gets flagged — roster moves make old samples lie.

## New in v7.26 — iPhone paste, solved properly

- iOS web pages have **no Select All** — dragging selection handles across a
  long odds page is misery. Fix: a one-time **"Copy Odds Page" Shortcut**
  (recipe in the ? help: Run JavaScript on Web Page →
  `completion(document.body.innerText);` → Copy to Clipboard → Show in Share
  Sheet). After that it's Share → Copy Odds Page → paste → ⚡ READ.
- **Partial pastes merge.** If you ever copy section-by-section, each ⚡ READ
  stacks onto the board (same de-dupe as multi-screenshot) — nothing is lost,
  nothing doubles, and the box clears after each read.

## New in v7.25 — PASTE the odds (screenshots are now the fallback)

- **The end of missing players.** OCR reads *pictures* of text and will
  always drop a name on a bad layout. The new primary input reads the page's
  **actual text**: on the book's Player Props page, Select All → Copy →
  paste into VALEV → ⚡ READ. Deterministic: every player, every line, every
  Map 1/2/1–2 tag, deaths/assists markets included, zero misreads, no
  Tesseract needed, works on any device. On iPhone: tap-hold the page →
  Select All → Copy. Takes ~10 seconds for a whole match.
- Screenshots still work as the fallback (some apps block text selection).
- Both inputs feed the identical pipeline: auto-fetch of missing vlr.gg
  logs, the pre-veto battle plan, fire sweep, matrix, cart.

## New in v7.24 — the coach pass

- **Deaths & assists props, priced correctly.** Books also post Total DEATHS
  and ASSISTS lines; before, a screenshot of those was silently priced as
  kills — wrong number, dangerous bet. The OCR now reads the market header,
  tags each line's stat, and the whole pipeline (checker math, scenario
  board, fire sweep, cart) prices deaths on deaths and assists on assists,
  with a purple DEATHS/ASSISTS badge everywhere. Books price these lazily —
  it's a real second market. (Headshots props are tagged but excluded: no HS
  data in box scores.)
- **Matchup-pace adjustment (model change, capped ±6pp).** Kills and deaths
  scale with rounds played. The model now projects this matchup's rounds
  from both teams' rounds/map and nudges the hit probability by half the
  relative shift, hard-capped at ±6pp — every adjusted bet shows the receipt
  ("pace +3pp: teams project ~23.8 rds vs his 21.4 sample").
- **vs-this-opponent history** in each player card's working: his average
  and map count against today's exact opponent, from the logs.

## New in v7.23 — scouting layer

- **Recent comp, not season averages (affects the model).** Auto-agent now
  follows the player's last 3 games on that map instead of his season-long
  favourite — comps change between events. Every scenario bet shows the
  receipt: "✓ 3/3 recent" or "⚠ comp shift: 2/3 recent on Fade (was Cypher)".
- **Team SWOT — computed, not vibes.** Per team, from the fetched box scores:
  style/pace (team kills-per-round over rounds/map), map strengths and bleeds
  with records, **comp-archetype win rates per map** ("double-duelist on
  Ascent goes 5-1"), own-pick vs opponent-pick records (prep vs anti-strat
  gap), overtime/clutch record, star-dependency (kill-share concentration),
  and last-5 form. Plus **matchup angles**: combined pace → overs/unders
  environment, and the map that splits the two teams. Judgment layer only —
  the kill-prop % stays pure data.
- **Scouting notes.** A per-match notebook for your own meta reads ("they
  choke vs structured defaults", patch notes, roleswaps). Saved, synced to
  your devices, never mixed into the math. League-wide meta claims aren't
  derivable from two teams' logs, so VALEV computes what it can prove and
  gives you a place for the rest.
- **Cart: set your own stake.** Each cart card has a stake field — leave it
  empty for the ¼-Kelly suggestion or type your amount; the bet queue and
  totals use yours and still show the suggested number next to it.

## New in v7.22

- **The matrix now explains itself.** Green EV+ cells that never became
  suggestions (LOW confidence — decisive sample too thin) are now faded with
  an \u1d38 marker and a tooltip, the legend spells out that they're shown for
  context and never suggested, and each "no MED/HIGH EV+" map line names the
  best LOW-conf edge it skipped and why. Discipline unchanged — visibility
  improved.

## New in v7.21

- **Every screenshot'd player gets analysed — logs auto-fetch.** The battle
  plan builds from each player's fetched vlr.gg log. If you dropped in odds
  before hitting "FETCH ALL LOGS" (or only some logs were cached), the
  players without a loaded log silently fell out of the board and the
  best-edge matrix — you'd upload 10 players and see 6. Now, the moment the
  screenshots are read, VALEV automatically pulls the vlr.gg log for any
  matched player that's missing one, then builds the plan with all of them.
  If a fetch genuinely fails, that player is now listed with a "tap FETCH"
  hint instead of just disappearing.

## New in v7.20

- **Players stop going missing.** When the book's font tripped the OCR
  (Koshmaras dropped, Crewen read as "VV", LarOk/CV garbled), those players
  silently fell out of the analysis. Two fixes: (1) the name matcher now
  forgives Tesseract's usual swaps — 0/o, 1/l, 5/s, 8/b — and tolerates up to
  two typos on any handle ≥4 chars via edit distance, so "Wo0t"→Wo0t and
  "l4rok"→LarOk match automatically; (2) every "not on roster" card now has
  an **"is this… [pick the player]"** dropdown — one tap pins a misread name
  to the right player, remembered per match and synced to your other devices.
  Nobody gets dropped without you at least being offered the fix.

## New in v7.19

- **Safari Private mode can't lose your work anymore.** Private tabs delete
  every cookie and all site storage when they close — that's an iOS rule no
  site can override, and it's why logins and carts kept vanishing. The app
  now shows a tip explaining it, and — the real fix — the **server keeps a
  backup of your cart and analyses** (`/api/state`, auth-gated). After any
  login, even from a wiped Private tab, everything merges back: cart picks
  union by id, analyses newest-wins.
- **Security: closed an auth hole.** POST endpoints (including screenshot
  OCR) never checked the session — anyone with the URL could hit them. All
  routes except login itself now require a valid session.

## New in v7.18

- **You stay signed in.** Logins were stored in memory, so every engine
  restart (updates, reboots) signed every phone out. Sessions are now saved
  to `cache/sessions.json` — the 30-day login survives restarts.
- **Your analysis survives the app closing.** iPhones kill background tabs
  aggressively; the screenshots you'd read, the locked map, and any odds you
  typed lived only in memory. All of it now persists on the device for 24
  hours per match — close the app, come back, open the match, and the whole
  board is exactly where you left it. (Cart and bet sheet already persisted.)

## New in v7.17

- **Times are right now.** Two real bugs: vlr's `data-utc-ts` attribute is
  actually **US Eastern**, not UTC (a 15:00 Bangkok match showed as 11:00),
  and list times derived from "in 3h 18m" ETAs dropped the seconds (15:00
  showed as 14:59). Match-page times convert Eastern→local with proper DST,
  and ETA times snap to the 5-minute grid.
- **EWC / VCT / CHALLENGERS chips actually filter.** The day-pill logic
  returned before the tier check ever ran, so the chips did nothing whenever
  a day was selected (i.e. always). Tier is checked first now.
- **Mobile-first suggestion cards.** The EV read-out no longer gets crushed
  into a one-word-per-line column — controls wrap, the model read gets its
  own full-width line, chip bars scroll sideways. And the stat-dense working
  (avg/L5, vs strong/weak, pace-adjust) is collapsed behind a per-player
  "the numbers ▾" toggle on phone *and* PC — you see name, confidence, the
  map read, and the odds thresholds; tap for the full derivation.

## New in v7.16

- **Schedule and Results are truly separate now.** vlr.gg lists just-finished
  matches on the upcoming page too; if its markup drifts, those used to leak
  into SCHEDULE as fake "upcoming today" rows (an "ago" time was even read as
  a future countdown). Detection is now content-based: any row with two real
  scores that isn't LIVE, any "ago" time, and any Final/finished/ended status
  is a result — never shown under SCHEDULE.
- **Screenshot reading works on the phone/VPS setup.** The server no longer
  needs the pytesseract pip package — if the plain `tesseract` binary is on
  the machine it drives it directly. `deploy/setup-vps.sh` now installs
  `tesseract-ocr` + `python3-pil` automatically, so fresh droplets read
  screenshots out of the box; existing droplets need the one-liner once:
  `apt install -y tesseract-ocr python3-pil && systemctl restart valev`.
- The "OCR not set up" panel and error messages now show the right fix for
  the machine actually running the engine (Windows / Mac / Linux server),
  instead of Windows instructions on an iPhone.

## Fixed in v7.15 (real bugs)

- **Two shipped tests were failing** — the v7.14 veto gate silently killed the
  OCR bet surfacing the tests expect. Restored (better) via the scenario board.
- **Map 1 vs Map 2 lines were indistinguishable**, so "14.5 + 14.5" for one
  player looked like a dupe/misread and Maps 1–2 totals could be priced as
  single-map bets. Now tagged and routed correctly.
- **Dark-theme misreads** (the classic "16.5 read as 10.8"): screenshots are
  now auto-inverted, contrast-boosted and LANCZOS-upscaled before OCR.
- **Glued odds tokens** like `(1.84/1.81)` and comma decimals (`1,84`, `12,5`)
  were unreadable; both parse now. `o1.90 / u1.86` prefixes force the side.
- **Wide captures mis-assigned over/under** (both prices right of the 50%
  midline). Now leftmost price = Over, by order, not position.
- **Two-column boards** mixed players on the same pixel row; rows and bare
  name headers now split by column, so each card keeps its own lines.
- **A missed name header** could dump 10+ lines on the previous player; that
  now raises a "two players merged?" warning instead of silently lying.
- **Duplicate warning spam** across screenshots ("Ignored 1 line(s)… · Ignored
  1 line(s)…") collapses into one line carrying all the bad values.

## Why you get SKIP so often (this is correct)

Most lines have no edge — the book prices efficiently. High kills ≠ value: the
book knows he gets kills and prices the over short. Value lives where the model and book
disagree, usually on unglamorous players. Fast Mode surfaces those in one paste
instead of you hunting. Most bets *should* be a pass; that's what +EV looks like.

## What's in the model

- **Hit-rate engine (v6, unchanged):** exact-line rates, map+agent combo first,
  Laplace smoothing toward wider tiers, 85/15 recency blend.
- **Confidence:** graded on real sample depth in the decisive tier; every grade
  lists its reasons. HIGH needs deep, fresh, stable data.
- **Opponent strength (measured, not region):** every team scored 0–100 from win
  rate + stage quality across fetched logs. Each player's log splits into
  vs-strong / vs-weak, and the % nudges (capped ±8pp) if he has a real gap.
- **Matchup panel:** head-to-head (with staleness warning), common-opponent read
  (transitive strength), and comp/role balance — shown for judgment.
- **Factors:** kill share, opponent pace, opponent concession, pace-adjusted
  projection, Maps 1–2 total-line mode (8,000 resamples).

## Bet sheet & bankroll

Log bets one-tap; settle W/L/P. Tracks bankroll, ROI, record, exposure, a P&L
chart, CSV export. **Projection** ("if this rate continues") shows a 95% band
that narrows as you settle more. **Stake planner** uses ¼-Kelly capped at 5%
(configurable). Set your real bankroll in ⚙ — all stakes derive from it.

## On full automation

VALEV automates finding, analysis, ranking, sizing, and record-keeping — 24/7 on
a server. It does NOT place bets: that violates the books' ToS (frozen balances),
crypto settlement has no chargebacks (one bug = gone), and the manual trigger is
your discipline safeguard. Honest "passive while sleeping" = analysis runs
overnight, you clear a ready queue in minutes. Odds can't be auto-scraped (JS +
Cloudflare + login walls; scraping also breaks ToS) — Fast Mode makes manual
entry take seconds instead.

## Files

    server.py            the engine (Python 3.8+, stdlib only)
    public/index.html    the dashboard
    test_parsers.py      offline parser tests
    test_ui.js           offline UI/model tests (57 checks)
    deploy/              VPS installer + guide

18+ · informational only · bet responsibly.
