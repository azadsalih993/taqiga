"""
سیستەمی باکئەپ — Backup engine.

تایبەتمەندییەکان:
  * وێنەگرتنی سەلامەتی بنکەی داتا بە SQLite Online Backup API (تەنانەت لە کاتی کارکردندا)
  * هەموو هاوپێچەکان + لۆگۆ لەناو یەک فایلی ZIP
  * manifest.json بە SHA-256 ی هەر فایلێک ← پشکنینی دروستی (integrity)
  * PRAGMA integrity_check لەسەر بنکەی داتای ناو باکئەپ
  * باکئەپی خۆکار بەپێی کات (هەر X کاتژمێر) + لە کاتی کردنەوە/داخستنی بەرنامە
  * کۆپیکردنی خۆکار بۆ شوێنی دووەم (فلاش، هاردی دەرەکی، OneDrive/Google Drive)
  * پاراستنی ژمارەیەکی دیاریکراو (Retention)
  * پێش هەر گەڕاندنەوەیەک (Restore) باکئەپێکی پاراستن دروست دەکرێت
"""
import hashlib
import json
import os
import shutil
import sqlite3
import tempfile
import threading
import time
import zipfile
from datetime import datetime

from .config import APP_VERSION
from . import db as dbm

_lock = threading.Lock()
MANIFEST = "manifest.json"


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _settings(paths):
    con = dbm.connect(paths.db)
    try:
        out = {}
        for r in con.execute("SELECT key, value FROM settings WHERE key LIKE 'backup_%'"):
            try:
                out[r["key"]] = json.loads(r["value"])
            except ValueError:
                out[r["key"]] = r["value"]
        return out
    finally:
        con.close()


def _snapshot_db(src_path, dest_path):
    src = sqlite3.connect(src_path, timeout=60)
    dst = sqlite3.connect(dest_path)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()


def _integrity(db_path):
    con = sqlite3.connect(db_path)
    try:
        res = con.execute("PRAGMA integrity_check").fetchone()[0]
        ver = con.execute("PRAGMA user_version").fetchone()[0]
        counts = {}
        for t in ("reports", "attachments", "test_types", "tags", "users", "projects"):
            try:
                counts[t] = con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            except sqlite3.Error:
                counts[t] = None
        return res == "ok", res, ver, counts
    finally:
        con.close()


