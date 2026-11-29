"""
کۆپیکردنی باکئەپ لە سێرڤەری هەوری (ئینتەرنێت) بۆ کۆمپیوتەری خۆت.

لەسەر سێرڤەری هەوری:  «کلیلی هاوکاتکردن» دروست دەکرێت (تەنها یەک جار پیشان دەدرێت؛ تەنها هاشەکەی هەڵدەگیرێت).
لەسەر کۆمپیوتەری خۆت: ناونیشانی سێرڤەر + کلیلەکە دادەنرێت؛ بەرنامەکە بە خۆکاری نوێترین باکئەپ دادەگرێت،
SHA-256 و دروستی تەواوی دەپشکنێت، و لە فۆڵدەری باکئەپی ئەم کۆمپیوتەرە هەڵیدەگرێت (backup_..._cloud.zip).
بەم شێوەیە ئەگەر سێرڤەرەکە نەما (یان ئەکاونتەکە داخرا) هەموو داتاکانت لە کۆمپیوتەرەکەت هەیە.
"""
import hashlib
import json
import os
import re
import secrets
import shutil
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime

from . import backup as bk
from . import db as dbm

KEY_FILE = "sync_key.json"        # لەسەر سێرڤەر (هاشی کلیل)
CONF_FILE = "cloud_sync.json"     # لەسەر کۆمپیوتەر (ناونیشان + کلیل + دۆخ)


# ------------------------------------------------------------------ لای سێرڤەر
def _key_path(paths):
    return os.path.join(paths.root, KEY_FILE)


def new_sync_key(paths):
    key = "lab_" + secrets.token_urlsafe(32)
    with open(_key_path(paths), "w", encoding="utf-8") as f:
        json.dump({"sha256": hashlib.sha256(key.encode()).hexdigest(), "created_at": dbm.now()}, f)
    return key


def revoke_sync_key(paths):
    try:
        os.remove(_key_path(paths))
    except OSError:
        pass


def sync_key_info(paths):
    try:
        with open(_key_path(paths), encoding="utf-8") as f:
            d = json.load(f)
        return {"exists": True, "created_at": d.get("created_at")}
    except (OSError, ValueError):
        return {"exists": False}


def check_sync_key(paths, key):
    try:
        with open(_key_path(paths), encoding="utf-8") as f:
            want = json.load(f).get("sha256")
    except (OSError, ValueError):
        return False
    import hmac
    return bool(key) and bool(want) and hmac.compare_digest(hashlib.sha256(key.encode()).hexdigest(), want)


def latest_for_pull(paths, max_age_hours=6):
    """نوێترین باکئەپ بۆ ناردن؛ ئەگەر کۆنتر بێت لە max_age_hours، نوێیەک دروست دەکرێت."""
    last = bk.last_backup_time(paths)
    fresh = False
    if last:
        age = (datetime.now() - datetime.fromisoformat(last)).total_seconds() / 3600
        fresh = 0 <= age < max_age_hours
    if not fresh:
        bk.create_backup(paths, kind="auto", note="For computer copy")
    items = [b for b in bk.list_backups(paths) if not b.get("invalid")]
    return items[0] if items else None


# ------------------------------------------------------------------ لای کۆمپیوتەر
def _conf_path(paths):
    return os.path.join(paths.root, CONF_FILE)


def get_conf(paths):
    try:
        with open(_conf_path(paths), encoding="utf-8") as f:
            d = json.load(f)
            return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def save_conf(paths, d):
    tmp = _conf_path(paths) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)
    os.replace(tmp, _conf_path(paths))


def public_conf(paths):
    d = get_conf(paths)
    out = {k: d.get(k) for k in ("url", "interval_hours", "last_pull", "last_ok", "last_error", "last_file", "last_size")}
    out["has_key"] = bool(d.get("key"))
    out["enabled"] = bool(d.get("url") and d.get("key"))
    return out


def normalize_url(u):
    u = (u or "").strip()
    if not u:
        return ""
    if not re.match(r"^https?://", u):
        u = "https://" + u
    return u.rstrip("/") + "/"


def pull(paths, timeout=120):
    """نوێترین باکئەپی سێرڤەر دادەگرێت، دەیپشکنێت و لێرە هەڵیدەگرێت."""
    d = get_conf(paths)
    url, key = d.get("url"), d.get("key")
    if not (url and key):
        raise RuntimeError("not_configured")
    req = urllib.request.Request(url + "api/backup/remote/latest", headers={"X-Sync-Key": key, "User-Agent": "ConstructionLab-Sync"})
    tmp = os.path.join(paths.tmp, "cloud_" + uuid.uuid4().hex + ".zip")
    result = {"ok": False}
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            name = r.headers.get("X-Backup-Name") or ""
            want = (r.headers.get("X-Backup-Sha256") or "").lower()
            h = hashlib.sha256()
            with open(tmp, "wb") as f:
                for chunk in iter(lambda: r.read(1 << 20), b""):
                    h.update(chunk)
                    f.write(chunk)
        if want and h.hexdigest() != want:
            raise RuntimeError("checksum mismatch while downloading")
        v = bk.verify_backup(tmp, paths)
        if not v["ok"]:
            raise RuntimeError("downloaded backup is damaged: " + "; ".join(v["errors"][:3]))
        m = re.match(r"^backup_(\d{8}_\d{6})", name)
        stamp = m.group(1) if m else datetime.now().strftime("%Y%m%d_%H%M%S")
        local = f"backup_{stamp}_cloud.zip"
        dest = os.path.join(paths.backups, local)
        if os.path.exists(dest):
            os.remove(tmp)
            result = {"ok": True, "file": local, "skipped": True}
        else:
            shutil.move(tmp, dest)
            bk.record_verify(paths, local, {"ok": True, "errors": []})
            try:
                bk._retention(paths)
            except Exception:  # noqa: BLE001 — کۆپییەکە هەڵگیراوە؛ ڕێکخستنی کۆنەکان دواتر دەکرێت
                pass
            result = {"ok": True, "file": local, "size": os.path.getsize(dest)}
    except urllib.error.HTTPError as e:
        result = {"ok": False, "error": "unauthorized" if e.code in (401, 403) else f"HTTP {e.code}"}
    except Exception as e:  # noqa: BLE001
        result = {"ok": False, "error": str(e)[:300]}
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass
    d = get_conf(paths)
    d["last_pull"] = dbm.now()
    d["last_ok"] = result["ok"]
    d["last_error"] = None if result["ok"] else result.get("error")
    if result["ok"]:
        d["last_file"] = result.get("file")
        d["last_success"] = dbm.now()
        if result.get("size"):
            d["last_size"] = result["size"]
    save_conf(paths, d)
    if not result["ok"]:
        try:
            with open(os.path.join(paths.logs, "backup_errors.log"), "a", encoding="utf-8") as f:
                f.write(f"{dbm.now()} CLOUD COPY FAILED: {result.get('error')}\n")
        except OSError:
            pass
    return result


def maybe_pull(paths):
    d = get_conf(paths)
    if not (d.get("url") and d.get("key")):
        return None
    hours = max(1.0, float(d.get("interval_hours") or 6))
    last = d.get("last_pull")
    if last:
        try:
            age = (datetime.now() - datetime.fromisoformat(last)).total_seconds() / 3600
            # دوای شکست زووتر هەوڵ دەدرێتەوە (١ کاتژمێر)
            if 0 <= age < (hours if d.get("last_ok") else min(hours, 1.0)):
                return None
        except ValueError:
            pass
    return pull(paths)
