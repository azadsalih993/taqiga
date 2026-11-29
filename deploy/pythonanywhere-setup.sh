#!/usr/bin/env bash
# =============================================================================
#  دامەزراندنی بەرنامەی تاقیگە لەسەر PythonAnywhere (بەخۆڕایی، بەبێ کارت)
#  لە Bash console ی PythonAnywhere:
#     curl -fsSL https://raw.githubusercontent.com/azadsalih993/taqiga/main/deploy/pythonanywhere-setup.sh | bash
#  پێشتر لە Web tab: «Add a new web app» ← Manual configuration ← Python 3.10
# =============================================================================
set -euo pipefail
PY=python3.10
APP=$HOME/taqiga
VENV=$HOME/taqiga-venv
DATA=$HOME/taqiga-data
ENVF=$HOME/.taqiga.env
WSGI=/var/www/${USER}_pythonanywhere_com_wsgi.py

echo "==> ١/٤ دابەزاندنی بەرنامەکە"
if [ -d "$APP/.git" ]; then git -C "$APP" pull --ff-only; else git clone --depth 1 https://github.com/azadsalih993/taqiga.git "$APP"; fi

echo "==> ٢/٤ دامەزراندنی پێداویستییەکان (چەند خولەکێک)"
[ -d "$VENV" ] || $PY -m venv "$VENV"
"$VENV/bin/pip" install -q --upgrade pip
"$VENV/bin/pip" install -q -r "$APP/requirements-server.txt"

echo "==> ٣/٤ ڕێکخستن"
mkdir -p "$DATA"
if [ ! -f "$ENVF" ]; then
  TOKEN=$(python3 -c 'import secrets; print(secrets.token_hex(5))')
  cat > "$ENVF" <<ENVEOF
LAB_DATA_DIR=$DATA
LAB_BEHIND_PROXY=1
LAB_NO_SCHEDULER=1
LAB_MAX_SERVER_BACKUPS=3
LAB_SETUP_TOKEN=$TOKEN
ENVEOF
  chmod 600 "$ENVF"
fi
TOKEN=$(grep LAB_SETUP_TOKEN "$ENVF" | cut -d= -f2)

echo "==> ٤/٤ فایلی WSGI"
if [ -f "$WSGI" ]; then
  cat > "$WSGI" <<WSGIEOF
import sys
path = "$APP"
if path not in sys.path:
    sys.path.insert(0, path)
from wsgi import application  # noqa
WSGIEOF
  echo "   ✓ $WSGI"
else
  echo "   ✗ هێشتا Web app دروست نەکراوە. لە Web tab دروستی بکە (Manual configuration, Python 3.10) و ئەم فەرمانە دووبارە بکەرەوە."
fi

echo
echo "============================================================"
echo " لە Web tab ئەمانە دابنێ:"
echo "   Virtualenv:      $VENV"
echo "   Force HTTPS:     Enabled"
echo "   پاشان دوگمەی سەوزی Reload دابگرە"
echo
echo " لە Tasks tab (کاری ڕۆژانە بۆ باکئەپ):"
echo "   $VENV/bin/python $APP/deploy/daily_task.py"
echo
echo " ناونیشان:        https://${USER}.pythonanywhere.com"
echo " کۆدی دامەزراندن: $TOKEN"
echo "============================================================"
