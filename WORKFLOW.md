# WORKFLOW — the daily routine of a disciplined EV bettor

The engine automates finding, data, **odds**, analysis, ranking and sizing.
You do two things: **glance at the receipts, then place the bet on your book.**

## The fastest loop (phone, hands-free)

If you set up Telegram/Discord alerts (SETUP.md §4): your phone buzzes with a
signal — *"100 Thieves ML @2.19, model 52%→48%, EV +4.9%, HIGH"* — you open
VALEV, tap the match to eyeball the receipts, and place it at your book. Two
minutes, done. The odds were fetched for you; you never copied anything.

## The 5-minute desk loop

**Any time (2 min):**
1. Open VALEV → **AUTO tab**. Confirm the top banner says **"Pinnacle ✓ live"**.
   The overnight scans already priced everything and pulled the odds.
2. Read the **EV+ QUEUE**. Every row already passed the gates (EV ≥ your
   minimum, MEDIUM/HIGH trust, tempered toward the sharp price, longshots
   removed). Columns show model→used %, the sharp fair %, EV, and your stake.
   Empty queue = no edge right now. That's the normal, correct result most days.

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
| EV+ row, HIGH/MEDIUM trust | tempered model % beats the price with real sample depth | bet ¼-Kelly if receipts check out |
| model 52%→48% | the model said 52% but was regressed to 48% toward the sharp book | the 48% is what the EV uses — trust it |
| sharp 44% | Pinnacle's own no-vig fair % for that side | your reference for "is this price good" |
| "veto-weighted (45% Breeze)" | pre-veto: priced as a mixture over likely maps | fine now; re-check after the veto locks |
| "model +29pp vs sharp — tempered" | you disagree hard with the sharpest book | usually a wrong input — verify before betting |
| THIN / no queue row | edge < your min after tempering | skip. Most lines end here — that's +EV working |
| LOW / VERY LOW trust | not enough data to trust the % | never bet it, whatever the EV says |
| ⚠ vig < 100% (on a paste) | a price was misread | re-paste that section |

**The `market trust` knob (AUTO tab) is your risk dial.** At 0.5 (default) you
split the difference with Pinnacle. If your bets keep getting flagged "vs
sharp," raise it toward 0.7–0.8 — you'll only bet where you *strongly* disagree,
which is safer. Lower it only if you've proven (via CLV, below) that your model
genuinely beats the market.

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
