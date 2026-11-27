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


def create_app(paths=None, start_scheduler=True):
    paths = paths or Paths()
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

    @app.route("/api/health")
    def health():
        return jsonify(ok=True, version=APP_VERSION, schema=app.config["SCHEMA_VERSION"])

    if start_scheduler:
        try:
            con = dbm.connect(paths.db)
            row = con.execute("SELECT value FROM settings WHERE key='backup_on_startup'").fetchone()
            con.close()
            if row is None or row[0] == "true":
                bk.maybe_auto_backup(paths, kind="startup")
        except Exception as e:  # noqa: BLE001
            with open(os.path.join(paths.logs, "backup_errors.log"), "a", encoding="utf-8") as f:
                f.write(f"{dbm.now()} startup backup: {e}\n")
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
