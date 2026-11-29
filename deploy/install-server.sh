#!/usr/bin/env bash
# =============================================================================
#  دامەزراندنی بەرنامەی تاقیگە لەسەر سێرڤەری ئینتەرنێت (Ubuntu 22.04 / 24.04)
#  بەکارهێنان (وەک root):
#     curl -fsSL https://raw.githubusercontent.com/azadsalih993/taqiga/main/deploy/install-server.sh | \
#        sudo bash -s -- NAME.duckdns.org DUCKDNS_TOKEN
#  ئەنجام: https://NAME.duckdns.org (HTTPS ی خۆکار)، باکئەپی ڕۆژانە، دەستپێکردنی خۆکار.
# =============================================================================
set -euo pipefail

DOMAIN="${1:-}"
DUCK_TOKEN="${2:-}"
REPO="${REPO:-https://github.com/azadsalih993/taqiga.git}"
APP_DIR=/opt/taqiga
DATA_DIR=/var/lib/taqiga
ENV_FILE=/etc/taqiga.env

if [ "$(id -u)" -ne 0 ]; then echo "تکایە بە sudo جێبەجێی بکە"; exit 1; fi
if [ -z "$DOMAIN" ]; then echo "بەکارهێنان: install-server.sh NAME.duckdns.org [DUCKDNS_TOKEN]"; exit 1; fi

echo "==> ١/٧ نوێکردنەوەی سیستەم و دامەزراندنی پێداویستییەکان"
export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get install -y python3 python3-venv python3-pip git curl gnupg debian-keyring debian-archive-keyring apt-transport-https cron

echo "==> ٢/٧ دامەزراندنی Caddy (HTTPS ی خۆکار)"
if ! command -v caddy >/dev/null 2>&1; then
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' | gpg --dearmor --yes -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
  curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' > /etc/apt/sources.list.d/caddy-stable.list
  apt-get update -y
  apt-get install -y caddy
fi

echo "==> ٣/٧ دابەزاندنی بەرنامەکە"
id taqiga >/dev/null 2>&1 || useradd --system --home "$APP_DIR" --shell /usr/sbin/nologin taqiga
if [ -d "$APP_DIR/.git" ]; then git -C "$APP_DIR" pull --ff-only; else git clone --depth 1 "$REPO" "$APP_DIR"; fi
python3 -m venv "$APP_DIR/venv"
"$APP_DIR/venv/bin/pip" install --upgrade pip >/dev/null
"$APP_DIR/venv/bin/pip" install -r "$APP_DIR/requirements-server.txt"
mkdir -p "$DATA_DIR"
chown -R taqiga:taqiga "$DATA_DIR" "$APP_DIR"
chmod 750 "$DATA_DIR"

echo "==> ٤/٧ ڕێکخستن (کۆدی دامەزراندن بۆ یەکەم بەڕێوەبەر)"
if [ ! -f "$ENV_FILE" ]; then
  TOKEN=$(python3 -c 'import secrets; print(secrets.token_hex(5))')
  cat > "$ENV_FILE" <<ENVEOF
LAB_DATA_DIR=$DATA_DIR
LAB_BEHIND_PROXY=1
LAB_SETUP_TOKEN=$TOKEN
ENVEOF
  chmod 640 "$ENV_FILE"; chown root:taqiga "$ENV_FILE"
fi
TOKEN=$(grep LAB_SETUP_TOKEN "$ENV_FILE" | cut -d= -f2)

echo "==> ٥/٧ خزمەتگوزاری (دەستپێکردنی خۆکار و دووبارە دەستپێکردنەوە لە کاتی کێشە)"
cat > /etc/systemd/system/taqiga.service <<SVCEOF
[Unit]
Description=Construction Lab (Taqiga)
After=network-online.target
Wants=network-online.target

[Service]
User=taqiga
Group=taqiga
WorkingDirectory=$APP_DIR
EnvironmentFile=$ENV_FILE
ExecStart=$APP_DIR/venv/bin/waitress-serve --host=127.0.0.1 --port=8765 --threads=8 wsgi:app
Restart=always
RestartSec=5
# کاتی بەس بۆ باکئەپ پێش وەستان
TimeoutStopSec=120

[Install]
WantedBy=multi-user.target
SVCEOF
systemctl daemon-reload
systemctl enable --now taqiga
systemctl restart taqiga

echo "==> ٦/٧ HTTPS بۆ $DOMAIN"
cat > /etc/caddy/Caddyfile <<CADDYEOF
$DOMAIN {
    encode gzip
    reverse_proxy 127.0.0.1:8765
    header {
        Strict-Transport-Security "max-age=31536000"
        X-Content-Type-Options nosniff
        Referrer-Policy same-origin
    }
}
CADDYEOF
systemctl enable caddy
systemctl restart caddy

echo "==> ٧/٧ فایەروۆڵ و DuckDNS"
# وێنەکانی Ubuntu ی Oracle پۆرتی 80/443 دادەخەن
if command -v iptables >/dev/null 2>&1; then
  iptables -C INPUT -p tcp -m multiport --dports 80,443 -j ACCEPT 2>/dev/null || \
    iptables -I INPUT 1 -p tcp -m multiport --dports 80,443 -j ACCEPT
  if command -v netfilter-persistent >/dev/null 2>&1; then netfilter-persistent save || true; fi
fi
if command -v ufw >/dev/null 2>&1 && ufw status | grep -q active; then ufw allow 80/tcp; ufw allow 443/tcp; fi
if [ -n "$DUCK_TOKEN" ]; then
  SUB="${DOMAIN%%.duckdns.org}"
  echo "*/5 * * * * root curl -fsS 'https://www.duckdns.org/update?domains=$SUB&token=$DUCK_TOKEN&ip=' >/dev/null 2>&1" > /etc/cron.d/duckdns
  curl -fsS "https://www.duckdns.org/update?domains=$SUB&token=$DUCK_TOKEN&ip=" || true
  echo
fi
cp "$APP_DIR/deploy/update-server.sh" /usr/local/bin/taqiga-update 2>/dev/null && chmod +x /usr/local/bin/taqiga-update || true

sleep 3
echo
echo "============================================================"
if curl -fsS http://127.0.0.1:8765/api/health >/dev/null; then echo " ✓ بەرنامەکە کار دەکات"; else echo " ✗ بەرنامەکە کار ناکات: journalctl -u taqiga -n 50"; fi
echo " ناونیشان:        https://$DOMAIN"
echo " کۆدی دامەزراندن: $TOKEN     (بۆ دروستکردنی یەکەم بەڕێوەبەر)"
echo " نوێکردنەوە:      sudo taqiga-update"
echo " داتاکان:         $DATA_DIR"
echo "============================================================"
