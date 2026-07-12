# WORKFLOW — the daily routine of a disciplined EV bettor

The engine automates finding, data, analysis, ranking and sizing.
You do three things: **feed odds, verify receipts, click place on your book.**

## The 10-minute daily loop

**Morning (2 min):**
1. Open VALEV → **AUTO tab**. The overnight scans have already prefetched
   and priced everything inside your window.
2. Skim the **EV+ queue**. Anything there already passed the gates
   (EV ≥ your minimum, MEDIUM/HIGH trust). If it's empty — good, that's
   normal. No bet is a result.

**When a match you care about is 1–3 hours out (5 min):**
3. Open the match from SCHEDULE (or "open" from the queue).
4. If you haven't yet: **⚡ FETCH REAL MATCH LOGS** (usually already cached
   by autopilot — instant).
5. Get the odds in: **Select All → Copy** on your book's match page →
   paste → **⚡ READ**. One paste fills both boards:
   - **player props** → the pre-veto battle plan / FIRE list / per-map sheets
   - **MATCH BETS** → winner, handicaps, totals, round lines with EV badges
6. Read the **EV+ RIGHT NOW** list in MATCH BETS and the **🔥 FIRE** list in
   the props board. For anything you might bet, open the receipts
   ("the numbers ▾" / "show the working") and sanity-check: right map? right
   agent? sample not stale? h2h not ancient?
7. Bets that survive: stake the suggested **¼-Kelly** number (or less,
   never more), place on your book, tap **log bet** / **✓ placed**.

**The veto drops (~5 min before start) (2 min):**
8. In MATCH BETS, **lock the real maps** (three dropdowns) → **re-price**.
   In the props board, tap the map chip. Numbers sharpen; the pre-priced
   "if Breeze" sheets are already sorted.
9. Re-check anything you placed pre-veto; fire the map-conditional bets
   whose map actually made it.

**After the match (1 min):**
10. BET SHEET tab → settle W/L/P with one tap. Type the **closing odds**
    into the "close" field — beating the close consistently is the earliest
    real proof the model is winning (shows up hundreds of bets before
    profit does).

## What each signal means

| Signal | Meaning | Your move |
|---|---|---|
| EV+ row, HIGH/MEDIUM trust | model % beats implied % with real sample depth | bet ¼-Kelly if receipts check out |
| THIN | edge < 3% | skip, or shop a better price |
| SKIP | book's price beats the model | walk away — most lines end here |
| LOW / VERY LOW trust | not enough data to trust the % | never bet it, whatever the EV says |
| "predicted veto" tag | that map isn't locked yet | fine pre-veto; re-check after lock |
| ⚠ vig < 100% | you (or OCR) misread a price | re-paste that section |

## Hard rules the tool enforces (don't fight them)

- **EV ≥ 3% AND trust ≥ MEDIUM** or it isn't suggested — an edge you can't
  trust isn't an edge.
- **¼-Kelly, capped at 5% of bankroll.** The red alarm at >5% single-bet
  stakes is there because oversizing is how correct models still go broke.
- **Three teammate kill-overs in one match = one pace bet**, not three
  edges — the cart flags it.
- **Tilt guard:** 3 straight losses raises the variance math, not your
  stakes. At 6, stop and re-verify inputs.
- **Sub-30 settled bets, your ROI means nothing yet.** The projection band
  and calibration table show exactly how noisy — trust CLV first.

## Weekly (5 min)

- BET SHEET → check **CLV** (are you beating the close more than half the
  time?) and the **calibration table** (does "the model said 65%" actually
  hit ~65%?). If calibration drifts, your inputs are usually the problem:
  stale logs, wrong agents, roster moves.
- Export CSV if you keep an external ledger.

## Scaling up

- Put it on a droplet (`deploy/DEPLOY.md`) → autopilot runs 24/7 →
  Telegram pings you EV+ finds wherever you are; you verify on your phone
  and place in two minutes.
- Add an odds URL (AUTO settings) and the loop becomes:
  **phone buzzes → open match → verify receipts → place.**

The discipline IS the edge. The tool finds prices; the routine keeps you
from donating them back.
