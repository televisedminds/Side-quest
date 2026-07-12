# VALEV v8 — Valorant EV betting engine (local)

A program that runs on your own computer (or a $6 server), pulls **real match
data from vlr.gg**, and prices **every market a book offers on a Valorant
match** — then tells you which bets are +EV, how much to stake, and keeps the
book on you (bet sheet, CLV, calibration). Zero AI in the data path: every
number is parsed from real box scores and round strips, and every probability
shows its receipts.

**New to this? Read [SETUP.md](SETUP.md) (5 minutes) then
[WORKFLOW.md](WORKFLOW.md) (your daily routine).**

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

## How automatic is it?

**Autopilot** (AUTO tab) runs on the engine, even with the browser closed:

1. every N minutes it pulls the schedule,
2. prefetches logs + round data for matches inside your lookahead window,
3. prices every market,
4. joins whatever odds it has (your pastes, or an odds URL you configure),
5. keeps a ranked **EV+ queue**, and pings **Telegram/Discord** on new finds.

The one honest gap is odds input, because sportsbooks sit behind logins,
Cloudflare and Terms-of-Service that ban scraping (and books confiscate
balances over it). Your options, most-automatic first:

- **Odds API** (fully hands-free): point `custom JSON URL` at any endpoint
  that returns odds rows in the documented schema — e.g. a paid aggregator
  subscription (OddsPapi, OpticOdds, …) with a tiny relay script, or your own
  feed. The autopilot then runs scan→price→EV→alert with zero clicks.
- **Paste** (~10 seconds/match, the default): on the book's match page,
  Select All → Copy → paste into VALEV. One paste feeds **both** the player
  prop board and the match-market board. iPhone: the "Copy Odds Page"
  shortcut in ? help.
- **Screenshots** (fallback): drop images of the odds board in; OCR reads
  them (player props).

**It never places bets.** Auto-betting violates every book's ToS (frozen
balances), and the manual trigger is your discipline stop. Autopilot's job is
that when you sit down, the answers — not the homework — are waiting.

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
    engine_markets.py     match/map market models (round DP, series DP, veto)
    engine_odds.py        odds schema, paste parser, store, providers, EV join
    engine_autopilot.py   background scanner
    engine_notify.py      Telegram / Discord alerts
    public/index.html     the dashboard
    test_parsers.py       offline parser tests (v7 suite)
    test_engine.py        offline v8 engine tests (49 checks)
    test_ui.js            offline UI/model tests
    deploy/               VPS installer + guide
    SETUP.md              plain-words setup
    WORKFLOW.md           the daily routine

18+ · informational only · bet responsibly. An edge is only an edge over
hundreds of bets; variance owns any given night.
