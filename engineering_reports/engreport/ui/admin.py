from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QFileDialog, QFontComboBox, QLabel, QLineEdit, QScrollArea,
                               QSpinBox, QVBoxLayout, QWidget)

from .. import APP_NAME_EN, VERSION
from .. import attachments as am
from .. import backup, numbering, paths
from ..db import DuplicateError
from .attachments_page import open_path
from .dashboard import Page
from .widgets import (ask, button, card, confirm_typed, error, fill_table, form, h2, hbox, info, muted,
                      readonly_table)

TABLE_KU = {"projects": "پڕۆژە", "reports": "ڕاپۆرت", "warnings": "ئاگادارکردنەوە", "attachments": "هاوپێچ",
            "milestones": "قۆناغ"}


class SettingsPage(Page):
    title = "ڕێکخستنەکان — Settings"

    def __init__(self, app):
        super().__init__(app)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        outer.addWidget(sc)
        body = QWidget()
        sc.setWidget(body)
        lay = QVBoxLayout(body)
        lay.setContentsMargins(20, 16, 20, 20)
        lay.setSpacing(12)
        self.f = {}

        def line(key, ltr=False):
            w = QLineEdit()
            if ltr:
                w.setLayoutDirection(Qt.LeftToRight)
            self.f[key] = w
            return w

        c, l = card()
        l.addWidget(h2("دامەزراوە و واژووەکان"))
        fm = form()
        fm.addRow("ناوی دامەزراوە (کوردی)", line("org_name_ku"))
        fm.addRow("ناوی دامەزراوە (English)", line("org_name_en", True))
        fm.addRow("دەسەڵاتی سەرەوە (سەرەی بەرگ)", line("org_parent_ku"))
        self.logo = QLineEdit()
        self.logo.setReadOnly(True)
        fm.addRow("لۆگۆی دامەزراوە (بۆ بەرگی ڕاپۆرت)", hbox(self.logo, button("هەڵبژاردن", "photos", "", self._logo),
                                                          button("لابردن", "trash", "", lambda: self.logo.clear())))
        fm.addRow("ناوی ئەندازیار (بنەڕەت)", line("engineer_name"))
        fm.addRow("پلەی ئەندازیار", line("engineer_title"))
        fm.addRow("ناوی سەرپەرشتیار (پێداچوونەوە)", line("supervisor_name"))
        fm.addRow("پلەی سەرپەرشتیار", line("supervisor_title"))
        fm.addRow("پلەی پەسەندکەر", line("approver_title"))
        l.addLayout(fm)
        lay.addWidget(c)

        c, l = card()
        l.addWidget(h2("ژمارەکردنی ڕاپۆرت"))
        fm = form()
        fm.addRow("پێشگر (Prefix)", line("report_prefix", True))
        self.digits = QSpinBox()
        self.digits.setRange(2, 6)
        fm.addRow("ژمارەی ڕەقەمەکان", self.digits)
        self.pin = QLineEdit()
        self.pin.setEchoMode(QLineEdit.Password)
        self.pin.setPlaceholderText("بەتاڵ = بێ کۆد")
        fm.addRow("کۆدی ڕێگەپێدان بۆ گۆڕینی دەستی ژمارە (PIN)", self.pin)
        self.next_lbl = muted("")
        fm.addRow("ژمارەی داهاتوو", self.next_lbl)
        l.addLayout(fm)
        lay.addWidget(c)

        c, l = card()
        l.addWidget(h2("ڕاپۆرتی Word و وێنەکان"))
        fm = form()
        self.font = QFontComboBox()
        fm.addRow("فۆنتی ڕاپۆرت (پێویستە لەسەر کۆمپیوتەرەکە هەبێت و کوردی پشتگیری بکات)", self.font)
        self.font_size = QSpinBox()
        self.font_size.setRange(9, 16)
        fm.addRow("قەبارەی فۆنت", self.font_size)
        self.img_px = QSpinBox()
        self.img_px.setRange(800, 6000)
        self.img_px.setSingleStep(200)
        fm.addRow("زۆرترین درێژی وێنە لە Word (پیکسڵ)", self.img_px)
        self.img_q = QSpinBox()
        self.img_q.setRange(70, 100)
        fm.addRow("کوالیتی JPEG", self.img_q)
        self.pdf_pages = QSpinBox()
        self.pdf_pages.setRange(1, 100)
        fm.addRow("زۆرترین پەڕەی PDF لە پاشکۆ", self.pdf_pages)
        l.addLayout(fm)
        lay.addWidget(c)

        c, l = card()
        l.addWidget(h2("هەڵسەنگاندنی پێشکەوتن و ئاگادارییەکان"))
        fm = form()
        self.minor = QSpinBox()
        self.minor.setRange(1, 50)
        self.serious = QSpinBox()
        self.serious.setRange(2, 80)
        fm.addRow("زەرد (دواکەوتنی کەم) کاتێک جیاوازی زیاترە لە −%", self.minor)
        fm.addRow("سوور (دواکەوتنی جددی) کاتێک جیاوازی زیاترە لە −%", self.serious)
        self.deadline_days = QSpinBox()
        self.deadline_days.setRange(1, 365)
        fm.addRow("ئاگادارکردنەوە پێش کۆتایی گرێبەست (ڕۆژ)", self.deadline_days)
        self.due_day = QSpinBox()
        self.due_day.setRange(1, 28)
        fm.addRow("ڕۆژی کۆتایی نووسینی ڕاپۆرتی مانگی پێشوو", self.due_day)
        l.addLayout(fm)
        lay.addWidget(c)

        lay.addLayout(hbox(button("پاشەکەوتکردنی ڕێکخستنەکان", "save", "Primary", self.save),
                           button("گەڕاندنەوەی ئاگادارییە شاردراوەکان", "bell", "", self._undismiss)))

        c, l = card()
        l.addWidget(h2("سەبەتەی سڕاوەکان (Recycle bin)"))
        l.addWidget(muted("هیچ تۆمارێک ڕاستەوخۆ ناسڕدرێتەوە. لێرە دەتوانیت بیگەڕێنیتەوە، یان بە یەکجاری بیسڕیتەوە "
                          "(دوای دڵنیاکردنەوە). ژمارەی ڕاپۆرتە سڕاوەکان هەرگیز دووبارە نادرێنەوە."))
        self.trash = readonly_table(["جۆر", "تۆمار", "بەرواری سڕینەوە"])
        self.trash.setMinimumHeight(200)
        l.addWidget(self.trash)
        l.addLayout(hbox(button("گەڕاندنەوە", "restore", "", self._restore), None,
                         button("سڕینەوەی یەکجاری", "trash", "Danger", self._purge), stretch_end=False))
        lay.addWidget(c)

        c, l = card()
        l.addWidget(h2("دەربارە"))
        self.about = muted("")
        self.about.setTextInteractionFlags(Qt.TextSelectableByMouse)
        l.addWidget(self.about)
        l.addLayout(hbox(button("کردنەوەی فۆڵدەری داتا", "open", "", lambda: open_path(paths.data_dir())),
                         button("فۆڵدەری ڕاپۆرتە هەناردەکراوەکان", "open", "", lambda: open_path(paths.exports_dir()))))
        lay.addWidget(c)
        lay.addStretch(1)

    def _logo(self):
        f, _ = QFileDialog.getOpenFileName(self, "لۆگۆ", "", "وێنە (*.png *.jpg *.jpeg *.bmp)")
        if f:
            dest = paths.data_dir() / ("logo" + Path(f).suffix.lower())
            dest.write_bytes(Path(f).read_bytes())
            self.logo.setText(str(dest))

    def refresh(self):
        s = self.db.all_settings()
        for k, w in self.f.items():
            w.setText(s.get(k, ""))
        self.logo.setText(s.get("logo_path", ""))
        self.digits.setValue(int(s.get("report_digits") or 3))
        self.pin.setText(s.get("override_pin", ""))
        self.font.setCurrentText(s.get("report_font") or "Arial")
        self.font_size.setValue(int(float(s.get("report_font_size") or 12)))
        self.img_px.setValue(int(s.get("image_max_px") or 2400))
        self.img_q.setValue(int(s.get("image_quality") or 92))
        self.pdf_pages.setValue(int(s.get("pdf_pages_in_appendix") or 10))
        self.minor.setValue(int(float(s.get("minor_delay_threshold") or 5)))
        self.serious.setValue(int(float(s.get("serious_delay_threshold") or 10)))
        self.deadline_days.setValue(int(s.get("deadline_warning_days") or 30))
        self.due_day.setValue(int(s.get("report_due_day") or 10))
        self.next_lbl.setText(numbering.preview_next(self.db, datetime.now().year))
        self._trash()
        self.about.setText(f"{APP_NAME_EN} — v{VERSION}\nشوێنی داتا: {paths.data_dir()}\n"
                           f"بنکەی داتا: {paths.db_path()}\nڕاپۆرتە هەناردەکراوەکان: {paths.exports_dir()}")

    def _trash(self):
        rows, ids = [], []
        for t in self.db.trash():
            rows.append([TABLE_KU.get(t["table"], t["table"]), t["title"], t["deleted_at"]])
            ids.append(f"{t['table']}:{t['id']}")
        fill_table(self.trash, rows, ids)

    def save(self):
        if self.serious.value() <= self.minor.value():
            error(self, "ڕێکخستنەکان", "سنووری سوور دەبێت گەورەتر بێت لە سنووری زەرد.")
            return
        for k, w in self.f.items():
            self.db.set_setting(k, w.text().strip())
        if not self.f["report_prefix"].text().strip():
            self.db.set_setting("report_prefix", "REP")
        vals = {"logo_path": self.logo.text(), "report_digits": self.digits.value(), "override_pin": self.pin.text(),
                "report_font": self.font.currentText(), "report_font_size": self.font_size.value(),
                "image_max_px": self.img_px.value(), "image_quality": self.img_q.value(),
                "pdf_pages_in_appendix": self.pdf_pages.value(), "minor_delay_threshold": self.minor.value(),
                "serious_delay_threshold": self.serious.value(), "deadline_warning_days": self.deadline_days.value(),
                "report_due_day": self.due_day.value()}
        for k, v in vals.items():
            self.db.set_setting(k, v)
        self.refresh()
        self.app.status("ڕێکخستنەکان پاشەکەوت کران ✓")

    def _undismiss(self):
        self.db.undismiss_all()
        self.app.status("هەموو ئاگادارییەکان دووبارە پیشان دەدرێنەوە")

    def _sel(self):
        r = self.trash.currentRow()
        if r < 0:
            info(self, "سەبەتە", "تۆمارێک هەڵبژێرە.")
            return None
        t, i = self.trash.item(r, 0).data(Qt.UserRole).split(":")
        return t, int(i)

    def _restore(self):
        s = self._sel()
        if not s:
            return
        try:
            self.db.restore(*s)
        except DuplicateError as e:
            error(self, "گەڕاندنەوە", str(e))
            return
        self._trash()
        self.app.status("تۆمار گەڕێندرایەوە ✓")

    def _purge(self):
        s = self._sel()
        if not s:
            return
        if not confirm_typed(self, "سڕینەوەی یەکجاری",
                             "ئەم تۆمارە و هەموو فایل و زانیارییە پەیوەندیدارەکانی بە یەکجاری دەسڕدرێنەوە و "
                             "ناگەڕێنەوە (تەنها لە باکئەپ)."):
            return
        backup.create_backup(self.db, paths.backups_dir(), tag="before-purge")
        files = self.db.purge(*s)
        am.remove_stored_files(files)
        self._trash()
        self.app.status("بە یەکجاری سڕایەوە (باکئەپێکی پێشوەختە دروستکرا)")


