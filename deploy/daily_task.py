"""
کاری ڕۆژانە (PythonAnywhere ← Tasks): باکئەپ + پشکنینی باکئەپێک + ڕێکخستنی کۆنەکان.
    python3.10 /home/USER/taqiga/deploy/daily_task.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import wsgi  # noqa: E402,F401 — ژینگە دەخوێنێتەوە و بنکەی داتا ئامادە دەکات
from server import backup as bk  # noqa: E402
from server.config import Paths  # noqa: E402

paths = Paths()
info = bk.maybe_auto_backup(paths)
print("backup:", info["filename"] if info else "not needed")
print("verify:", bk.maybe_verify_one(paths, every_hours=0))
