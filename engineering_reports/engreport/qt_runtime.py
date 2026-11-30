"""Qt bootstrap shared by the GUI, the exporters and the self-test."""
from __future__ import annotations

import os
import sys

from . import paths

_fonts_loaded = False


def load_fonts() -> list[str]:
    global _fonts_loaded
    from PySide6.QtGui import QFontDatabase
    fams = []
    if _fonts_loaded:
        return fams
    for f in sorted((paths.resource_dir() / "fonts").glob("*.ttf")):
        fid = QFontDatabase.addApplicationFont(str(f))
        if fid >= 0:
            fams += QFontDatabase.applicationFontFamilies(fid)
    _fonts_loaded = True
    return fams


def ensure_gui():
    """Make sure a Qt application exists (needed to paint charts / render PDF)."""
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance()
    if app is None:
        if sys.platform.startswith("linux") and not os.environ.get("DISPLAY") \
                and not os.environ.get("WAYLAND_DISPLAY"):
            os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        app = QApplication(sys.argv[:1])
    load_fonts()
    return app
