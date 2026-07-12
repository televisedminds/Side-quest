#!/bin/bash
# VALEV updater — pulls the latest code from GitHub onto an existing droplet
# and restarts the engine. Safe to run any time; your cache/ (logins, autopilot
# settings, odds) and your bet history (in the browser) are untouched.
#
#   bash <(curl -sSL https://raw.githubusercontent.com/televisedminds/Side-quest/claude/valorant-ev-betting-tool-kjih03/deploy/update-vps.sh)
#
# ...or, if you already have the folder:  bash deploy/update-vps.sh
set -e

REPO="televisedminds/Side-quest"
BRANCH="claude/valorant-ev-betting-tool-kjih03"
ZIP_URL="https://github.com/$REPO/archive/refs/heads/$BRANCH.zip"

# Where is the engine installed? Ask systemd; fall back to common locations.
APPDIR=$(grep -h '^WorkingDirectory=' /etc/systemd/system/valev.service 2>/dev/null | head -1 | cut -d= -f2)
[ -z "$APPDIR" ] && for d in /root/valev7 /root/valev /root/Side-quest ~/valev7 ~/Side-quest; do
  [ -f "$d/server.py" ] && APPDIR="$d" && break
done
if [ -z "$APPDIR" ] || [ ! -f "$APPDIR/server.py" ]; then
  echo "Could not find your VALEV folder. Edit APPDIR at the top of this script."
  exit 1
fi
echo "Updating VALEV in: $APPDIR"

command -v unzip >/dev/null || { apt-get update -y && apt-get install -y unzip; }

TMP=$(mktemp -d)
echo "Downloading the latest version…"
wget -qO "$TMP/v.zip" "$ZIP_URL"
unzip -q -o "$TMP/v.zip" -d "$TMP"
SRC=$(find "$TMP" -maxdepth 1 -type d -name 'Side-quest-*' | head -1)
[ -z "$SRC" ] && { echo "Download looked wrong; aborting (nothing changed)."; exit 1; }

# Copy code over the top; NEVER touch cache/ (your logins, settings, history).
# No rsync dependency — plain cp of everything except the cache folder.
( cd "$SRC" && for f in *; do
    [ "$f" = "cache" ] && continue
    cp -rf "$f" "$APPDIR"/
  done )
rm -rf "$TMP"

systemctl restart valev
sleep 2
if systemctl is-active --quiet valev; then
  V=$(grep -o 'v8\.[0-9]' "$APPDIR/public/index.html" | head -1)
  echo ""
  echo "  ✓ VALEV updated ${V:-} and restarted."
  echo "  On your phone: reopen the home-screen icon (or pull-to-refresh)."
  echo "  Then open the AUTO tab → turn autopilot ON → set up Telegram alerts."
else
  echo "  ✗ Engine didn't come back up. Check: journalctl -u valev -n 40"
  exit 1
fi
