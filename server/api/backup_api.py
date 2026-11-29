"""
API: باکئەپ و گەڕاندنەوە.
"""
import io
import os
import re
import shutil
import sqlite3
import time
import uuid
from datetime import datetime

from flask import Blueprint, jsonify, request, send_file, current_app

from . import body, to_int
from .reports import build_workbook, _base_select, _report_out, _tags_for
from ..auth import require, current_user, audit
from .. import backup as bk
from ..db import rows, get_setting
from ..config import data_location_risk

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
    # ئاگادارکردنەوەی سەلامەتی: ئایا کۆپییەک لە دەرەوەی ئەم دیسکە هەیە؟
    mirrors = get_setting("backup_mirror_dirs", []) or []

    def _dev(p):
        try:
            return os.stat(p).st_dev
        except OSError:
            return None
    same_drive = _dev(paths.backups) == _dev(paths.root)
    mstat = bk.mirror_status(paths)
    return jsonify(items=items, folder=paths.backups, default_folder=paths.default_backups,
                   offsite=bool(mirrors) or not same_drive, same_drive=same_drive, mirror_status=mstat,
                   mirror_failed=bool(mstat and any(not r["ok"] for r in mstat.get("results", []))),
                   free_space=bk.free_space(paths.backups), data_size=bk.estimate_size(paths),
                   db_health=current_app.config.get("DB_HEALTH"),
                   integrity_alert=bk.integrity_alert(paths), clock_problem=bk.clock_problem(paths),
                   location_risk=data_location_risk(paths.root), data_dir=paths.root,
                   damaged=[b["filename"] for b in items if b.get("verified") and not b["verified"]["ok"]],
                   custom_folder=paths.custom_backup_dir(),
                   custom_unavailable=bool(paths.custom_backup_dir()) and paths.backups == paths.default_backups,
                   can_pick=bool(current_app.config.get("WEBVIEW_WINDOW")), last=bk.last_backup_time(paths),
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
    res = bk.verify_backup(p, _paths())
    bk.record_verify(_paths(), name, res)
    return jsonify(res)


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
    items = bk.list_backups(_paths())
    # نوێترین باکئەپ ناسڕدرێتەوە — هەمیشە لانیکەم یەک کۆپی دەمێنێت
    if items and items[0]["filename"] == name:
        return jsonify(error="cannot_delete_latest"), 400
    bk.soft_delete(_paths(), name)
    audit("delete", "backup", None, {"file": name, "hold_days": bk.HOLD_DAYS})
    return jsonify(ok=True, hold_days=bk.HOLD_DAYS)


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
    # کلیلی نهێنی لەوانەیە لە باکئەپەوە هاتبێت (بۆ دروستی QR) — سێشنەکان دەبێت دووبارە بچنە ژوورەوە
    current_app.config["SECRET_KEY"] = _paths().secret_key()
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
    """پشکنینی دروستی بنکەی داتای ئێستا + بوونی هەموو فایلەکان + (deep=1) بەراوردی SHA-256 ی
    هەر فایلێک لەگەڵ ئەوەی لە کاتی بارکردن تۆمارکراوە (دۆزینەوەی فایلی تێکچوو یان دەستکاریکراو)."""
    paths = _paths()
    deep = request.args.get("deep") == "1" or body().get("deep")
    con = sqlite3.connect(paths.db)
    try:
        res = con.execute("PRAGMA integrity_check").fetchone()[0]
        fk = con.execute("PRAGMA foreign_key_check").fetchall()
    finally:
        con.close()
    missing, modified, checked = [], [], 0
    recs = [dict(a, kind="report") for a in rows("""SELECT id, report_id, original_name, stored_path, sha256 FROM attachments
                                                     WHERE deleted_at IS NULL""")]
    recs += [dict(a, kind="case") for a in rows("""SELECT id, case_id, original_name, stored_path, sha256 FROM case_files
                                                   WHERE deleted_at IS NULL""")]
    for a in recs:
        full = os.path.join(paths.attachments, a["stored_path"])
        if not os.path.exists(full):
            missing.append(a)
        elif deep and a.get("sha256"):
            checked += 1
            if bk.sha256_file(full) != a["sha256"]:
                modified.append(a)
    for a in missing + modified:
        a.pop("sha256", None)
    ok = res == "ok" and not fk and not missing and not modified
    audit("integrity_check", "backup", None, {"deep": bool(deep), "ok": ok, "missing": len(missing), "modified": len(modified)})
    return jsonify(db=res, foreign_key_errors=len(fk), missing_files=missing, modified_files=modified,
                   checked=checked, deep=bool(deep), ok=ok)


@bp.post("/integrity/accept")
@require("backup.restore")
def accept_integrity():
    """«تێگەیشتم»: ئەو فایلانەی ئێستا گۆڕاو/ونبوون قبوڵ دەکرێن؛ کێشەی نوێ هەر ئاگادار دەکاتەوە."""
    n = bk.accept_alert(_paths(), current_user()["username"])
    audit("accept_integrity_alert", "backup", None, {"files": n})
    return jsonify(ok=True, accepted=n)


# ------------------------------------------------------------------ هەور ← کۆمپیوتەر
_bad_keys = {}


@bp.get("/remote/latest")
def remote_latest():
    """بۆ کۆمپیوتەری خۆت: نوێترین باکئەپ بە کلیلی هاوکاتکردن (بێ چوونەژوورەوە)."""
    from .. import cloudsync
    ip = request.remote_addr or "?"
    n, first = _bad_keys.get(ip, (0, 0))
    if n >= 10 and time.time() - first < 900:
        return jsonify(error="too_many_attempts"), 429
    if not cloudsync.check_sync_key(_paths(), request.headers.get("X-Sync-Key", "")):
        _bad_keys[ip] = (n + 1, first if n else time.time())
        return jsonify(error="unauthorized"), 401
    _bad_keys.pop(ip, None)
    try:
        b = cloudsync.latest_for_pull(_paths())
    except Exception as e:  # noqa: BLE001
        return jsonify(error="backup_failed", detail=str(e)), 500
    if not b:
        return jsonify(error="no_backup"), 404
    p = os.path.join(_paths().backups, b["filename"])
    resp = send_file(p, as_attachment=True, download_name=b["filename"], mimetype="application/zip")
    resp.headers["X-Backup-Name"] = b["filename"]
    resp.headers["X-Backup-Sha256"] = bk.sha256_file(p)
    return resp


@bp.get("/sync-key")
@require("backup.restore")
def sync_key_info():
    from .. import cloudsync
    return jsonify(cloudsync.sync_key_info(_paths()))


@bp.post("/sync-key")
@require("backup.restore")
def sync_key_new():
    """کلیلێکی نوێ دروست دەکات (کلیلی کۆن کار ناکات). تەنها ئێستا پیشان دەدرێت."""
    from .. import cloudsync
    key = cloudsync.new_sync_key(_paths())
    audit("create", "sync_key", None, {})
    return jsonify(key=key)


@bp.delete("/sync-key")
@require("backup.restore")
def sync_key_revoke():
    from .. import cloudsync
    cloudsync.revoke_sync_key(_paths())
    audit("delete", "sync_key", None, {})
    return jsonify(ok=True)


@bp.get("/cloud")
@require("backup.create", "backup.restore")
def cloud_get():
    from .. import cloudsync
    return jsonify(cloudsync.public_conf(_paths()))


@bp.put("/cloud")
@require("backup.restore")
def cloud_set():
    from .. import cloudsync
    d = body()
    conf = cloudsync.get_conf(_paths())
    conf["url"] = cloudsync.normalize_url(d.get("url"))
    if d.get("key"):
        conf["key"] = d["key"].strip()
    if d.get("clear"):
        conf = {}
    conf["interval_hours"] = max(1, min(168, to_int(d.get("interval_hours"), conf.get("interval_hours") or 6)))
    cloudsync.save_conf(_paths(), conf)
    audit("update", "cloud_copy", None, {"url": conf.get("url"), "interval_hours": conf.get("interval_hours")})
    return jsonify(cloudsync.public_conf(_paths()))


@bp.post("/cloud/pull")
@require("backup.create", "backup.restore")
def cloud_pull_now():
    from .. import cloudsync
    res = cloudsync.pull(_paths())
    return jsonify(res), (200 if res["ok"] else 502)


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


# ------------------------------------------------------------------ فۆڵدەری باکئەپ
@bp.put("/folder")
@require("backup.restore")
def set_folder():
    """گۆڕینی فۆڵدەری سەرەکی باکئەپ. path بەتاڵ = گەڕانەوە بۆ بنەڕەت."""
    d = body()
    paths = _paths()
    new = (d.get("path") or "").strip().strip('"')
    old = paths.backups
    if new:
        new = os.path.abspath(os.path.expanduser(new))
        try:
            os.makedirs(new, exist_ok=True)
            probe = os.path.join(new, ".write_test_" + uuid.uuid4().hex)
            with open(probe, "w") as f:
                f.write("ok")
            os.remove(probe)
        except (OSError, ValueError) as e:
            return jsonify(error="folder_not_writable", detail=str(e)), 400
        if os.path.normcase(new) == os.path.normcase(paths.default_backups):
            new = ""
    moved, failed = 0, []
    target = new or paths.default_backups
    if d.get("move_existing", True) and os.path.normcase(os.path.abspath(old)) != os.path.normcase(os.path.abspath(target)):
        for f in os.listdir(old):
            if NAME_RE.match(f):
                try:
                    dest = os.path.join(target, f)
                    if not os.path.exists(dest):
                        shutil.copy2(os.path.join(old, f), dest)
                        if bk.sha256_file(dest) != bk.sha256_file(os.path.join(old, f)):
                            raise IOError("checksum mismatch")
                    os.remove(os.path.join(old, f))
                    moved += 1
                except Exception as e:  # noqa: BLE001
                    failed.append(f"{f}: {e}")
    paths.set_backup_dir(new)
    audit("update", "backup_folder", None, {"from": old, "to": paths.backups, "moved": moved})
    return jsonify(folder=paths.backups, custom_folder=paths.custom_backup_dir(), moved=moved, failed=failed)


@bp.post("/pick-folder")
@require("backup.restore")
def pick_folder():
    """پەنجەرەی هەڵبژاردنی فۆڵدەری ویندۆز (تەنها لە پەنجەرەی بەرنامەکە)."""
    win = current_app.config.get("WEBVIEW_WINDOW")
    if not win or request.remote_addr not in ("127.0.0.1", "::1"):
        return jsonify(error="not_available"), 501
    try:
        import webview
        res = win.create_file_dialog(webview.FOLDER_DIALOG, directory=_paths().backups)
    except Exception as e:  # noqa: BLE001
        return jsonify(error="not_available", detail=str(e)), 501
    if not res:
        return jsonify(path=None)
    return jsonify(path=res[0] if isinstance(res, (list, tuple)) else res)
