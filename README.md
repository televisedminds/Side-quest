# VALEV v8.2 — Valorant EV betting engine (local)

**New in v8.2:** the autopilot now also prices **player KILL props** (your
strongest analysis) with the exact v6 engine — proven identical to the manual
checker by an automated parity test — and auto-pulls prop odds from **OddsPapi**
(one free key = Thunderpick + 350 books, incl. kill props). Plus a **LIVE mode**
that re-prices a match from the current score for soft in-play odds, and a
"paste a URL, the server reads it" scanner. See "Player props" and "Live" below.

A program that runs on your own computer (or a $6 server), pulls **real match
data from vlr.gg** AND **live odds from Pinnacle + the books vlr.gg embeds**,
prices **every market a book offers on a Valorant match**, and hands you a
ranked list of +EV bets — with stake sizes — that you just go and place.
Zero AI in the data path: every number is parsed from real box scores and
round strips, and every probability shows its receipts.

**New to this? Read [SETUP.md](SETUP.md) (5 min), then [WORKFLOW.md](WORKFLOW.md)
(your daily routine). Updating later? [UPDATING.md](UPDATING.md).**

## The short version: it gives you signals

Turn the **autopilot** on once. From then on, even with the browser closed,
the engine scans the schedule, pulls both teams' round-by-round data, prices
every market, **automatically fetches live odds from Pinnacle** (the sharpest
book in the world) and the sportsbooks vlr.gg embeds, and keeps a ranked
**EV+ queue** — optionally pinging your phone (Telegram/Discord) when it finds
value. You open the queue, glance at the receipts, and place the bet on your
book. No copying odds. No spreadsheets.

## What it prices now (v8)

**Player props** (the v6/v7 engine, kept intact):
- Kills / Deaths / Assists over-under, per map, Maps 1–2 totals
- Exact-line hit rates, map+agent combo first, small-sample smoothing,
  opponent-strength and pace adjustments, Wilson-bound "solid" check

**Match & map markets** (new — built on round-level data):
- **Match winner** (moneyline), **map winners**
- **Map handicap** (±1.5 / ±2.5 maps), **total maps** (o/u 2.5 or 3.5/4.5)
- **Correct score** (2-0, 2-1, …, 3-2 for bo5)
- **Round totals per map** (o/u 19.5 … 24.5), **round handicaps** (±1.5 … ±8.5)
- **Pistol round winner** (R1), **overtime yes/no**
- Everything works **pre-veto** (veto predicted from each team's real pick/ban
  history) and **post-veto** (lock the maps → exact pricing)

## Where the numbers come from

vlr.gg match pages carry more than kill tables — v8 parses all of it:

- **Round strips**: who won every round, on which side, and how
  (elim / defuse / detonation / time). From these: each team's **attack
  round-win % and defense round-win %**, pistol wins, OT games, per map.
- **Extended box scores**: rating, ACS, KAST, ADR, HS%, **first kills / first
  deaths**, per-side kill splits — now in every player log row.
- **Veto notes**: "NRG ban Split; BBL pick Breeze; …" → per-team pick/ban
  tendencies.

The model chain (all receipts shown in the UI under "show the working"):

    round data (time-decayed, tier-weighted, shrunk)
      → per-round P(win) vs THIS opponent      (environment-adjusted log5)
      → exact first-to-13 dynamic program      (+ overtime in win-by-2 pairs)
      → map winner %, rounds distribution, margin distribution, OT %, pistols
      → BO3/BO5 series dynamic program over the veto
      → match winner, correct score, total maps, map handicap

The veto itself is either **locked** (you pick the real maps the second
they're announced) or **simulated 2,000×** from each team's actual pick/ban
history weighted by how good each map is for them.

No regression on the player-prop engine: it still uses exact-line hit rates
from real logs — the round model just feeds it a better pace read.

## Where the odds come from (this is the part that makes it automatic)

Sportsbook sites themselves (gg.bet, Thunderpick, Dexsport…) sit behind
Cloudflare and Terms-of-Service that ban scraping, so VALEV doesn't hit them
directly. Instead it uses two sources that give the **same signal** without the
fragility, both fully automatic:

1. **Pinnacle** — the sharpest book in the world — via its **public odds API**
   (the same read-only feed its own website uses; no account). One request
   covers every Valorant match with the full market tree: match & map
   moneylines, map handicaps, total maps, round handicaps, round totals, team
   round totals. If your model beats *Pinnacle's* price, the soft books you
   actually bet at (GG.BET, Thunderpick, Dexsport, Rivalry…) are almost always
   beatable on the same side — and every signal prints the **minimum odds** that
   keep it +EV, so you take it at whatever book you use.
2. **The books vlr.gg embeds** — vlr shows live pre-match moneylines from
   sponsor books (Thunderpick, Rainbet…) right on the match page we already
   fetch. Free, no extra requests.

Optionally add a **third**: a `custom JSON URL` (AUTO tab) pointing at any odds
feed you control — a paid aggregator subscription (OddsPapi, OpticOdds…) with a
tiny relay, or your own scraper output. It's merged in alongside the others.

And you can always **paste** a book's page on top (Select All → Copy → paste;
iPhone uses the "Copy Odds Page" shortcut in `?` help) — one paste feeds both
the player-prop board and the match-market board. But you rarely need to: the
automatic sources cover the main markets already.

