#!/bin/bash
# VALEV VPS installer — Python engine + Caddy reverse proxy with automatic HTTPS.
# Run as root on a fresh Ubuntu 24.04 droplet, from the valev7 folder:
#   bash deploy/setup-vps.sh
set -e
cd "$(dirname "$0")/.."
APPDIR="$(pwd)"
export DEBIAN_FRONTEND=noninteractive
command -v python3 >/dev/null || (apt-get update -y && apt-get install -y python3)
# OCR (screenshot odds reading) — tesseract binary + Pillow, no pip needed
command -v tesseract >/dev/null || { apt-get update -y; apt-get install -y tesseract-ocr; }
python3 -c "import PIL" 2>/dev/null || apt-get install -y python3-pil

echo ""
read -rp "Choose a dashboard password (you'll type it once per device): " PASS
if [ -z "$PASS" ]; then PASS=$(tr -dc 'A-Za-z0-9' </dev/urandom | head -c 14); echo "Generated for you: $PASS"; fi

# --- Python engine, bound to localhost only; Caddy is the sole public entrypoint ---
cat > /etc/systemd/system/valev.service <<UNIT
[Unit]
Description=VALEV Valorant EV engine
After=network-online.target

[Service]
WorkingDirectory=$APPDIR
Environment=VALEV_PORT=8017
Environment=VALEV_HOST=127.0.0.1
Environment=VALEV_PASS=$PASS
ExecStart=/usr/bin/python3 $APPDIR/server.py
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
UNIT

# --- Caddy: automatic free HTTPS, no domain purchase needed (sslip.io resolves to this IP) ---
if ! command -v caddy >/dev/null; then
  apt-get update -y
  apt-get install -y -qq debian-keyring debian-archive-keyring apt-transport-https curl gnupg
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' | gpg --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' | tee /etc/apt/sources.list.d/caddy-stable.list > /dev/null
  apt-get update -y
  apt-get install -y caddy
fi

IP=$(curl -s --max-time 5 ifconfig.me || hostname -I | awk '{print $1}')
HOST="${IP//./-}.sslip.io"

cat > /etc/caddy/Caddyfile <<CADDY
$HOST {
	reverse_proxy 127.0.0.1:8017
}
CADDY

systemctl daemon-reload
systemctl enable --now valev
systemctl enable caddy
systemctl restart caddy
sleep 2

echo ""
echo "  =============================================="
echo "  VALEV is live 24/7, with real HTTPS, at:"
echo "     https://$HOST"
echo "  Password: $PASS"
echo "  =============================================="
echo "  Open that link on your iPhone, sign in once,"
echo "  then Share -> Add to Home Screen for an app icon."
echo ""
echo "  Manage:  systemctl restart valev   (restart engine)"
echo "           systemctl status caddy    (check HTTPS proxy)"
echo "           journalctl -u valev -f    (live engine logs)"
