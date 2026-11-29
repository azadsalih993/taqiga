"""
سێرڤەری سیستەمی بەڕێوەبردنی تاقیگە — Flask application factory.
"""
import os
import shutil
import time
from datetime import timedelta

from flask import Flask, jsonify, request, send_from_directory

from .config import Paths, WEB_DIR, APP_VERSION
from . import db as dbm
from .seed import seed
from . import backup as bk


def _pre_upgrade_backup(paths):
    """پێش نوێکردنەوەی بنکەی داتا بۆ وەشانێکی نوێ، باکئەپێکی تەواو دروست دەکرێت."""
    if not os.path.exists(paths.db):
        return
    import sqlite3
    con = sqlite3.connect(paths.db)
    try:
        ver = con.execute("PRAGMA user_version").fetchone()[0]
    finally:
        con.close()
    if ver == 0 or ver >= len(dbm.MIGRATIONS):
        return
    try:
        bk.create_backup(paths, kind="pre_upgrade", note=f"Automatic before upgrade (schema {ver} -> {len(dbm.MIGRATIONS)})")
    except Exception as e:  # noqa: BLE001 — ئەگەر ZIP نەکرا، لانیکەم کۆپییەکی بنکەی داتا
        dest = os.path.join(paths.root, f"lab_pre_upgrade_v{ver}_{int(time.time())}.db")
        src, dst = sqlite3.connect(paths.db), sqlite3.connect(dest)
        try:
            src.backup(dst)
        finally:
            dst.close()
            src.close()
        with open(os.path.join(paths.logs, "backup_errors.log"), "a", encoding="utf-8") as f:
            f.write(f"{dbm.now()} pre-upgrade backup failed ({e}); raw copy saved to {dest}\n")


def _db_health(paths):
    """پشکنینی خێرای دروستی بنکەی داتا لە کاتی کردنەوە."""
    import sqlite3
    try:
        con = sqlite3.connect(paths.db, timeout=30)
        try:
            r = con.execute("PRAGMA quick_check").fetchone()[0]
        finally:
            con.close()
        return {"ok": r == "ok", "detail": r}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "detail": str(e)}


def create_app(paths=None, start_scheduler=True):
    if os.environ.get("LAB_NO_SCHEDULER"):
        start_scheduler = False  # باکئەپ بە کاری خشتەکراوی سێرڤەر یان لە کاتی داواکاریی کۆمپیوتەر دەکرێت
    paths = paths or Paths()
    _pre_upgrade_backup(paths)
    app = Flask(__name__, static_folder=WEB_DIR, static_url_path="/static")
    app.config.update(
        PATHS=paths,
        SECRET_KEY=paths.secret_key(),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Strict",
        PERMANENT_SESSION_LIFETIME=timedelta(days=7),
        MAX_CONTENT_LENGTH=2 * 1024 * 1024 * 1024,  # سنووری گشتی؛ سنووری ڕاستەقینە لە ڕێکخستنەکانە
        JSON_AS_ASCII=False,
        SCHEMA_VERSION=dbm.migrate(paths.db),
    )
    app.json.ensure_ascii = False
    # سێرڤەری ئینتەرنێت لە پشت Caddy (HTTPS): ناونیشانی ڕاستەقینەی بەکارهێنەر و کووکیی تەنها-HTTPS
    if os.environ.get("LAB_BEHIND_PROXY"):
        from werkzeug.middleware.proxy_fix import ProxyFix
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
        app.config["SESSION_COOKIE_SECURE"] = True
    app.config["DB_HEALTH"] = _db_health(paths)
    if not app.config["DB_HEALTH"]["ok"]:
        with open(os.path.join(paths.logs, "backup_errors.log"), "a", encoding="utf-8") as f:
            f.write(f"{dbm.now()} DATABASE INTEGRITY PROBLEM: {app.config['DB_HEALTH']['detail']}\n")
    seed(paths.db)
    _cleanup_tmp(paths)

    from .api import core, catalog, reports, analytics, backup_api, cases, extras
    for bp in (core.bp, catalog.bp, reports.bp, analytics.bp, backup_api.bp, cases.bp, extras.bp):
        app.register_blueprint(bp)

    app.teardown_appcontext(dbm.close_db)

    @app.before_request
    def _csrf_guard():
        # پاراستن لە CSRF: هەموو داواکارییە گۆڕەرەکان دەبێت ئەم سەرپەڕەیەیان هەبێت
        if request.path.startswith("/api/") and request.method not in ("GET", "HEAD", "OPTIONS"):
            if request.headers.get("X-Requested-With") != "LabApp":
                return jsonify(error="csrf"), 400
            # لە کاتی گەڕاندنەوەی باکئەپدا هیچ گۆڕانکارییەک وەرناگیرێت
            if bk.RESTORING.is_set():
                return jsonify(error="maintenance"), 503

    @app.after_request
    def _headers(resp):
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        if request.path.startswith("/api/"):
            resp.headers["Cache-Control"] = "no-store"
        return resp

    @app.route("/")
    def index():
        return send_from_directory(WEB_DIR, "index.html")

    @app.errorhandler(404)
    def _404(e):
        if request.path.startswith("/api/"):
            return jsonify(error="not_found"), 404
        return send_from_directory(WEB_DIR, "index.html")

    @app.errorhandler(413)
    def _413(e):
        return jsonify(error="file_too_large"), 413

    @app.errorhandler(500)
    def _500(e):
        return jsonify(error="server_error", detail=str(getattr(e, "original_exception", e))), 500

    import hashlib
    data_id = hashlib.sha256(os.path.abspath(paths.root).encode("utf-8")).hexdigest()[:12]

    @app.route("/api/health")
    def health():
        # data_id: بۆ ئەوەی کردنەوەی دووەمی بەرنامە بزانێت هەمان داتایە (بێ ئاشکراکردنی ڕێڕەو)
        return jsonify(ok=True, app="ConstructionLab", version=APP_VERSION, schema=app.config["SCHEMA_VERSION"], data_id=data_id)

    if start_scheduler:
        import threading

        def _startup_backup():
            # لە پاشبنەمادا — بۆ ئەوەی کردنەوەی بەرنامە بە باکئەپی گەورە هێواش نەبێت
            try:
                con = dbm.connect(paths.db)
                row = con.execute("SELECT value FROM settings WHERE key='backup_on_startup'").fetchone()
                con.close()
                if row is None or row[0] == "true":
                    bk.maybe_auto_backup(paths, kind="startup")
            except Exception as e:  # noqa: BLE001
                with open(os.path.join(paths.logs, "backup_errors.log"), "a", encoding="utf-8") as f:
                    f.write(f"{dbm.now()} startup backup: {e}\n")
        threading.Thread(target=_startup_backup, daemon=True, name="startup-backup").start()
        app.scheduler = bk.Scheduler(paths)
        app.scheduler.start()
    else:
        app.scheduler = None
    return app


def _cleanup_tmp(paths):
    """فایلە کاتییەکانی کۆنتر لە ٢٤ کاتژمێر دەسڕێتەوە."""
    cutoff = time.time() - 86400
    for name in os.listdir(paths.tmp):
        p = os.path.join(paths.tmp, name)
        try:
            if os.path.getmtime(p) < cutoff:
                shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
        except OSError:
            pass
