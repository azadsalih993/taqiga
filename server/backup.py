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
  * هاش لە کاتی نووسیندا (هیچ جیاوازییەک لە نێوان فایل و manifest دا نابێت)
  * بەراوردی SHA-256 ی هاوپێچەکان لەگەڵ ئەوەی لە کاتی بارکردن تۆمارکراوە ← دۆزینەوەی
    تێکچوونی فایل (bit-rot، ڤایرۆسی ransomware). ئەگەر کێشە هەبوو باکئەپە کۆنەکان ناسڕدرێنەوە.
  * پشکنینی خولی باکئەپە هەڵگیراوەکان (backup rot)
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
from datetime import datetime, timedelta

from .config import APP_VERSION
from . import db as dbm

_lock = threading.Lock()
MANIFEST = "manifest.json"
# لە کاتی گەڕاندنەوەدا هیچ نووسینێک قبوڵ ناکرێت (بۆ ئەوەی هیچ داتایەک لە نێوان دوو بارەکەدا ون نەبێت)
RESTORING = threading.Event()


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


# فایلە پەستێنراوەکان دووبارە ناپەستێنرێن (خێراتر، هەمان قەبارە)
_STORED_EXT = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".pdf", ".zip", ".docx", ".xlsx", ".xlsm", ".mp4", ".mov", ".heic", ".7z", ".rar"}


def _folder_size(path):
    total = 0
    for root, _d, files in os.walk(path):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return total


def estimate_size(paths):
    db = sum(os.path.getsize(p) for p in (paths.db, paths.db + "-wal") if os.path.exists(p))
    return db + _folder_size(paths.attachments) + _folder_size(paths.branding)


def free_space(path):
    try:
        return shutil.disk_usage(path).free
    except OSError:
        return None


def check_space(paths):
    """پێش باکئەپ: ئایا شوێنی بەتاڵ بەشە؟ (پڕبوونی دیسک دەتوانێت بنکەی داتاش تێکبدات)"""
    need = int(estimate_size(paths) * 1.1) + 50 * 1024 * 1024
    for folder in {paths.tmp, paths.backups}:
        free = free_space(folder)
        if free is not None and free < need:
            raise RuntimeError(f"low_disk_space: {folder} needs ~{need // (1024 * 1024)} MB, free {free // (1024 * 1024)} MB")


def _add_hashed(z, full, rel, compress):
    """فایل دەخاتە ناو ZIP و لە هەمان کاتدا SHA-256 حیساب دەکات ← هاشی manifest
    هەمیشە هی ئەو بایتانەیە کە بە ڕاستی نووسراون (تەنانەت ئەگەر فایلەکە لە کاتی باکئەپدا بگۆڕێت)."""
    h = hashlib.sha256()
    zi = zipfile.ZipInfo.from_file(full, rel)
    zi.compress_type = compress
    with open(full, "rb") as src, z.open(zi, "w", force_zip64=True) as dst:
        for chunk in iter(lambda: src.read(1 << 20), b""):
            h.update(chunk)
            dst.write(chunk)
    return h.hexdigest()


def _attachment_anomalies(snap_db, files):
    """بەراوردی هاشی هاوپێچەکان لەگەڵ ئەوەی لە بنکەی داتادا لە کاتی بارکردن تۆمارکراوە.
    هاوپێچەکان هەرگیز دەستکاری ناکرێن، کەواتە هەر جیاوازییەک = تێکچوون یان دەستکاری (ransomware)."""
    con = sqlite3.connect(snap_db)
    recs = []
    try:
        for tbl in ("attachments", "case_files"):
            try:
                recs += con.execute(f"SELECT stored_path, sha256 FROM {tbl}").fetchall()
            except sqlite3.Error:
                pass
    finally:
        con.close()
    modified, missing = [], []
    for stored, digest in recs:
        rel = "attachments/" + (stored or "").replace("\\", "/")
        if rel not in files:
            missing.append(stored)
        elif digest and files[rel] != digest:
            modified.append(stored)
    return modified, missing


