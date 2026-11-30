"""Backup & restore.

A backup is a single ZIP containing a consistent copy of the SQLite database
(made with SQLite's online backup API) and every stored attachment, plus a
``manifest.json``.  Restoring always makes a safety backup of the current
data first, verifies the archive, and only then replaces the data.
"""
from __future__ import annotations

import json
import shutil
import sqlite3
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

from . import VERSION, paths


def default_backup_dir(db) -> Path:
    custom = (db.get_setting("backup_dir") or "").strip()
    if custom:
        p = Path(custom)
        try:
            p.mkdir(parents=True, exist_ok=True)
            return p
        except OSError:
            pass
    return paths.backups_dir()


def create_backup(db, dest_dir: str | Path | None = None, tag: str = "manual") -> Path:
    dest_dir = Path(dest_dir) if dest_dir else default_backup_dir(db)
    dest_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    target = dest_dir / f"EngReport-backup-{stamp}-{tag}.zip"
    n = 1
    while target.exists():
        target = dest_dir / f"EngReport-backup-{stamp}-{tag}-{n}.zip"
        n += 1
    with tempfile.TemporaryDirectory() as td:
        snap = Path(td) / "engreport.db"
        with db.lock:
            dst = sqlite3.connect(str(snap))
            db.conn.backup(dst)
            dst.close()
        counts = {
            "projects": db.q1("SELECT COUNT(*) c FROM projects WHERE deleted_at IS NULL")["c"],
            "reports": db.q1("SELECT COUNT(*) c FROM reports WHERE deleted_at IS NULL")["c"],
            "attachments": db.q1("SELECT COUNT(*) c FROM attachments")["c"],
        }
        tmp_zip = target.with_suffix(".part")
        with zipfile.ZipFile(tmp_zip, "w", zipfile.ZIP_DEFLATED) as z:
            z.write(snap, "engreport.db")
            files = paths.files_dir()
            for f in files.rglob("*"):
                if f.is_file():
                    z.write(f, "files/" + f.relative_to(files).as_posix(), compress_type=zipfile.ZIP_STORED
                            if f.suffix.lower() in (".jpg", ".jpeg", ".png", ".pdf", ".zip", ".docx")
                            else zipfile.ZIP_DEFLATED)
            z.writestr("manifest.json", json.dumps({
                "app": "EngReportSystem", "version": VERSION,
                "created": datetime.now().isoformat(timespec="seconds"), "counts": counts,
            }, ensure_ascii=False, indent=2))
        tmp_zip.replace(target)
    return target


def verify_backup(path: str | Path) -> dict:
    path = Path(path)
    with zipfile.ZipFile(path) as z:
        names = set(z.namelist())
        if "engreport.db" not in names:
            raise ValueError("ئەم فایلە باکئەپی ئەم بەرنامەیە نییە (engreport.db نییە)")
        bad = z.testzip()
        if bad:
            raise ValueError(f"فایلی باکئەپ تێکچووە: {bad}")
        manifest = json.loads(z.read("manifest.json")) if "manifest.json" in names else {}
        with tempfile.TemporaryDirectory() as td:
            z.extract("engreport.db", td)
            c = sqlite3.connect(str(Path(td) / "engreport.db"))
            try:
                ok = c.execute("PRAGMA integrity_check").fetchone()[0]
                if ok != "ok":
                    raise ValueError("بنکەی داتای ناو باکئەپ تێکچووە")
                c.execute("SELECT COUNT(*) FROM projects").fetchone()
            finally:
                c.close()
    return manifest


def restore_backup(db_factory, current_db, path: str | Path):
    """Replace current data with the backup.  Returns (new_db, safety_backup_path)."""
    path = Path(path)
    verify_backup(path)
    safety = create_backup(current_db, paths.backups_dir(), tag="before-restore")
    current_db.close()
    data = paths.data_dir()
    with tempfile.TemporaryDirectory(dir=data) as td:
        td = Path(td)
        with zipfile.ZipFile(path) as z:
            z.extractall(td)
        for suffix in ("", "-wal", "-shm"):
            p = Path(str(paths.db_path()) + suffix)
            if p.exists():
                p.unlink()
        shutil.move(str(td / "engreport.db"), str(paths.db_path()))
        files = paths.files_dir()
        old = data / "files.old"
        if old.exists():
            shutil.rmtree(old, ignore_errors=True)
        files.rename(old)
        if (td / "files").exists():
            shutil.move(str(td / "files"), str(files))
        else:
            files.mkdir()
        shutil.rmtree(old, ignore_errors=True)
    thumbs = data / "thumbs"
    shutil.rmtree(thumbs, ignore_errors=True)
    return db_factory(), safety


def list_backups(db) -> list[Path]:
    seen, out = set(), []
    for d in (default_backup_dir(db), paths.backups_dir()):
        for f in sorted(d.glob("EngReport-backup-*.zip"), reverse=True):
            if f.resolve() not in seen:
                seen.add(f.resolve())
                out.append(f)
    out.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return out


def auto_backup(db) -> Path | None:
    """Once per day (called on exit).  Keeps the newest N automatic backups."""
    if db.get_setting("auto_backup") != "1":
        return None
    d = default_backup_dir(db)
    today = datetime.now().strftime("%Y%m%d")
    if list(d.glob(f"EngReport-backup-{today}-*-auto*.zip")):
        return None
    p = create_backup(db, d, tag="auto")
    try:
        keep = int(db.get_setting("auto_backup_keep") or 15)
    except ValueError:
        keep = 15
    autos = sorted(d.glob("EngReport-backup-*-auto*.zip"), key=lambda x: x.stat().st_mtime, reverse=True)
    for old in autos[keep:]:
        try:
            old.unlink()
        except OSError:
            pass
    return p
