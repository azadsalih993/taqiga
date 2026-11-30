import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture()
def data_dir(tmp_path, monkeypatch):
    from engreport import paths
    d = tmp_path / "data"
    paths.set_data_dir(d)
    monkeypatch.setattr(paths, "exports_dir", lambda: tmp_path / "exports")
    (tmp_path / "exports").mkdir()
    yield d
    paths.set_data_dir(None)


@pytest.fixture()
def db(data_dir):
    from engreport.db import Database
    d = Database()
    yield d
    try:
        d.close()
    except Exception:
        pass


@pytest.fixture()
def qapp():
    from engreport.qt_runtime import ensure_gui
    return ensure_gui()


@pytest.fixture()
def sample(db, tmp_path, qapp):
    from engreport import sample as s
    return s.build(db, tmp_path / "work")