def _alert_file(paths):
    return os.path.join(paths.logs, "integrity_alert.json")


def _accepted_file(paths):
    return os.path.join(paths.logs, "integrity_accepted.json")


def accepted_anomalies(paths):
    """ئەو فایلانەی بەکارهێنەر بە ئاگاداری قبوڵی کردووە کە گۆڕاون/ونبوون (بۆ ئەوەی
    پاراستنی باکئەپە کۆنەکان بۆ هەمیشە دیسک پڕ نەکات). کێشەی نوێ هەر ئاگادار دەکاتەوە."""
    try:
        with open(_accepted_file(paths), encoding="utf-8") as f:
            d = json.load(f)
        return set(d.get("files", []))
    except (OSError, ValueError):
        return set()


def accept_alert(paths, username=None):
    alert = integrity_alert(paths)
    if not alert:
        return 0
    files = accepted_anomalies(paths) | set(alert.get("modified", [])) | set(alert.get("missing", []))
    with open(_accepted_file(paths), "w", encoding="utf-8") as f:
        json.dump({"files": sorted(files), "by": username, "at": dbm.now()}, f, ensure_ascii=False)
    os.remove(_alert_file(paths))
    return len(files)


def integrity_alert(paths):
    try:
        with open(_alert_file(paths), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _set_alert(paths, name, warnings):
    try:
        if warnings:
            with open(_alert_file(paths), "w", encoding="utf-8") as f:
                json.dump({"at": dbm.now(), "backup": name, **warnings}, f, ensure_ascii=False)
            with open(os.path.join(paths.logs, "backup_errors.log"), "a", encoding="utf-8") as f:
                f.write(f"{dbm.now()} ATTACHMENT INTEGRITY: modified={len(warnings.get('modified', []))} "
                        f"missing={len(warnings.get('missing', []))} (old backups are protected from deletion)\n")
        elif os.path.exists(_alert_file(paths)):
            os.remove(_alert_file(paths))
    except OSError:
        pass


def create_backup(paths, kind="manual", note="", username=None):
    """باکئەپ دروست دەکات و زانیارییەکانی دەگەڕێنێتەوە."""
    check_space(paths)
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

            sources = []
            # کلیلی نهێنی (بۆ ئەوەی کۆدی QR ی ڕاپۆرتەکان دوای گەڕاندنەوە لە کۆمپیوتەری نوێ هەر دروست بن)
            key_file = os.path.join(paths.root, ".secret_key")
            if os.path.exists(key_file):
                sources.append((key_file, "secret_key"))
            for folder in ("attachments", "branding"):
                base = getattr(paths, folder)
                for root, _dirs, fnames in os.walk(base):
                    for fn in sorted(fnames):
                        full = os.path.join(root, fn)
                        sources.append((full, folder + "/" + os.path.relpath(full, base).replace(os.sep, "/")))

            tmp_zip = os.path.join(work, name)
            files = {}
            with zipfile.ZipFile(tmp_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
                files["lab.db"] = _add_hashed(z, snap, "lab.db", zipfile.ZIP_DEFLATED)
                for full, rel in sources:
                    if not os.path.isfile(full):  # لە کاتی باکئەپدا سڕاوەتەوە
                        continue
                    stored = os.path.splitext(rel)[1].lower() in _STORED_EXT
                    files[rel] = _add_hashed(z, full, rel, zipfile.ZIP_STORED if stored else zipfile.ZIP_DEFLATED)
                modified, missing = _attachment_anomalies(snap, files)
                accepted = accepted_anomalies(paths)
                modified = [x for x in modified if x not in accepted]
                missing = [x for x in missing if x not in accepted]
                warnings = {}
                if modified:
                    warnings["modified"] = modified[:500]
                if missing:
                    warnings["missing"] = missing[:500]
                manifest = {
                    "app": "ConstructionLab",
                    "app_version": APP_VERSION,
                    "schema_version": schema,
                    "created_at": dbm.now(),
                    "kind": kind,
                    "note": note or "",
                    "created_by": username,
                    "counts": counts,
                    "warnings": warnings,
                    "files": files,
                }
                # manifest کۆتایی دەنووسرێت (دوای ئەوەی هەموو هاشەکان زانراون)
                z.writestr(MANIFEST, json.dumps(manifest, ensure_ascii=False, indent=2))
            # پشکنینی فایلی دروستکراو پێش جێگیرکردن
            v = verify_backup(tmp_zip, paths)
            if not v["ok"]:
                raise RuntimeError("Backup verification failed: " + "; ".join(v["errors"]))
            shutil.move(tmp_zip, final_path)
        finally:
            shutil.rmtree(work, ignore_errors=True)

        record_verify(paths, name, {"ok": True, "errors": []})
        _set_alert(paths, name, warnings)
        info = describe(final_path)
        info["warnings"] = warnings
        # ئەگەر فایلی تێکچوو یان ونبوو هەبێت: باکئەپە کۆنەکان (کە وەشانی دروستیان تێدایە) ناسڕدرێنەوە
        info["mirrored"] = _mirror(paths, final_path, prune=not warnings)
        if not warnings:
            _retention(paths)
        return info


def _mirror(paths, zip_path, prune=True):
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
            if prune:
                _prune_dir(t, st)
        except Exception as e:  # noqa: BLE001 — هەڵەی شوێنی دەرەکی نابێت باکئەپی سەرەکی بوەستێنێت
            results.append({"dir": t, "ok": False, "error": str(e)})
    _save_mirror_status(paths, os.path.basename(zip_path), results)
    return results


def _mirror_status_file(paths):
    return os.path.join(paths.logs, "mirror_status.json")


def _save_mirror_status(paths, name, results):
    """دۆخی دوایین کۆپیکردن بۆ شوێنی دووەم — تا ئەگەر فلاش/هارد لابرابوو بەکارهێنەر ئاگادار بکرێتەوە."""
    try:
        st = {"at": dbm.now(), "file": name, "results": results}
        with open(_mirror_status_file(paths), "w", encoding="utf-8") as f:
            json.dump(st, f, ensure_ascii=False)
        bad = [r for r in results if not r["ok"]]
        if bad:
            with open(os.path.join(paths.logs, "backup_errors.log"), "a", encoding="utf-8") as f:
                for r in bad:
                    f.write(f"{dbm.now()} mirror failed: {r['dir']}: {r.get('error')}\n")
    except OSError:
        pass


def mirror_status(paths):
    try:
        with open(_mirror_status_file(paths), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _file_dt(fname):
    try:
        return datetime.strptime(fname[7:22], "%Y%m%d_%H%M%S")
    except ValueError:
        return None


def _gfs_keep(files, keep_recent, now=None):
    """
    ڕاگرتنی پلەبەندی (Grandfather-Father-Son) — بۆ ئەوەی مێژووی کۆن نەفەوتێت
    تەنانەت ئەگەر بەرنامەکە ڕۆژانە چەند جار بکرێتەوە و دابخرێت:
      * نوێترین keep_recent باکئەپ
      * یەک باکئەپ بۆ هەر ڕۆژێک لە ١٤ ڕۆژی ڕابردوو
      * یەک بۆ هەر هەفتەیەک لە ٨ هەفتەی ڕابردوو
      * یەک بۆ هەر مانگێک لە ١٢ مانگی ڕابردوو
    files: نوێترین لە پێشەوە.
    """
    now = now or datetime.now()
    keep = set(files[:keep_recent]) if keep_recent > 0 else set(files)
    seen = set()
    for f in files:
        dt = _file_dt(f)
        if not dt:
            keep.add(f)
            continue
        age = (now - dt).days
        if age <= 14:
            b = ("d", dt.date())
        elif age <= 56:
            b = ("w", dt.isocalendar()[:2])
        elif age <= 365:
            b = ("m", (dt.year, dt.month))
        else:
            continue
        if b not in seen:  # یەکەمی هەر بەشێک = نوێترینی ئەو ڕۆژ/هەفتە/مانگە
            seen.add(b)
            keep.add(f)
    return keep


def _prune_dir(folder, st):
    keep_auto = int(st.get("backup_keep_auto", 30) or 0)
    keep_manual = int(st.get("backup_keep_manual", 0) or 0)
    try:
        files = sorted((f for f in os.listdir(folder) if f.startswith("backup_") and f.endswith(".zip")), reverse=True)
    except OSError:
        return
    groups = {"auto": [], "manual": [], "other": []}
    for f in files:
        if "_auto" in f or "_startup" in f or "_shutdown" in f or "_cloud" in f:
            groups["auto"].append(f)
        elif "_manual" in f:
            groups["manual"].append(f)
        else:
            groups["other"].append(f)
    to_delete = []
    if keep_auto > 0:
        keep = _gfs_keep(groups["auto"], keep_auto)
        to_delete += [f for f in groups["auto"] if f not in keep]
    if keep_manual > 0:
        to_delete += groups["manual"][keep_manual:]
    # pre_restore / pre_upgrade / pre_delete / imported: کۆتا ٢٠ + هەموو ئەوانەی ٩٠ ڕۆژی ڕابردوو
    for f in groups["other"][20:]:
        dt = _file_dt(f)
        if dt and (datetime.now() - dt).days > 90:
            to_delete.append(f)
    # سێرڤەری بچووک (بۆ نموونە PythonAnywhere ی 512MB): تەنها N باکئەپی نوێ لەسەر سێرڤەر دەهێڵرێتەوە؛
    # مێژووی تەواو لەسەر کۆمپیوتەری خۆتە (کۆپیی خۆکار).
    cap = int(os.environ.get("LAB_MAX_SERVER_BACKUPS") or 0)
    if cap > 0:
        remaining = [f for f in files if f not in to_delete]
        to_delete += remaining[cap:]
    for f in to_delete:
        try:
            os.remove(os.path.join(folder, f))
        except OSError:
            pass


def _retention(paths):
    _prune_dir(paths.backups, _settings(paths))
    _purge_hold(paths.backups)


_describe_cache = {}


def describe(zip_path):
    st = os.stat(zip_path)
    ck = (zip_path, st.st_size, st.st_mtime)
    if ck in _describe_cache:
        return dict(_describe_cache[ck])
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
            warnings={k: len(v) for k, v in (m.get("warnings") or {}).items()},
        )
    except Exception:  # noqa: BLE001
        info.update(kind="unknown", invalid=True)
    if len(_describe_cache) > 2000:
        _describe_cache.clear()
    _describe_cache[ck] = dict(info)
    return info


def list_backups(paths):
    out = []
    vs = verify_status(paths).get("files", {})
    for f in os.listdir(paths.backups):
        full = os.path.join(paths.backups, f)
        if f.endswith(".zip") and os.path.isfile(full):
            b = describe(full)
            if "_cloud" in f and not b.get("invalid"):
                b["kind"] = "cloud"
            b["verified"] = vs.get(f)
            out.append(b)
    out.sort(key=lambda b: b.get("created_at") or b["modified"], reverse=True)
    return out


# ------------------------------------------------------------------ پشکنینی خولی باکئەپەکان
def _verify_file(paths):
    return os.path.join(paths.logs, "verify_status.json")


def verify_status(paths):
    try:
        with open(_verify_file(paths), encoding="utf-8") as f:
            d = json.load(f)
            return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def record_verify(paths, name, result):
    d = verify_status(paths)
    files = d.setdefault("files", {})
    files[name] = {"at": dbm.now(), "ok": bool(result.get("ok")), "errors": (result.get("errors") or [])[:5]}
    # فایلە نەماوەکان لادەبرێن
    try:
        existing = set(os.listdir(paths.backups))
        for k in list(files):
            if k not in existing:
                files.pop(k, None)
    except OSError:
        pass
    try:
        tmp = _verify_file(paths) + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
        os.replace(tmp, _verify_file(paths))
    except OSError:
        pass
    if not result.get("ok"):
        try:
            with open(os.path.join(paths.logs, "backup_errors.log"), "a", encoding="utf-8") as f:
                f.write(f"{dbm.now()} BACKUP DAMAGED: {name}: {'; '.join(result.get('errors') or [])}\n")
        except OSError:
            pass


def maybe_verify_one(paths, every_hours=24):
    """ڕۆژانە یەک باکئەپ (ئەوەی لە هەموو کەمتر پشکنراوە) دووبارە دەپشکنرێت —
    بۆ ئەوەی ئەگەر دیسک فایلێکی باکئەپی تێکدا، پێش ئەوەی پێویستمان پێی بێت بزانین."""
    d = verify_status(paths)
    last = d.get("last_run")
    if last:
        try:
            age = (datetime.now() - datetime.fromisoformat(last)).total_seconds() / 3600
            if 0 <= age < every_hours:
                return None
        except ValueError:
            pass
    items = list_backups(paths)
    if not items:
        return None
    pick = sorted(items, key=lambda b: (b.get("verified") or {}).get("at") or "")[0]
    res = verify_backup(os.path.join(paths.backups, pick["filename"]), paths)
    record_verify(paths, pick["filename"], res)
    d = verify_status(paths)
    d["last_run"] = dbm.now()
    try:
        with open(_verify_file(paths), "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
    except OSError:
        pass
    return {"file": pick["filename"], **res}


# ------------------------------------------------------------------ سڕینەوەی باکئەپ (بە ماوەی ڕاگرتن)
HOLD_DIR = "_deleted"
HOLD_DAYS = 7


def soft_delete(paths, name):
    """باکئەپی سڕاو ڕاستەوخۆ نافەوتێت: ٧ ڕۆژ لە فۆڵدەری _deleted دەمێنێتەوە."""
    hold = os.path.join(paths.backups, HOLD_DIR)
    os.makedirs(hold, exist_ok=True)
    dest = os.path.join(hold, name)
    os.replace(os.path.join(paths.backups, name), dest)
    os.utime(dest, None)  # ماوەی ڕاگرتن لە کاتی سڕینەوە دەست پێدەکات


def _purge_hold(folder):
    hold = os.path.join(folder, HOLD_DIR)
    if not os.path.isdir(hold):
        return
    cutoff = time.time() - HOLD_DAYS * 86400
    for f in os.listdir(hold):
        p = os.path.join(hold, f)
        try:
            if os.path.getmtime(p) < cutoff:
                os.remove(p)
        except OSError:
            pass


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

    # لە ئێستاوە هیچ نووسینێک وەرناگیرێت ← باکئەپی پاراستن دوایین دۆخی ڕاستەقینە دەگرێت
    RESTORING.set()
    try:
        safety = create_backup(paths, kind="pre_restore", note="Automatic backup before restore", username=username)
        _restore_files(paths, zip_path)
    finally:
        RESTORING.clear()
    dbm.migrate(paths.db)
    return {"restored": os.path.basename(zip_path), "safety_backup": safety["filename"]}


def _restore_files(paths, zip_path):
    with _lock:
        work = tempfile.mkdtemp(dir=paths.tmp)
        swapped = []  # (live, old) بۆ گەڕاندنەوە ئەگەر شتێک تێکچوو
        try:
            with zipfile.ZipFile(zip_path) as z:
                # تەنها ئەو فایلانەی لە manifest دا ناونووسکراون (هیچ فایلێکی زیادە/نەناسراو نایەتە ناوەوە)
                listed = set(json.loads(z.read(MANIFEST).decode("utf-8")).get("files", {}))
                for zi in z.infolist():
                    if zi.filename in listed and not zi.is_dir():
                        z.extract(zi, work)
            # 1) فۆڵدەرەکان پێش بنکەی داتا — گۆڕینەوەی سەلامەت کە دەتوانرێت بگەڕێندرێتەوە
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
                swapped.append((live, old))
            # 2) بنکەی داتا — بە Backup API بۆ ئەوەی WAL بە دروستی مامەڵەی لەگەڵ بکرێت
            src = sqlite3.connect(os.path.join(work, "lab.db"))
            dst = sqlite3.connect(paths.db, timeout=60)
            try:
                src.backup(dst)
                dst.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            finally:
                src.close()
                dst.close()
        except Exception:
            # فۆڵدەرەکان دەگەڕێنرێنەوە بۆ دۆخی پێشوو ← داتا و فایلەکان هەمیشە یەکگرتوو دەمێننەوە
            for live, old in reversed(swapped):
                try:
                    shutil.rmtree(live, ignore_errors=True)
                    os.replace(old, live)
                except OSError:
                    pass
            raise
        else:
            for _live, old in swapped:
                shutil.rmtree(old, ignore_errors=True)
            key = os.path.join(work, "secret_key")
            if os.path.exists(key):
                shutil.copy2(key, os.path.join(paths.root, ".secret_key"))
        finally:
            shutil.rmtree(work, ignore_errors=True)


def _future_limit():
    return (datetime.now() + timedelta(hours=1)).replace(microsecond=0).isoformat(sep=" ")


def last_backup_time(paths, kinds=None):
    """کاتی دوایین باکئەپ. باکئەپی «داهاتوو» (کاتژمێری هەڵە) حیساب ناکرێت، ئەگەرنا
    باکئەپی خۆکار تا ئەو بەروارە ڕادەوەستا."""
    best, limit = None, _future_limit()
    for b in list_backups(paths):
        if kinds and b.get("kind") not in kinds:
            continue
        t = b.get("created_at") or b["modified"]
        if t > limit:
            continue
        if best is None or t > best:
            best = t
    return best


def clock_problem(paths):
    """ئایا باکئەپێک هەیە کە بەرواری لە داهاتوودایە؟ ← کاتژمێری کۆمپیوتەر هەڵەیە."""
    limit = _future_limit()
    return any((b.get("created_at") or b["modified"]) > limit for b in list_backups(paths))


def changed_since(paths, ts):
    """ئایا لە دوای کاتی ts هیچ گۆڕانکارییەک لە داتادا کراوە؟ (بەپێی تۆماری چالاکییەکان)"""
    if not ts:
        return True
    con = dbm.connect(paths.db)
    try:
        q = [("SELECT COUNT(*) FROM audit_log WHERE created_at > ? AND action NOT IN ('login','logout') AND COALESCE(entity,'') != 'backup'"),
             "SELECT COUNT(*) FROM reports WHERE COALESCE(updated_at, created_at) > ?",
             "SELECT COUNT(*) FROM attachments WHERE created_at > ?",
             "SELECT COUNT(*) FROM case_events WHERE created_at > ?"]
        return any(con.execute(x, (ts,)).fetchone()[0] for x in q)
    finally:
        con.close()


def shutdown_backup(paths):
    """باکئەپی کاتی داخستن — تەنها ئەگەر لە دوای دوایین باکئەپ شتێک گۆڕابێت."""
    if not changed_since(paths, last_backup_time(paths)):
        return None
    return create_backup(paths, kind="shutdown", note="Automatic on exit")


def maybe_auto_backup(paths, kind="auto"):
    st = _settings(paths)
    if not st.get("backup_auto_enabled", True):
        return None
    hours = max(1.0, float(st.get("backup_interval_hours", 24) or 24))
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
                maybe_verify_one(self.paths)
                from . import cloudsync
                cloudsync.maybe_pull(self.paths)
                self.last_error = None
            except Exception as e:  # noqa: BLE001
                self.last_error = str(e)
                with open(os.path.join(self.paths.logs, "backup_errors.log"), "a", encoding="utf-8") as f:
                    f.write(f"{dbm.now()} {e}\n")
