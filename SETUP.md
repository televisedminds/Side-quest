# SETUP — from zero to running, in plain words

You need: a computer (Windows, Mac, or Linux) and ~10 minutes.
Nothing gets installed except Python. No accounts, no keys, no payments.

## 1. Install Python (one time)

- **Windows:** go to https://www.python.org/downloads → Download →
  run the installer → **tick the box "Add Python to PATH"** → Install.
- **Mac:** Python 3 is usually already there. If not: https://www.python.org/downloads
- **Linux:** `sudo apt install python3`

## 2. Start VALEV

- **Windows:** double-click **`start-windows.bat`** in this folder.
  A black window opens (that's the engine — leave it open), and your
  browser opens the dashboard by itself.
- **Mac/Linux:** open a terminal in this folder and run **`python3 server.py`**

The dashboard lives at **http://localhost:8017**. Bookmark it.

**Phone on the same Wi-Fi:** the black window prints a second address like
`http://192.168.1.34:8017` — open that on your phone. (Click "Allow" if
Windows Firewall asks.)

## 3. First 5 minutes in the app

1. **⚙ settings** (top right): set your real **bankroll** and currency.
   Every suggested stake is computed from this — set it honestly.
2. **SCHEDULE tab**: today's real matches, grouped by tournament.
   Tap one you care about.
3. In the match: hit **⚡ FETCH REAL MATCH LOGS** once. It pulls every
   player's last 40 maps from vlr.gg (2–5 minutes the first time, then
   cached — instant all day). The **MATCH BETS** board prices itself in
   parallel from both teams' round-by-round data.
4. That's it. Everything else is reading the boards and typing/pasting odds.

## 4. Turn on the autopilot (optional but recommended)

**AUTO tab** → set autopilot **ON** → save settings.

From then on the engine re-scans the schedule every ~12 minutes, prefetches
all data for matches starting in the next 30 hours, prices every market, and
keeps an **EV+ queue**. You choose what it scans (EWC/VCT/Challengers/GC)
and how strict it is (min EV, min trust).

**Phone pings (optional):**
- **Telegram:** message @BotFather in Telegram → `/newbot` → copy the token
  into AUTO settings. Then message your new bot once, and get your chat id
  by opening `https://api.telegram.org/bot<TOKEN>/getUpdates` — the number
  in `"chat":{"id":…}`. Paste it in, save, press **test alerts**.
- **Discord:** any server you own → channel settings → Integrations →
  Webhooks → New Webhook → copy the URL into AUTO settings.

## 5. Getting odds in (the only manual step)

Books don't allow scraping, so odds arrive one of three ways:

- **PASTE (default, ~10 seconds):** on the book's page for the match,
  select all the text and copy (Ctrl+A, Ctrl+C — on iPhone use the
  "Copy Odds Page" shortcut described in the ? help). Paste into the purple
  box in the match view and hit **⚡ READ**. Player props AND match markets
  (winner, handicaps, totals, correct score, round lines) are read from the
  same paste, and every parsed number is shown back for you to verify.
- **SCREENSHOTS (fallback):** drop screenshots of the odds board into the
  same purple box (needs the one-time OCR install — see
  OCR-SETUP-WINDOWS.txt).
- **ODDS URL (fully automatic):** if you have any odds feed (a paid
  aggregator subscription, or your own script), give AUTO settings a URL
  returning JSON rows like
  `[{"market":"moneyline","scope":"match","sel":"A","odds":1.87,"book":"pin"}]`
  — placeholders `{team1} {team2} {id} {date}` are filled per match.
  With this configured, the autopilot is completely hands-free and pings
  you when it finds EV.

## 6. Run it 24/7 on a $6 server (optional)

`deploy/DEPLOY.md` walks through putting VALEV on a DigitalOcean droplet
with HTTPS and a password, so it scans around the clock and your phone can
open it from anywhere. The autopilot + Telegram combo is built for this.

## If something breaks

- **Dashboard dead / "engine unreachable"** → the black window closed.
  Re-open start-windows.bat.
- **"Cloudflare-blocking this IP"** → vlr.gg rate-limited you for a minute.
  Wait 60s, hit ⟳. The engine already throttles itself to be polite.
- **A number looks wrong** → every card has "the numbers ▾" / "show the
  working" — the receipts name the exact games behind the number, linked to
  vlr.gg. Verify there before trusting any bet.