class BackupPage(Page):
    title = "باکئەپ و گەڕاندنەوە — Backup & Restore"

    def __init__(self, app):
        super().__init__(app)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 20)
        lay.setSpacing(12)
        c, l = card()
        l.addWidget(h2("دروستکردنی باکئەپ"))
        l.addWidget(muted("باکئەپ فایلێکی ZIP ـە کە هەموو پڕۆژە، ڕاپۆرت، ئاگادارکردنەوە، وێنە و هاوپێچەکانی تێدایە. "
                          "باشترە کۆپییەک لەسەر فلاش یان دیسکی دەرەکی هەڵبگریت."))
        self.folder = QLineEdit()
        self.folder.setReadOnly(True)
        l.addLayout(hbox(QLabel("فۆڵدەری باکئەپ:"), self.folder, button("گۆڕین", "open", "", self._choose),
                         button("کردنەوە", "open", "", lambda: open_path(backup.default_backup_dir(self.db)))))
        self.auto = QCheckBox("باکئەپی خۆکاری ڕۆژانە (لە کاتی داخستنی بەرنامە)")
        self.keep = QSpinBox()
        self.keep.setRange(3, 365)
        self.auto.toggled.connect(lambda v: self.db.set_setting("auto_backup", "1" if v else "0"))
        self.keep.valueChanged.connect(lambda v: self.db.set_setting("auto_backup_keep", v))
        l.addLayout(hbox(self.auto, QLabel("ژمارەی باکئەپە خۆکارییە هەڵگیراوەکان:"), self.keep))
        l.addLayout(hbox(button("باکئەپی ئێستا", "backup", "Primary", self._backup),
                         button("باکئەپ لە شوێنێکی تر (فلاش ...)", "save", "", self._backup_to)))
        lay.addWidget(c)
        c, l = card()
        l.addWidget(h2("باکئەپە هەبووەکان"))
        self.table = readonly_table(["فایل", "بەروار", "قەبارە", "شوێن"])
        l.addWidget(self.table, 1)
        l.addLayout(hbox(button("گەڕاندنەوە لەم باکئەپە", "restore", "Danger", self._restore_sel),
                         button("گەڕاندنەوە لە فایلێکی تر ...", "open", "Danger", self._restore_file),
                         button("پشکنینی باکئەپ", "check", "", self._verify)))
        lay.addWidget(c, 1)

    def refresh(self):
        self.folder.setText(str(backup.default_backup_dir(self.db)))
        self.auto.blockSignals(True)
        self.auto.setChecked(self.db.get_setting("auto_backup") == "1")
        self.auto.blockSignals(False)
        self.keep.blockSignals(True)
        self.keep.setValue(int(self.db.get_setting("auto_backup_keep") or 15))
        self.keep.blockSignals(False)
        rows, ids = [], []
        for p in backup.list_backups(self.db):
            st = p.stat()
            rows.append([p.name, datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M"),
                         f"{st.st_size / 1048576:.1f} MB", str(p.parent)])
            ids.append(str(p))
        fill_table(self.table, rows, ids)

    def _choose(self):
        d = QFileDialog.getExistingDirectory(self, "فۆڵدەری باکئەپ", self.folder.text())
        if d:
            self.db.set_setting("backup_dir", d)
            self.refresh()

    def _backup(self, dest=None):
        self.app.busy(True)
        try:
            p = backup.create_backup(self.db, dest)
        except Exception as e:
            self.app.busy(False)
            error(self, "باکئەپ", f"باکئەپ سەرکەوتوو نەبوو: {e}")
            return
        self.app.busy(False)
        self.refresh()
        info(self, "باکئەپ", f"باکئەپ دروستکرا ✓\n{p}")

    def _backup_to(self):
        d = QFileDialog.getExistingDirectory(self, "شوێنی باکئەپ")
        if d:
            self._backup(d)

    def _selected(self):
        r = self.table.currentRow()
        if r < 0:
            info(self, "باکئەپ", "باکئەپێک هەڵبژێرە.")
            return None
        return self.table.item(r, 0).data(Qt.UserRole)

    def _verify(self):
        p = self._selected()
        if not p:
            return
        try:
            m = backup.verify_backup(p)
        except Exception as e:
            error(self, "پشکنین", str(e))
            return
        c = m.get("counts", {})
        info(self, "پشکنین", f"باکئەپ دروستە ✓\nبەروار: {m.get('created', '?')}\nپڕۆژە: {c.get('projects', '?')} — "
                             f"ڕاپۆرت: {c.get('reports', '?')} — هاوپێچ: {c.get('attachments', '?')}")

    def _restore_sel(self):
        p = self._selected()
        if p:
            self._restore(p)

    def _restore_file(self):
        f, _ = QFileDialog.getOpenFileName(self, "فایلی باکئەپ", "", "Backup (*.zip)")
        if f:
            self._restore(f)

    def _restore(self, path):
        try:
            m = backup.verify_backup(path)
        except Exception as e:
            error(self, "گەڕاندنەوە", str(e))
            return
        c = m.get("counts", {})
        if not ask(self, "گەڕاندنەوە", f"هەموو داتای ئێستا دەگۆڕدرێت بە داتای ئەم باکئەپە:\n{Path(path).name}\n"
                                      f"({c.get('projects', '?')} پڕۆژە، {c.get('reports', '?')} ڕاپۆرت)\n\n"
                                      "پێش گەڕاندنەوە باکئەپێکی پاراستن لە داتای ئێستا دروست دەکرێت.\nبەردەوام دەبیت؟",
                   danger=True):
            return
        if not confirm_typed(self, "گەڕاندنەوە", "دڵنیای؟", "گەڕاندنەوە"):
            return
        self.app.busy(True)
        try:
            safety = self.app.restore_backup(path)
        except Exception as e:
            self.app.busy(False)
            error(self, "گەڕاندنەوە", f"گەڕاندنەوە سەرکەوتوو نەبوو: {e}")
            return
        self.app.busy(False)
        info(self, "گەڕاندنەوە", f"داتا گەڕێندرایەوە ✓\nباکئەپی پاراستنی داتای پێشوو:\n{safety}")


