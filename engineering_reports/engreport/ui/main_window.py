from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QGuiApplication, QKeySequence, QShortcut
from PySide6.QtWidgets import (QApplication, QDialog, QDialogButtonBox, QFileDialog, QHBoxLayout, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMessageBox, QPushButton,
                               QStackedWidget, QToolButton, QVBoxLayout, QWidget)

from .. import APP_NAME_EN, APP_NAME_KU, VERSION, backup, export_docx, export_pdf, labels, notifications, search
from ..db import Database, DuplicateError
from . import theme
from .admin import BackupPage, SettingsPage
from .analysis import ArchivePage, ComparePage, ProgressPage
from .attachments_page import AttachmentsPage, open_path
from .dashboard import DashboardPage
from .icons import app_icon, icon
from .projects import ProjectForm, ProjectsPage
from .reports import NewReportDialog, ReportEditor, ReportsPage
from .warnings_page import WarningDialog, WarningsPage
from .widgets import MonthField, error, info, muted

log = logging.getLogger(__name__)

NAV = [
    ("dashboard", "داشبۆرد", "dashboard"),
    ("projects", "پڕۆژەکان", "projects"),
    ("add_project", "زیادکردنی پڕۆژەی نوێ", "add_project"),
    ("reports", "ڕاپۆرتە مانگانەکان", "reports"),
    ("new_report", "ڕاپۆرتی مانگانەی نوێ", "new_report"),
    ("warnings", "ئاگادارکردنەوە و نووسراوەکان", "warning"),
    ("attachments", "وێنە و هاوپێچەکان", "photos"),
    ("progress", "چاودێری پێشکەوتن", "progress"),
    ("archive", "ئەرشیفی ڕاپۆرتەکان", "archive"),
    ("compare", "شیکاری بەراوردکاری", "compare"),
    ("settings", "ڕێکخستنەکان", "settings"),
    ("backup", "باکئەپ و گەڕاندنەوە", "backup"),
]


class SearchDialog(QDialog):
    def __init__(self, app, text: str):
        super().__init__(app)
        self.app = app
        self.setWindowTitle("گەڕانی گشتی — Global search")
        self.resize(720, 520)
        lay = QVBoxLayout(self)
        self.q = QLineEdit(text)
        self.q.setPlaceholderText("ناوی پڕۆژە، ژمارەی پڕۆژە/گرێبەست، ژمارەی ڕاپۆرت، مانگ، جێبەجێکار، وەبەرهێنەر، "
                                  "ژمارەی ئاگادارکردنەوە ...")
        self.q.textChanged.connect(self.run)
        lay.addWidget(self.q)
        self.list = QListWidget()
        self.list.itemActivated.connect(self.open)
        self.list.itemDoubleClicked.connect(self.open)
        lay.addWidget(self.list, 1)
        lay.addWidget(muted("دوو کرتە بۆ کردنەوە."))
        self.run()

    def run(self, *_):
        self.list.clear()
        kinds = {"project": ("پڕۆژە", "projects"), "report": ("ڕاپۆرت", "reports"), "warning": ("ئاگادارکردنەوە", "warning")}
        res = search.search(self.app.db, self.q.text())
        for r in res:
            k, ic = kinds[r["type"]]
            it = QListWidgetItem(icon(ic, "#2f6fdb"), f"[{k}]  {r['title']}\n{r['detail']}")
            it.setData(Qt.UserRole, (r["type"], r["id"]))
            self.list.addItem(it)
        if self.q.text().strip() and not res:
            self.list.addItem("هیچ ئەنجامێک نەدۆزرایەوە.")

    def open(self, it):
        d = it.data(Qt.UserRole)
        if not d:
            return
        self.accept()
        self.app.open_target(d)


