#!/usr/bin/env bash
# نوێکردنەوەی بەرنامەکە لەسەر سێرڤەر بۆ دوایین وەشان (پێشتر باکئەپی خۆکار دەکرێت لە کاتی گۆڕینی بنکەی داتا)
set -euo pipefail
APP_DIR=/opt/taqiga
git -C "$APP_DIR" pull --ff-only
"$APP_DIR/venv/bin/pip" install -r "$APP_DIR/requirements-server.txt" >/dev/null
chown -R taqiga:taqiga "$APP_DIR"
systemctl restart taqiga
sleep 3
curl -fsS http://127.0.0.1:8765/api/health && echo && echo "✓ نوێکرایەوە"
