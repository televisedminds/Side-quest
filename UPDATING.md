# UPDATING — how to get the newest version

Your data (bets, bankroll, cart, settings) is **not** stored in the program
files — it lives in your browser and in the `cache/` folder — so updating the
code never wipes your history.

## Windows / Mac / Linux (running it on your own PC)

You have two easy options.

### Option A — download the new zip (simplest)
1. Download the new `valev` zip (same place you got this one).
2. Unzip it to a **new** folder.
3. Copy your **`cache/`** folder from the old folder into the new one
   (this carries over logins, saved analyses, and the odds/autopilot state).
   Your bets & bankroll are in the browser, so they come back on their own as
   long as you open the same address.
4. Start the new folder's `start-windows.bat` (or `python3 server.py`).
   Done — the header shows the new version number.

### Option B — git (if you set it up with git)
```
cd  the-valev-folder
git pull
```
Then restart the server. That's it.

**How to confirm it updated:** the top-left badge shows the version
(e.g. `v8.1 · LOCAL ENGINE`). If it still shows the old one, you started the
old folder — check which `start-windows.bat` you double-clicked.

## On a server (the 24/7 droplet from deploy/DEPLOY.md)

In the droplet **Console**, run:
```
cd /opt/valev            # or wherever you put it
git pull                 # if you used git …
# … OR re-upload the new zip and unzip over the top (keep cache/)
systemctl restart valev
```
The autopilot picks up the new code on restart and keeps its saved settings
(`cache/autopilot_cfg.json`) and history.

If you added the one-time OCR packages before, you don't need to redo them.

## After any update — 30-second check

1. Open the dashboard, hit **⟳ Refresh**.
2. **AUTO tab** → confirm "Odds sources: Pinnacle ✓ live". If Pinnacle shows an
   error, it's usually a momentary rate-limit — it clears itself on the next
   scan.
3. Open any upcoming match → **PRICE MATCH MARKETS** → you should see the
   "⚡ N live odds auto-loaded" banner. That confirms the automatic pipeline
   is working end to end.

## What changed between versions

- **v8.1** — automatic odds (Pinnacle + the books vlr.gg embeds), so the
  autopilot produces real signals with nothing to copy; round-count
  calibration against real data; signals tempered toward the sharp market
  (kills fake edges); longshot/de-dup/disagreement guards.
- **v8.0** — round-level data, match/map markets (winner, handicaps, totals,
  round lines), the autopilot scanner, the paste odds hub.
- **v7.x** — the kill-prop engine you started with (still here, unchanged).

Nothing about updating is destructive. If a new version ever misbehaves, the
old folder still runs — you can always fall back to it.