class NotificationsDialog(QDialog):
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.setWindowTitle("سەنتەری ئاگادارییەکان — Notification Center")
        self.resize(760, 560)
        lay = QVBoxLayout(self)
        self.list = QListWidget()
        self.list.itemDoubleClicked.connect(self._open)
        lay.addWidget(self.list, 1)
        row = QHBoxLayout()
        for text, fn in (("کردنەوە", self._open), ("شاردنەوەی ئەم ئاگادارییە", self._dismiss)):
            b = QPushButton(text)
            b.clicked.connect(fn)
            row.addWidget(b)
        row.addStretch(1)
        close = QPushButton("داخستن")
        close.clicked.connect(self.accept)
        row.addWidget(close)
        lay.addLayout(row)
        self.fill()

    def fill(self):
        self.list.clear()
        colors = {"danger": theme.RED, "warning": "#b8860b", "info": theme.ACCENT}
        lvl = {"danger": "گرنگ", "warning": "ئاگاداری", "info": "زانیاری"}
        for n in notifications.compute(self.app.db):
            it = QListWidgetItem(icon("warning" if n["level"] == "danger" else "bell", colors[n["level"]]),
                                 f"[{lvl[n['level']]}]  {n['title']}\n{n['detail']}")
            it.setData(Qt.UserRole, n)
            self.list.addItem(it)
        if self.list.count() == 0:
            self.list.addItem("هیچ ئاگادارییەک نییە ✓")
        self.app.set_badge(self.list.count() if self.list.item(0).data(Qt.UserRole) else 0)

    def _open(self, *_):
        it = self.list.currentItem()
        n = it.data(Qt.UserRole) if it else None
        if n:
            self.accept()
            self.app.open_target(n["target"])

    def _dismiss(self):
        it = self.list.currentItem()
        n = it.data(Qt.UserRole) if it else None
        if n:
            self.app.db.dismiss(n["key"])
            self.fill()


class ExportDoneDialog(QMessageBox):
    def __init__(self, parent, path: Path, extra: str = ""):
        super().__init__(parent)
        self.setWindowTitle("هەناردەکردن")
        self.setIcon(QMessageBox.Information)
        self.setText(f"فایل دروستکرا ✓\n{path}" + (f"\n{extra}" if extra else ""))
        self.open_b = self.addButton("کردنەوەی فایل", QMessageBox.AcceptRole)
        self.folder_b = self.addButton("کردنەوەی فۆڵدەر", QMessageBox.ActionRole)
        self.addButton("داخستن", QMessageBox.RejectRole)


