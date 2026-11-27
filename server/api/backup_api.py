"""
API: باکئەپ و گەڕاندنەوە.
"""
import io
import os
import re
import shutil
import sqlite3
import uuid
from datetime import datetime

from flask import Blueprint, jsonify, request, send_file, current_app

from . import body
from .reports import build_workbook, _base_select, _report_out, _tags_for
from ..auth import require, current_user, audit
from .. import backup as bk
from ..db import rows, get_setting

bp = Blueprint("backup", __name__, url_prefix="/api/backup")

NAME_RE = re.compile(r"^backup_[\w\-]+\.zip$")


def _paths():
    return current_app.config["PATHS"]


def _file(name):
    if not NAME_RE.match(name or ""):
        return None
    p = os.path.join(_paths().backups, name)
    return p if os.path.isfile(p) else None


@bp.get("")
@require("backup.create", "backup.restore")
def list_all():
    paths = _paths()
    items = bk.list_backups(paths)
    sched = getattr(current_app, "scheduler", None)
    return jsonify(items=items, folder=paths.backups, last=bk.last_backup_time(paths),
                   interval_hours=get_setting("backup_interval_hours", 24), auto=get_setting("backup_auto_enabled", True),
                   mirror_dirs=get_setting("backup_mirror_dirs", []), scheduler_error=sched.last_error if sched else None)


@bp.post("")
@require("backup.create")
def create():
    try:
        info = bk.create_backup(_paths(), kind="manual", note=body().get("note", ""), username=current_user()["username"])
    except Exception as e:  # noqa: BLE001
        return jsonify(error="backup_failed", detail=str(e)), 500
    audit("create", "backup", None, {"file": info["filename"]})
    return jsonify(item=info)


@bp.post("/<name>/verify")
@require("backup.create", "backup.restore")
def verify(name):
    p = _file(name)
    if not p:
        return jsonify(error="not_found"), 404
    return jsonify(bk.verify_backup(p, _paths()))


@bp.get("/<name>/download")
@require("backup.create", "backup.restore")
def download(name):
    p = _file(name)
    if not p:
        return jsonify(error="not_found"), 404
    return send_file(p, as_attachment=True, download_name=name)


@bp.delete("/<name>")
@require("backup.restore")
def delete(name):
    p = _file(name)
    if not p:
        return jsonify(error="not_found"), 404
    os.remove(p)
    audit("delete", "backup", None, {"file": name})
    return jsonify(ok=True)


@bp.post("/<name>/restore")
@require("backup.restore")
def restore(name):
    p = _file(name)
    if not p:
        return jsonify(error="not_found"), 404
    if body().get("confirm") != "RESTORE":
        return jsonify(error="confirm_required"), 400
    try:
        res = bk.restore_backup(_paths(), p, current_app.config["SCHEMA_VERSION"], current_user()["username"])
    except Exception as e:  # noqa: BLE001
        return jsonify(error="restore_failed", detail=str(e)), 400
    audit("restore", "backup", None, res)
    return jsonify(res)


@bp.post("/upload")
@require("backup.restore")
def upload():
    """هێنانی فایلی باکئەپ لە دەرەوە (فلاش، ئیمەیڵ...) بۆ لیستی باکئەپەکان."""
    fs = request.files.get("file")
    if not fs or not (fs.filename or "").lower().endswith(".zip"):
        return jsonify(error="invalid_file"), 400
    paths = _paths()
    tmp = os.path.join(paths.tmp, uuid.uuid4().hex + ".zip")
    fs.save(tmp)
    v = bk.verify_backup(tmp, paths)
    if not v["ok"]:
        os.remove(tmp)
        return jsonify(error="invalid_backup", details=v["errors"]), 400
    name = f"backup_{datetime.now():%Y%m%d_%H%M%S}_imported.zip"
    shutil.move(tmp, os.path.join(paths.backups, name))
    audit("upload", "backup", None, {"file": name, "original": fs.filename})
    return jsonify(item=bk.describe(os.path.join(paths.backups, name)))


@bp.post("/integrity")
@require("backup.create", "backup.restore")
def integrity():
    """پشکنینی دروستی بنکەی داتای ئێستا و بوونی فایلی هاوپێچەکان."""
    paths = _paths()
    con = sqlite3.connect(paths.db)
    try:
        res = con.execute("PRAGMA integrity_check").fetchone()[0]
        fk = con.execute("PRAGMA foreign_key_check").fetchall()
    finally:
        con.close()
    missing = []
    for a in rows("SELECT id, report_id, original_name, stored_path FROM attachments WHERE deleted_at IS NULL"):
        if not os.path.exists(os.path.join(paths.attachments, a["stored_path"])):
            missing.append(a)
    return jsonify(db=res, foreign_key_errors=len(fk), missing_files=missing, ok=(res == "ok" and not fk and not missing))


@bp.get("/export-all.xlsx")
@require("backup.create")
def export_all():
    """هەناردەی هەموو داتاکان بۆ Excel — باکئەپێکی خوێندراو بە مرۆڤ."""
    lang = request.args.get("lang", "en")
    items = rows(_base_select() + " WHERE r.deleted_at IS NULL ORDER BY r.test_date, r.id")
    tags = _tags_for([r["id"] for r in items])
    for r in items:
        _report_out(r)
        r["tags"] = tags.get(r["id"], [])
    wb = build_workbook(items, lang)
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    audit("export_all", "backup", None, {"count": len(items)})
    return send_file(buf, as_attachment=True, download_name=f"lab_full_export_{datetime.now():%Y%m%d}.xlsx",
                     mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
