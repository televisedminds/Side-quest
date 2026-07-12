# Put VALEV on a $6/month server (24/7, real HTTPS, works on iPhone)

Fifteen minutes, no experience needed. You'll end up with a real
`https://` address you can open on any device, forever — the PC becomes
optional.

> **Already have a droplet from an older version? Don't make a new one.**
> Jump to **"Updating to a newer VALEV version"** below — it's one command,
> and your password, settings, and bet history are kept.

**Why 24/7 matters in v8:** with the droplet always on, the **autopilot**
scans, pulls live odds (Pinnacle + the books vlr.gg embeds), and **texts you
EV+ bets via Telegram** even while your PC is off and you're asleep. The
server is what makes the "signals to your phone" flow actually run around the
clock.

## 1. Create the server

Go to **digitalocean.com** → sign up → **Create → Droplet**:
- Region: **Singapore** (closest to Bangkok)
- Image: **Ubuntu 24.04**
- Plan: Basic → Regular → **$6/mo**
- Authentication: **Password** — pick a root password you'll remember
- Create Droplet

## 2. Open its console

On the droplet's page, click **Console** (top right). A black terminal
opens right in your browser — no software to install, works from your phone
too if you don't have the PC handy.

## 3. Upload VALEV and install

Get the VALEV zip onto the server. Easiest way: from your phone or PC,
open **tmpfiles.org**, upload the zip, copy the link it gives you, then
**add `/dl/` right after the domain** (turns `tmpfiles.org/12345/x.zip` into
`tmpfiles.org/dl/12345/x.zip`). In the console, paste:

```
apt update && apt install -y unzip
wget -O valev.zip "PASTE_YOUR_DL_LINK_HERE"
unzip valev.zip && cd valev7
bash deploy/setup-vps.sh
```

It asks you to choose a dashboard password, then installs everything —
the Python engine, **Tesseract** (so screenshot odds-reading works from your
phone immediately), plus **Caddy**, which automatically gets you a real,
free HTTPS certificate (no domain purchase — it uses a free wildcard
hostname tied to your server's own IP address, like
`https://178-128-4-9.sslip.io`).

At the end it prints your address and password. **Save both.**

## 4. Use it on iPhone

1. Open the printed `https://...sslip.io` address in **Safari** (must be
   Safari, not Chrome, for the next step to work)
2. Enter your dashboard password on the sign-in screen
3. Tap the **Share** icon (square with an arrow) → **Add to Home Screen** → Add

You now have a VALEV icon on your home screen that opens full-screen, no
address bar, like a real app. This works because VALEV uses a proper login
screen with a session cookie — not a browser popup — which is the one thing
that actually survives being launched as a standalone home-screen app on iOS.

## Managing it later

Back in the droplet's Console:
```
systemctl restart valev     # restart the engine after any update
systemctl status caddy      # confirm HTTPS proxy is healthy
journalctl -u valev -f      # watch live engine logs (Ctrl+C to exit)
```

## Updating to a newer VALEV version (e.g. old version → v8.1)

**One command.** Open your droplet's **Console** and paste:

```
bash <(curl -sSL https://raw.githubusercontent.com/televisedminds/Side-quest/claude/valorant-ev-betting-tool-kjih03/deploy/update-vps.sh)
```

That downloads the latest code from GitHub, drops it into your existing
install, and restarts the engine — leaving your `cache/` (logins, autopilot
settings, saved odds) and your bet history (in the browser) untouched. It
prints ✓ when the engine is back up.

If that command can't find your folder, tell it where VALEV lives:
```
cd /root/valev7            # ← your existing VALEV folder
bash deploy/update-vps.sh
```

**After updating — turn on the 24/7 signals (the whole point of v8):**
1. On your phone, reopen the VALEV home-screen icon (or pull-to-refresh).
2. Go to the **AUTO** tab. You should see **"Odds sources: Pinnacle ✓ live"**.
3. Set up **Telegram alerts** (see SETUP.md §4 — @BotFather for a token,
   @userinfobot for your chat id), paste them in, **save**, tap **test alerts**.
4. Set autopilot **ON** → save. From now on it scans 24/7 and texts you EV+
   bets even while your PC is off.

No new software to install — v8 is still pure Python standard library. If your
droplet predates v7.16 and screenshots don't read, run once:
`apt install -y tesseract-ocr python3-pil && systemctl restart valev`.

Your password, bankroll, and bet sheet live in the *browser*, not the server,
so they survive every update.

## Cost & housekeeping

$6/month, billed by DigitalOcean, cancel anytime by destroying the droplet
(Droplet page → Destroy). Nothing else to maintain — Caddy renews the HTTPS
certificate by itself.