class MainWindow(QMainWindow):
    def __init__(self, db: Database | None = None):
        super().__init__()
        self.db = db or Database()
        self.setWindowTitle(f"{APP_NAME_KU} — {APP_NAME_EN}")
        self.setWindowIcon(app_icon())
        self.resize(1440, 900)
        self.setMinimumSize(QSize(1100, 680))
        self._build()
        self.goto("dashboard")
        QShortcut(QKeySequence("Ctrl+F"), self, activated=lambda: self.search_box.setFocus())
        QShortcut(QKeySequence("Ctrl+S"), self, activated=self._save_current)
        QShortcut(QKeySequence("Ctrl+N"), self, activated=lambda: self.new_report(None))

    # ---------------------------------------------------------------- layout
    def _build(self):
        root = QWidget()
        h = QHBoxLayout(root)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(0)
        side = QWidget()
        side.setObjectName("Sidebar")
        side.setFixedWidth(268)
        sv = QVBoxLayout(side)
        sv.setContentsMargins(8, 16, 8, 12)
        logo = QLabel()
        logo.setPixmap(app_icon().pixmap(48, 48))
        logo.setAlignment(Qt.AlignCenter)
        sv.addWidget(logo)
        t = QLabel("چاودێری پڕۆژە و ڕاپۆرتی مانگانە")
        t.setObjectName("AppTitle")
        t.setAlignment(Qt.AlignCenter)
        t.setWordWrap(True)
        sv.addWidget(t)
        s = QLabel(self.db.get_setting("org_name_ku"))
        s.setObjectName("AppSub")
        s.setAlignment(Qt.AlignCenter)
        s.setWordWrap(True)
        sv.addWidget(s)
        sv.addSpacing(10)
        self.nav = QListWidget()
        self.nav.setObjectName("Nav")
        self.nav.setIconSize(QSize(20, 20))
        for key, text, ic in NAV:
            it = QListWidgetItem(icon(ic, "#c9d3e3"), text)
            it.setData(Qt.UserRole, key)
            self.nav.addItem(it)
        self.nav.itemClicked.connect(self._nav_clicked)
        sv.addWidget(self.nav, 1)
        ver = QLabel(f"v{VERSION} — offline")
        ver.setObjectName("AppSub")
        ver.setAlignment(Qt.AlignCenter)
        sv.addWidget(ver)
        h.addWidget(side)

        main = QWidget()
        mv = QVBoxLayout(main)
        mv.setContentsMargins(0, 0, 0, 0)
        mv.setSpacing(0)
        top = QWidget()
        top.setObjectName("TopBar")
        tl = QHBoxLayout(top)
        tl.setContentsMargins(20, 10, 20, 10)
        self.page_title = QLabel()
        self.page_title.setObjectName("PageTitle")
        tl.addWidget(self.page_title)
        tl.addStretch(1)
        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("🔍  گەڕانی گشتی (Ctrl+F) ...")
        self.search_box.setMinimumWidth(320)
        self.search_box.returnPressed.connect(self._search)
        tl.addWidget(self.search_box)
        self.bell = QToolButton()
        self.bell.setIcon(icon("bell", theme.PRIMARY))
        self.bell.setIconSize(QSize(24, 24))
        self.bell.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.bell.setToolTip("سەنتەری ئاگادارییەکان")
        self.bell.clicked.connect(lambda: NotificationsDialog(self).exec())
        tl.addWidget(self.bell)
        mv.addWidget(top)
        self.stack = QStackedWidget()
        mv.addWidget(self.stack, 1)
        h.addWidget(main, 1)
        self.setCentralWidget(root)
        self.pages = {}
        for key, cls in (("dashboard", DashboardPage), ("projects", ProjectsPage), ("project_form", ProjectForm),
                         ("reports", ReportsPage), ("report_editor", ReportEditor), ("warnings", WarningsPage),
                         ("attachments", AttachmentsPage), ("progress", ProgressPage), ("archive", ArchivePage),
                         ("compare", ComparePage), ("settings", SettingsPage), ("backup", BackupPage)):
            w = cls(self)
            self.pages[key] = w
            self.stack.addWidget(w)
        self.statusBar().showMessage(f"شوێنی داتا: {self.db.path.parent}")

    # ------------------------------------------------------------ navigation
    def current_key(self):
        w = self.stack.currentWidget()
        for k, v in self.pages.items():
            if v is w:
                return k
        return None

    def _leave_ok(self) -> bool:
        w = self.stack.currentWidget()
        return w.can_leave() if hasattr(w, "can_leave") else True

    def _select_nav(self, key):
        self.nav.blockSignals(True)
        for i in range(self.nav.count()):
            if self.nav.item(i).data(Qt.UserRole) == key:
                self.nav.setCurrentRow(i)
        self.nav.blockSignals(False)

    def _nav_clicked(self, it):
        key = it.data(Qt.UserRole)
        if key == "add_project":
            self.open_project(None)
        elif key == "new_report":
            self.new_report(None)
        else:
            self.goto(key)

    def goto(self, key: str, **kw):
        if self.stack.currentWidget() is not self.pages[key] and not self._leave_ok():
            self._select_nav(self.current_key())
            return
        page = self.pages[key]
        self.stack.setCurrentWidget(page)
        self.page_title.setText(page.title)
        self._select_nav(key)
        QGuiApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            if key == "projects":
                page.refresh()
                if "status" in kw:
                    page.set_filter(kw["status"])
            elif key == "reports":
                page.refresh()
                if kw:
                    page.set_filter(kw.get("status", ""), kw.get("project_id"))
            elif key == "attachments":
                page.refresh(kw.get("project_id"), kw.get("report_id"))
            elif key == "progress":
                page.refresh(kw.get("project_id"))
            elif key == "archive":
                page.refresh(project_id=kw.get("project_id"))
            elif key == "compare":
                page.refresh(kw.get("report_id"), kw.get("project_id"))
            elif key not in ("project_form", "report_editor"):
                page.refresh()
        except Exception as e:  # keep the app usable, log the problem
            log.exception("refresh failed")
            error(self, "هەڵە", f"هەڵەیەک ڕوویدا: {e}")
        finally:
            QGuiApplication.restoreOverrideCursor()

    def open_project(self, pid):
        if not self._leave_ok():
            return
        page = self.pages["project_form"]
        page.load(pid)
        self.stack.setCurrentWidget(page)
        self.page_title.setText("پڕۆژەی نوێ — Add New Project" if not pid else "پرۆفایلی پڕۆژە — Project profile")
        self._select_nav("add_project" if not pid else "projects")

    def open_report(self, rid):
        if not self._leave_ok():
            return
        r = self.db.get_report(rid)
        if not r or r["deleted_at"]:
            error(self, "ڕاپۆرت", "ئەم ڕاپۆرتە بوونی نییە یان سڕاوەتەوە.")
            return
        page = self.pages["report_editor"]
        QGuiApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            page.load(rid)
        finally:
            QGuiApplication.restoreOverrideCursor()
        self.stack.setCurrentWidget(page)
        self.page_title.setText("ڕاپۆرتی مانگانە — Monthly Engineering Report")
        self._select_nav("reports")

    def new_report(self, pid):
        if not self._leave_ok():
            return
        if not self.db.list_projects():
            info(self, "ڕاپۆرتی نوێ", "سەرەتا پڕۆژەیەک تۆمار بکە (زیادکردنی پڕۆژەی نوێ).")
            self.open_project(None)
            return
        d = NewReportDialog(self, pid)
        if d.exec() and d.created_id:
            self.open_report(d.created_id)
            self.status("ڕاپۆرتی نوێ دروستکرا: " + self.db.get_report(d.created_id)["report_number"])
        else:
            self._select_nav(self.current_key())

    def duplicate_report(self, rid):
        src = self.db.get_report(rid)
        dlg = QDialog(self)
        dlg.setWindowTitle("کۆپیکردنی ڕاپۆرت بۆ مانگێکی نوێ")
        lay = QVBoxLayout(dlg)
        lay.addWidget(QLabel(f"سەرچاوە: {src['report_number']} — {labels.month_label(src['month'])}\n"
                             "ڕاپۆرتێکی نوێ بە ژمارەیەکی نوێ دروست دەکرێت؛ ڕاپۆرتی سەرچاوە دەستکاری ناکرێت."))
        from ..progress import add_months
        mf = MonthField(value=add_months(src["month"], 1))
        lay.addWidget(mf)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("دروستکردن")
        bb.button(QDialogButtonBox.Cancel).setText("پاشگەزبوونەوە")
        bb.accepted.connect(dlg.accept)
        bb.rejected.connect(dlg.reject)
        lay.addWidget(bb)
        if not dlg.exec():
            return
        try:
            new = self.db.duplicate_report(rid, mf.get())
        except (DuplicateError, ValueError) as e:
            error(self, "کۆپیکردن", str(e))
            return
        self.open_report(new)

    def open_target(self, target):
        if not target:
            return
        kind, tid = target
        if kind == "project":
            self.open_project(tid)
        elif kind == "report":
            self.open_report(tid)
        elif kind == "warning":
            WarningDialog(self, wid=tid).exec()
            if self.current_key() == "warnings":
                self.pages["warnings"].refresh()
        elif kind == "new_report":
            self.new_report(tid)
        elif kind == "progress":
            self.goto("progress", project_id=tid)

    # ----------------------------------------------------------------- export
    def _ask_path(self, default: Path, filt: str) -> Path | None:
        f, _ = QFileDialog.getSaveFileName(self, "پاشەکەوتکردنی فایل", str(default), filt)
        return Path(f) if f else None

    def busy(self, on: bool):
        if on:
            QGuiApplication.setOverrideCursor(Qt.WaitCursor)
            QApplication.processEvents()
        else:
            QGuiApplication.restoreOverrideCursor()

    def _done(self, path: Path, extra: str = ""):
        d = ExportDoneDialog(self, path, extra)
        d.exec()
        if d.clickedButton() is d.open_b:
            open_path(path)
        elif d.clickedButton() is d.folder_b:
            open_path(path.parent)

    def export_report(self, rid: int, mode: str = "complete"):
        path = self._ask_path(export_docx.default_filename(self.db, rid, mode), "Word (*.docx)")
        if not path:
            return
        if path.suffix.lower() != ".docx":
            path = path.with_suffix(".docx")
        self.busy(True)
        try:
            export_docx.build_report(self.db, rid, path, mode)
            export_pdf.word_update_and_convert(path)  # refresh TOC page numbers if MS Word exists
        except PermissionError:
            self.busy(False)
            error(self, "هەناردەکردن", "فایلەکە کراوەیە لە Word یان ڕێگەپێنەدراوە. دایبخە و دووبارە هەوڵ بدەرەوە.")
            return
        except Exception as e:
            self.busy(False)
            log.exception("export failed")
            error(self, "هەناردەکردن", f"هەناردەکردن سەرکەوتوو نەبوو: {e}")
            return
        self.busy(False)
        extra = ""
        att_dir = path.parent / f"{path.stem}_attachments"
        if att_dir.exists():
            extra = f"هاوپێچە زیادەکان لە: {att_dir}"
        self._done(path, extra)

    def export_pdf(self, rid: int):
        r = self.db.get_report(rid)
        p = self.db.get_project(r["project_id"])
        default = export_docx.default_filename(self.db, rid, "complete").with_suffix(".pdf")
        path = self._ask_path(default, "PDF (*.pdf)")
        if not path:
            return
        self.busy(True)
        try:
            docx = path.with_suffix(".docx")
            export_docx.build_report(self.db, rid, docx, "complete")
            out, method = export_pdf.convert(docx, path, f"{r['report_number']} — {p['name']} — {r['month']}",
                                             self.db.get_setting("org_name_en"), self.db.get_setting("report_font"))
        except Exception as e:
            self.busy(False)
            log.exception("pdf failed")
            error(self, "PDF", f"دروستکردنی PDF سەرکەوتوو نەبوو: {e}")
            return
        self.busy(False)
        self._done(out, f"ڕێگا: {method} — فایلی Word یش لە هەمان شوێن هەڵگیرا.")

    def export_history(self, pid: int, rid_a=None, rid_b=None, pdf: bool = False):
        path = self._ask_path(export_docx.default_history_filename(self.db, pid).with_suffix(".pdf" if pdf else ".docx"),
                              "PDF (*.pdf)" if pdf else "Word (*.docx)")
        if not path:
            return
        self.busy(True)
        try:
            docx = path.with_suffix(".docx")
            export_docx.build_history(self.db, pid, docx, rid_a, rid_b)
            out, extra = docx, ""
            if pdf:
                out, method = export_pdf.convert(docx, path, self.db.get_project(pid)["name"],
                                                 self.db.get_setting("org_name_en"), self.db.get_setting("report_font"))
                extra = f"ڕێگا: {method}"
            else:
                export_pdf.word_update_and_convert(docx)
        except Exception as e:
            self.busy(False)
            log.exception("history export failed")
            error(self, "هەناردەکردن", f"هەناردەکردن سەرکەوتوو نەبوو: {e}")
            return
        self.busy(False)
        self._done(out, extra)

    # ------------------------------------------------------------------ misc
    def _search(self):
        SearchDialog(self, self.search_box.text()).exec()

    def _save_current(self):
        w = self.stack.currentWidget()
        if hasattr(w, "save"):
            w.save()

    def status(self, msg: str):
        self.statusBar().showMessage(msg, 6000)

    def set_badge(self, n: int):
        self.bell.setText(f" {n}" if n else "")
        self.bell.setStyleSheet(f"color:{theme.RED}; font-weight:bold;" if n else "")

    def restore_backup(self, path) -> Path:
        new_db, safety = backup.restore_backup(Database, self.db, path)
        self.db = new_db
        old = self.centralWidget()
        self._build()
        old.deleteLater()
        self.goto("backup")
        return safety

    def closeEvent(self, e):
        w = self.stack.currentWidget()
        if hasattr(w, "can_leave") and not w.can_leave():
            e.ignore()
            return
        self.busy(True)
        try:
            backup.auto_backup(self.db)
        except Exception:
            log.exception("auto backup failed")
        finally:
            self.busy(False)
        self.db.close()
        super().closeEvent(e)
