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

## 4. Turn on the autopilot — this is the whole point

**AUTO tab** → set autopilot **ON** → **save settings**.

From then on the engine re-scans the schedule every ~12 minutes, pulls both
teams' round data for matches starting in the next 30 hours, prices every
market, and **automatically fetches live odds from Pinnacle and the books
vlr.gg embeds** — then keeps a ranked **EV+ QUEUE** for you. No copying odds.

At the top of the AUTO tab you'll see **"Odds sources: Pinnacle ✓ live (N
Valorant matchups)"** — that's the automatic feed working. The queue fills with
real signals: pick, odds, model %, EV, trust, and stake. You just place them.

You control how it behaves:
- **tiers** — which events to scan (EWC / VCT / Challengers / GC).
- **min EV / min trust** — how strict (default 3% + MEDIUM).
- **market trust** — how much to respect the sharp book vs your model. 0.5 is
  the balanced default; raise it toward 0.8 to only bet where you strongly
  disagree with Pinnacle (safer), lower it to trust your model more.
- **max odds** — skip longshots (default 4.5).

**Phone pings — get signals sent to you (do this once):**

This is what makes it hands-free: the engine texts you the bet, you place it.
Pick ONE of these.

**Telegram (easiest on iPhone):**
1. Install Telegram. Search **@BotFather** → tap Start → send `/newbot` →
   follow prompts (name it anything). It gives you a **token** like
   `8123456:AAH...` — copy it.
2. Search your new bot by the name you gave it → tap **Start** and send it any
   message (this lets it message you back).
3. Get your **chat id**: search **@userinfobot** → tap Start. It replies with
   your ID (a number like `123456789`). That's your chat id.
4. In VALEV → **AUTO tab**: paste the **token** and the **chat id** into the
   Telegram fields → **save settings** → tap **test alerts**. Your phone should
   buzz with "VALEV test". Done — every EV+ find now comes to Telegram.

**Discord (if you prefer):**
Any server you own → a channel's **Edit → Integrations → Webhooks → New
Webhook → Copy URL** → paste into AUTO settings → save → test alerts.

Once alerts work, set autopilot **ON** and you're done — signals arrive on
their own.

## 5. Odds — automatic by default

You mostly don't do anything here. The engine pulls odds itself:

- **Pinnacle (automatic):** the sharpest book's public odds feed. Covers every
  Valorant match's main markets. This is what powers the signals.
- **vlr-embedded books (automatic):** the sponsor moneylines vlr.gg prints on
  match pages (Thunderpick, Rainbet…).

**Auto odds via an aggregator key (pick any one — all free-tier):**
Books don't expose their odds to scrapers, but aggregators do, behind one key.
The AUTO tab has a field + a **"test this key"** button for each — paste a key,
hit test, and it tells you right away how many odds rows and which markets it
found for a live match:
- **OddsPapi** (oddspapi.io) — 350+ books, best for **player kill props**.
- **odds-api.io** — esports, 265+ books, readable markets (winner/handicap/
  totals, sometimes props).
- **PandaScore** — match markets (winner/maps); stats-first, usually no props.

Sign up (free, no card), copy the key, paste it in the matching field, press
**test this key**, then **save**. From then on those odds flow into your
signals automatically. Even with NO key, the autopilot always shows **target
prices** (each player's model % + the odds to look for), so you're never empty-
handed. Tip: use the test button first — if a provider returns 0 rows for your
matches, try another; they cover different tournaments.

Two optional add-ons if you want more:

- **Your own odds URL (fully hands-free, for a specific book):** if you have any
  odds feed — a paid aggregator subscription (OddsPapi, OpticOdds…) or your own
  script — put its URL in AUTO settings. It should return JSON rows like
  `[{"market":"moneyline","scope":"match","sel":"A","odds":1.87,"book":"ggbet"}]`
  and may use `{team1} {team2} {id} {date}` placeholders. Merged in automatically.
- **Paste (only if you want a specific book's exact price):** on the book's
  page, Select All → Copy → paste into the purple box → **⚡ READ**. iPhone: the
  "Copy Odds Page" shortcut in the `?` help. One paste feeds both the
  player-prop board and the match-market board. Screenshots also work as a
  fallback (needs the one-time OCR install in OCR-SETUP-WINDOWS.txt).

Every automatic price is shown back with the model % next to it, and the EV is
tempered toward the sharp price — so you always see what you're betting into.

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