def create_backup(paths, kind="manual", note="", username=None):
    """باکئەپ دروست دەکات و زانیارییەکانی دەگەڕێنێتەوە."""
    with _lock:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        name = f"backup_{ts}_{kind}.zip"
        final_path = os.path.join(paths.backups, name)
        n = 1
        while os.path.exists(final_path):
            name = f"backup_{ts}_{kind}_{n}.zip"
            final_path = os.path.join(paths.backups, name)
            n += 1
        work = tempfile.mkdtemp(dir=paths.tmp)
        try:
            snap = os.path.join(work, "lab.db")
            _snapshot_db(paths.db, snap)
            ok, msg, schema, counts = _integrity(snap)
            if not ok:
                raise RuntimeError(f"Database integrity check failed: {msg}")

            files = {"lab.db": sha256_file(snap)}
            extra = []
            for folder in ("attachments", "branding"):
                base = getattr(paths, folder)
                for root, _dirs, fnames in os.walk(base):
                    for fn in fnames:
                        full = os.path.join(root, fn)
                        rel = folder + "/" + os.path.relpath(full, base).replace(os.sep, "/")
                        files[rel] = sha256_file(full)
                        extra.append((full, rel))

            manifest = {
                "app": "ConstructionLab",
                "app_version": APP_VERSION,
                "schema_version": schema,
                "created_at": dbm.now(),
                "kind": kind,
                "note": note or "",
                "created_by": username,
                "counts": counts,
                "files": files,
            }
            tmp_zip = os.path.join(work, name)
            with zipfile.ZipFile(tmp_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
                z.writestr(MANIFEST, json.dumps(manifest, ensure_ascii=False, indent=2))
                z.write(snap, "lab.db")
                for full, rel in extra:
                    z.write(full, rel)
            # پشکنینی فایلی دروستکراو پێش جێگیرکردن
            v = verify_backup(tmp_zip, paths)
            if not v["ok"]:
                raise RuntimeError("Backup verification failed: " + "; ".join(v["errors"]))
            shutil.move(tmp_zip, final_path)
        finally:
            shutil.rmtree(work, ignore_errors=True)

        info = describe(final_path)
        info["mirrored"] = _mirror(paths, final_path)
        _retention(paths)
        return info


def _mirror(paths, zip_path):
    """کۆپی بۆ شوێنە دەرەکییەکان."""
    st = _settings(paths)
    targets = st.get("backup_mirror_dirs") or []
    if isinstance(targets, str):
        targets = [t.strip() for t in targets.splitlines() if t.strip()]
    results = []
    for t in targets:
        try:
            os.makedirs(t, exist_ok=True)
            dest = os.path.join(t, os.path.basename(zip_path))
            shutil.copy2(zip_path, dest)
            if sha256_file(dest) != sha256_file(zip_path):
                raise IOError("checksum mismatch after copy")
            results.append({"dir": t, "ok": True})
            _prune_dir(t, st)
        except Exception as e:  # noqa: BLE001 — هەڵەی شوێنی دەرەکی نابێت باکئەپی سەرەکی بوەستێنێت
            results.append({"dir": t, "ok": False, "error": str(e)})
    return results


def _prune_dir(folder, st):
    keep_auto = int(st.get("backup_keep_auto", 30) or 0)
    keep_manual = int(st.get("backup_keep_manual", 0) or 0)
    files = sorted(
        (f for f in os.listdir(folder) if f.startswith("backup_") and f.endswith(".zip")), reverse=True
    )
    groups = {"auto": [], "manual": [], "other": []}
    for f in files:
        if "_auto" in f or "_startup" in f or "_shutdown" in f:
            groups["auto"].append(f)
        elif "_manual" in f:
            groups["manual"].append(f)
        else:
            groups["other"].append(f)
    to_delete = []
    if keep_auto > 0:
        to_delete += groups["auto"][keep_auto:]
    if keep_manual > 0:
        to_delete += groups["manual"][keep_manual:]
    to_delete += groups["other"][20:]  # pre_restore: کۆتا ٢٠ دەهێڵرێتەوە
    for f in to_delete:
        try:
            os.remove(os.path.join(folder, f))
        except OSError:
            pass


def _retention(paths):
    _prune_dir(paths.backups, _settings(paths))


def describe(zip_path):
    st = os.stat(zip_path)
    info = {
        "filename": os.path.basename(zip_path),
        "size": st.st_size,
        "modified": datetime.fromtimestamp(st.st_mtime).replace(microsecond=0).isoformat(sep=" "),
    }
    try:
        with zipfile.ZipFile(zip_path) as z:
            m = json.loads(z.read(MANIFEST).decode("utf-8"))
        info.update(
            created_at=m.get("created_at"),
            kind=m.get("kind"),
            note=m.get("note"),
            created_by=m.get("created_by"),
            counts=m.get("counts"),
            schema_version=m.get("schema_version"),
            app_version=m.get("app_version"),
            files_count=len(m.get("files", {})),
        )
    except Exception:  # noqa: BLE001
        info.update(kind="unknown", invalid=True)
    return info


def list_backups(paths):
    out = []
    for f in os.listdir(paths.backups):
        if f.endswith(".zip"):
            out.append(describe(os.path.join(paths.backups, f)))
    out.sort(key=lambda b: b.get("created_at") or b["modified"], reverse=True)
    return out


def verify_backup(zip_path, paths):
    """پشکنینی تەواوی باکئەپ: SHA-256 ی هەموو فایلەکان + integrity ی بنکەی داتا."""
    errors = []
    result = {"ok": False, "errors": errors}
    try:
        with zipfile.ZipFile(zip_path) as z:
            bad = z.testzip()
            if bad:
                errors.append(f"Corrupted entry: {bad}")
            names = set(z.namelist())
            if MANIFEST not in names:
                errors.append("manifest.json missing")
                return result
            m = json.loads(z.read(MANIFEST).decode("utf-8"))
            result["manifest"] = {k: m.get(k) for k in ("created_at", "kind", "schema_version", "app_version", "counts")}
            for rel, digest in m.get("files", {}).items():
                if rel not in names:
                    errors.append(f"Missing file: {rel}")
                    continue
                h = hashlib.sha256()
                with z.open(rel) as fh:
                    for chunk in iter(lambda: fh.read(1024 * 1024), b""):
                        h.update(chunk)
                if h.hexdigest() != digest:
                    errors.append(f"Checksum mismatch: {rel}")
            if "lab.db" in names:
                work = tempfile.mkdtemp(dir=paths.tmp)
                try:
                    p = z.extract("lab.db", work)
                    ok, msg, _ver, _c = _integrity(p)
                    if not ok:
                        errors.append(f"Database integrity: {msg}")
                finally:
                    shutil.rmtree(work, ignore_errors=True)
    except zipfile.BadZipFile:
        errors.append("Not a valid ZIP file")
    except Exception as e:  # noqa: BLE001
        errors.append(str(e))
    result["ok"] = not errors
    return result


def restore_backup(paths, zip_path, current_schema, username=None):
    """
    گەڕاندنەوەی باکئەپ. پێشتر باکئەپێکی pre_restore دروست دەکات بۆ ئەوەی
    ئەگەر هەڵەیەک ڕوویدا بتوانیت بگەڕێیتەوە.
    """
    v = verify_backup(zip_path, paths)
    if not v["ok"]:
        raise RuntimeError("Backup is not valid: " + "; ".join(v["errors"]))
    if (v.get("manifest") or {}).get("schema_version", 0) > current_schema:
        raise RuntimeError("This backup was created by a newer version of the program.")

    safety = create_backup(paths, kind="pre_restore", note="Automatic backup before restore", username=username)

    with _lock:
        work = tempfile.mkdtemp(dir=paths.tmp)
        try:
            with zipfile.ZipFile(zip_path) as z:
                z.extractall(work)
            # 1) بنکەی داتا — بە Backup API بۆ ئەوەی WAL بە دروستی مامەڵەی لەگەڵ بکرێت
            src = sqlite3.connect(os.path.join(work, "lab.db"))
            dst = sqlite3.connect(paths.db, timeout=60)
            try:
                src.backup(dst)
                dst.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            finally:
                src.close()
                dst.close()
            # 2) فۆڵدەرەکان — گۆڕینەوەی سەلامەت
            for folder in ("attachments", "branding"):
                live = getattr(paths, folder)
                new = os.path.join(work, folder)
                if not os.path.isdir(new):
                    os.makedirs(new, exist_ok=True)
                old = live + f"_old_{int(time.time())}"
                os.replace(live, old)
                try:
                    shutil.move(new, live)
                except Exception:
                    os.replace(old, live)
                    raise
                shutil.rmtree(old, ignore_errors=True)
        finally:
            shutil.rmtree(work, ignore_errors=True)
    dbm.migrate(paths.db)
    return {"restored": os.path.basename(zip_path), "safety_backup": safety["filename"]}


def last_backup_time(paths, kinds=None):
    best = None
    for b in list_backups(paths):
        if kinds and b.get("kind") not in kinds:
            continue
        t = b.get("created_at") or b["modified"]
        if best is None or t > best:
            best = t
    return best


def maybe_auto_backup(paths, kind="auto"):
    st = _settings(paths)
    if not st.get("backup_auto_enabled", True):
        return None
    hours = float(st.get("backup_interval_hours", 24) or 24)
    last = last_backup_time(paths)
    if last:
        age = (datetime.now() - datetime.fromisoformat(last)).total_seconds() / 3600
        if age < hours:
            return None
    return create_backup(paths, kind=kind, note="Automatic")


class Scheduler(threading.Thread):
    """هەر ٥ خولەک جارێک دەپشکنێت ئایا کاتی باکئەپی خۆکار هاتووە."""

    def __init__(self, paths, interval_sec=300):
        super().__init__(daemon=True, name="backup-scheduler")
        self.paths, self.interval = paths, interval_sec
        self.stop_event = threading.Event()
        self.last_error = None

    def run(self):
        while not self.stop_event.wait(self.interval):
            try:
                maybe_auto_backup(self.paths)
                self.last_error = None
            except Exception as e:  # noqa: BLE001
                self.last_error = str(e)
                with open(os.path.join(self.paths.logs, "backup_errors.log"), "a", encoding="utf-8") as f:
                    f.write(f"{dbm.now()} {e}\n")
