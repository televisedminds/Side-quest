# Put VALEV on a $6/month server (24/7, real HTTPS, works on iPhone)

Fifteen minutes, no experience needed. You'll end up with a real
`https://` address you can open on any device, forever — the PC becomes
optional.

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

## Updating to a newer VALEV version

```
cd ~
wget -O valev.zip "NEW_DL_LINK"
unzip -o valev.zip
systemctl restart valev
```
Then on your phone, pull-to-refresh (or reopen the home-screen icon). If the
droplet was created before v7.16, also run this once so screenshot reading
works: `apt install -y tesseract-ocr python3-pil && systemctl restart valev`
Your password, bankroll, and bet sheet live in the *browser*, not the
server, so they're untouched by updates.

## Cost & housekeeping

$6/month, billed by DigitalOcean, cancel anytime by destroying the droplet
(Droplet page → Destroy). Nothing else to maintain — Caddy renews the HTTPS
certificate by itself.
