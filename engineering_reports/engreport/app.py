from __future__ import annotations

import argparse
import logging
import sys
import traceback
from logging.handlers import RotatingFileHandler

from . import APP_ID, APP_NAME_EN, ORG_NAME_EN, VERSION, paths


def _setup_logging():
    h = RotatingFileHandler(paths.logs_dir() / "app.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8")
    logging.basicConfig(level=logging.INFO, handlers=[h],
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="EngReport")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--selftest-out", default=None)
    ap.add_argument("--data", default=None)
    args = ap.parse_args(argv)

    if args.selftest:
        from .selftest import run
        return run(args.selftest_out)

    if args.data:
        paths.set_data_dir(args.data)
    _setup_logging()
    log = logging.getLogger("app")
    log.info("start v%s data=%s", VERSION, paths.data_dir())

    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(f"SID.{APP_ID}.{VERSION}")
        except Exception:
            pass

    from PySide6.QtCore import Qt
    from PySide6.QtGui import QFont
    from PySide6.QtWidgets import QApplication, QMessageBox

    app = QApplication(sys.argv[:1])
    app.setApplicationName(APP_NAME_EN)
    app.setOrganizationName(ORG_NAME_EN)
    app.setApplicationVersion(VERSION)
    app.setLayoutDirection(Qt.RightToLeft)
    app.setStyle("Fusion")
    from .qt_runtime import load_fonts
    load_fonts()
    from .ui import theme
    f = QFont(theme.FONT)
    f.setPointSizeF(10)
    app.setFont(f)
    app.setStyleSheet(theme.QSS)

    def excepthook(et, ev, tb):
        msg = "".join(traceback.format_exception(et, ev, tb))
        log.error("unhandled: %s", msg)
        try:
            QMessageBox.critical(None, "هەڵە", f"هەڵەیەکی چاوەڕواننەکراو ڕوویدا (داتاکانت پارێزراون):\n{ev}\n\n"
                                               f"وردەکاری لە: {paths.logs_dir() / 'app.log'}")
        except Exception:
            pass
    sys.excepthook = excepthook

    from .db import Database
    try:
        db = Database()
        if not db.integrity_ok():
            QMessageBox.warning(None, "بنکەی داتا", "پشکنینی بنکەی داتا کێشەی دۆزیەوە. تکایە لە باکئەپ بیگەڕێنەوە.")
    except Exception as e:
        log.exception("db open failed")
        QMessageBox.critical(None, "بنکەی داتا", f"بنکەی داتا ناکرێتەوە:\n{e}")
        return 2
    from .ui.main_window import MainWindow
    w = MainWindow(db)
    w.showMaximized()
    return app.exec()
