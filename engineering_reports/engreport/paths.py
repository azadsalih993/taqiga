"""Where user data lives.

Data is NEVER stored inside the program folder (which PyInstaller may unpack
to a temporary directory and which an update replaces).  Default location:

    %APPDATA%\\EngReportSystem          (Windows)
    ~/.local/share/EngReportSystem     (other systems)

Portable mode: put an empty file named ``portable.txt`` next to the EXE and
data is kept in ``EngReportData`` beside it (useful on a USB stick).
The environment variable ENGREPORT_DATA_DIR overrides everything (tests).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

from . import APP_ID


def app_dir() -> Path:
    """Folder of the executable (frozen) or of the source tree."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def resource_dir() -> Path:
    """Bundled read-only resources (fonts, icons)."""
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return Path(base) / "engreport" / "resources"
    return Path(__file__).resolve().parent / "resources"


_data_dir_override: Path | None = None


def set_data_dir(path: str | os.PathLike | None) -> None:
    global _data_dir_override
    _data_dir_override = Path(path) if path else None


def data_dir() -> Path:
    if _data_dir_override is not None:
        d = _data_dir_override
    elif os.environ.get("ENGREPORT_DATA_DIR"):
        d = Path(os.environ["ENGREPORT_DATA_DIR"])
    elif (app_dir() / "portable.txt").exists():
        d = app_dir() / "EngReportData"
    elif sys.platform == "win32":
        d = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming")) / APP_ID
    else:
        d = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / APP_ID
    d.mkdir(parents=True, exist_ok=True)
    return d


def db_path() -> Path:
    return data_dir() / "engreport.db"


def files_dir() -> Path:
    d = data_dir() / "files"
    d.mkdir(parents=True, exist_ok=True)
    return d


def backups_dir() -> Path:
    d = data_dir() / "backups"
    d.mkdir(parents=True, exist_ok=True)
    return d


def exports_dir() -> Path:
    docs = Path.home() / "Documents"
    base = docs if docs.exists() else Path.home()
    d = base / "Engineering Reports"
    try:
        d.mkdir(parents=True, exist_ok=True)
    except OSError:
        d = data_dir() / "exports"
        d.mkdir(parents=True, exist_ok=True)
    return d


def logs_dir() -> Path:
    d = data_dir() / "logs"
    d.mkdir(parents=True, exist_ok=True)
    return d