**It never places bets.** Auto-betting violates every book's ToS (frozen
balances), and the manual trigger is your discipline stop. Autopilot's job is
that when you sit down, the answers — not the homework — are waiting.

## Player props in the autopilot (v8.2) — your strong analysis, automated

The kill-prop engine (exact-line hit rates, map+agent combo, recency,
opponent-strength ±8pp, pace ±6pp) now runs inside the autopilot for every
rostered player — and it's the **same** code as the manual checker, verified
line-for-line by an automated parity test. Two layers:

- **True EV+ signals** when prop odds are present. Every one must clear MEDIUM/
  HIGH confidence, your EV floor, **and the Wilson lower bound** — so a hot,
  thin, or high-variance sample can't fake an edge (a volatile player showing a
  tempting +8% is correctly rejected). Stakes are ¼-Kelly, hard-capped at 5%.
- **Target-price heads-ups** (always on, no odds needed): each player's model %
  and the minimum odds that make each side +EV — so you know what to look for.

**Where prop odds come from:** no one can scrape Thunderpick/GG.BET directly
(Cloudflare + ToS; vlr.gg itself uses a paid partner *feed*). The auto path is
**OddsPapi** — a free self-serve key that aggregates Thunderpick + 350 books
including Valorant kill props. Paste the key in the AUTO tab and prop EV+ signals
flow with zero copying. You can also paste a book's page, or paste a **URL** and
the server will try to read it (JSON APIs and server-rendered pages work;
Cloudflare/JS pages are reported clearly so you fall back to paste/OddsPapi).

## Live mode (v8.2) — softer in-play odds, your call

Open a live match → **analyse LIVE**. The engine reads the current series score
(and the in-progress map's round score) and **re-prices the remaining picture**:
match winner, correct score, total maps, map handicap from the current map
count, and the live map's own round lines from its current score. In-play odds
are softer and swing hard after map 1 — this is where the market is most
beatable — so it's a **manual, per-match** tool (live odds go stale in seconds;
no auto-firehose). Paste the live odds and read the EV.

## Why the signals are trustworthy (accuracy)

A model that confidently disagrees with the market loses money. VALEV is built
to be honest instead:

- **Round counts are calibrated to real data.** The pure math model slightly
  over-predicts how long maps run (it can't model economic snowballing), so
  the round-total and team-total lines are blended with each team's **actual**
  round distribution from their recent maps.
- **Pre-veto map bets are veto-weighted.** Before the maps are locked, "Map 1"
  means *whatever gets picked first*, so the model prices it as a probability
  mixture over the likely maps — not a guess at one.
- **Signals are tempered toward the sharp book.** When the model disagrees with
  Pinnacle's no-vig fair price, it regresses partway toward Pinnacle before
  computing EV (you set how much — `market trust` in AUTO). A wild
  disagreement collapses to ~zero EV and drops out; only genuine soft-market
  edges survive. Big gaps are flagged "verify inputs," not shown as free money.
- **Longshots are skipped** (the tail is where models are noisiest and books
  sharpest), duplicates are removed, and every signal still shows its receipts.

## Run it

- **Windows:** double-click `start-windows.bat` (needs Python from
  python.org — tick "Add to PATH" when installing).
- **Mac/Linux:** `python3 server.py`
- **24/7 on a server (phone access, HTTPS):** see `deploy/DEPLOY.md`.

Everything is Python 3.8+ standard library — no pip installs. OCR is the one
optional extra (`OCR-SETUP-WINDOWS.txt`).

## Discipline rails (unchanged from v7)

¼-Kelly stakes capped at 5% · EV ≥ 3% + MEDIUM/HIGH-trust gates · Wilson
lower-bound "solid" check · per-bet oversize alarm · tilt guard · CLV
tracking · model calibration table · correlated-parlay warning · stand-in
detector. Most lines **should** be a SKIP; that's what +EV looks like.

## Files

    server.py             data engine + web server (vlr.gg parsing, API)
    engine_markets.py     match/map market models (round DP, series DP, veto,
                          empirical calibration)
    engine_odds.py        odds schema, paste parser, de-vig, market tempering,
                          store, EV join
    engine_providers.py   automatic odds: Pinnacle API + vlr embedded books
    engine_autopilot.py   background scanner (scan → price → odds → signals)
    engine_notify.py      Telegram / Discord alerts
    public/index.html     the dashboard
    test_parsers.py       offline parser tests (v7 suite)
    test_engine.py        offline v8 engine tests (82 checks)
    test_ui.js            offline UI/model tests
    deploy/               VPS installer + guide
    SETUP.md              plain-words setup
    WORKFLOW.md           the daily routine
    UPDATING.md           how to update to a newer version

18+ · informational only · bet responsibly. An edge is only an edge over
hundreds of bets; variance owns any given night.
