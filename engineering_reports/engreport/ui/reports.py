from __future__ import annotations

from datetime import date

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QGridLayout, QInputDialog,
                               QLabel, QLineEdit, QMenu, QRadioButton, QScrollArea, QTabWidget, QVBoxLayout,
                               QWidget)

from .. import labels, numbering
from .. import progress as pg
from ..charts import ChartWidget
from ..db import DuplicateError
from ..sections import (CHOICES, COMPLETED_COLS, DELAY_COLS, FINAL_FIELDS, ONGOING_COLS, PLAN_COLS,
                        QUALITY_FIELDS, REC_FIELDS, SUMMARY_FIELDS)
from .attachments_page import AttachmentPanel
from .dashboard import Page
from .icons import icon
from .widgets import (DateField, LongText, MonthField, NumField, RowTable, ask, button, card, choice_combo,
                      colored_item, combo_get, combo_set, error, fill_table, form, h2, hbox, info, muted,
                      readonly_table, selected_id, status_chip)


def check_pin(parent, db) -> bool:
    pin = (db.get_setting("override_pin") or "").strip()
    if not pin:
        return True
    val, ok = QInputDialog.getText(parent, "ڕێگەپێدان", "کۆدی ڕێگەپێدان (PIN) بۆ گۆڕینی دەستی ژمارەی ڕاپۆرت:",
                                   QLineEdit.Password)
    if ok and val == pin:
        return True
    if ok:
        error(parent, "ڕێگەپێدان", "کۆدەکە هەڵەیە.")
    return False


class ReportsPage(Page):
    title = "ڕاپۆرتە مانگانەکان — Monthly Reports"

    def __init__(self, app):
        super().__init__(app)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 20)
        self.search = QLineEdit()
        self.search.setPlaceholderText("گەڕان: ژمارەی ڕاپۆرت، پڕۆژە، مانگ (2026-03)، ئەندازیار، جێبەجێکار ...")
        self.search.textChanged.connect(self.refresh)
        self.project = QComboBox()
        self.project.currentIndexChanged.connect(self.refresh)
        self.status = QComboBox()
        self.status.addItem("هەموو دۆخەکان", "")
        for k, v in labels.REPORT_STATUS.items():
            self.status.addItem(v, k)
        self.status.currentIndexChanged.connect(self.refresh)
        self.m_from = QLineEdit()
        self.m_from.setPlaceholderText("لە مانگ YYYY-MM")
        self.m_to = QLineEdit()
        self.m_to.setPlaceholderText("بۆ مانگ YYYY-MM")
        for w in (self.m_from, self.m_to):
            w.setMaximumWidth(130)
            w.textChanged.connect(self.refresh)
        lay.addLayout(hbox(self.search, self.project, self.status, self.m_from, self.m_to, None,
                           button("ڕاپۆرتی نوێ", "new_report", "Primary", lambda: app.new_report(None)),
                           stretch_end=False))
        self.table = readonly_table(["ژمارەی ڕاپۆرت", "پڕۆژە", "مانگ", "بەرواری ڕاپۆرت", "ئەندازیار", "پلان",
                                     "کرداری", "هەڵسەنگاندن", "دۆخی ڕاپۆرت", "دوایین گۆڕانکاری"])
        self.table.doubleClicked.connect(lambda *_: self._open())
        lay.addWidget(self.table, 1)
        exp = button("هەناردەکردن بۆ Word", "word", "", None)
        m = QMenu(exp)
        m.addAction("١. ڕاپۆرتی مانگانەی تەواو", lambda: self._export("complete"))
        m.addAction("٢. ڕاپۆرت لەگەڵ هەموو وێنە و پاشکۆکان", lambda: self._export("full"))
        m.addAction("٣. مێژووی مانگانە و بەراوردی پێشکەوتنی پڕۆژە", self._history)
        exp.setMenu(m)
        lay.addLayout(hbox(button("کردنەوە / دەستکاری", "edit", "", self._open), exp,
                           button("PDF", "pdf", "", self._pdf),
                           button("کۆپیکردن بۆ مانگی داهاتوو", "copy", "", self._dup), None,
                           button("سڕینەوە", "trash", "Danger", self._delete), stretch_end=False))

    def set_filter(self, status: str = "", project_id=None):
        combo_set(self.status, status)
        if project_id:
            combo_set(self.project, project_id)

    def refresh(self, *_):
        cur = self.project.currentData()
        self.project.blockSignals(True)
        self.project.clear()
        self.project.addItem("هەموو پڕۆژەکان", None)
        for p in self.db.list_projects():
            self.project.addItem(p["name"], p["id"])
        if cur:
            combo_set(self.project, cur)
        self.project.blockSignals(False)
        rows, ids = [], []
        reps = self.db.list_reports(self.project.currentData(), text=self.search.text().strip(),
                                    month_from=self.m_from.text().strip(), month_to=self.m_to.text().strip() or "",
                                    status=self.status.currentData() or "")
        for r in reps:
            pr = pg.compute_for_report(self.db, r["id"])
            rows.append([r["report_number"], r["project_name"], labels.month_label(r["month"], False),
                         r["report_date"], r["engineer"], labels.fmt_pct(pr.planned, 1), labels.fmt_pct(pr.actual, 1),
                         colored_item(pg.STATUS_SHORT[pr.status], pr.color, True, True),
                         labels.REPORT_STATUS.get(r["status"], r["status"]), r["updated_at"]])
            ids.append(r["id"])
        fill_table(self.table, rows, ids)

    def _rid(self):
        rid = selected_id(self.table)
        if rid is None:
            info(self, "ڕاپۆرت", "تکایە سەرەتا ڕاپۆرتێک هەڵبژێرە.")
        return rid

    def _open(self):
        rid = self._rid()
        if rid:
            self.app.open_report(rid)

    def _export(self, mode):
        rid = self._rid()
        if rid:
            self.app.export_report(rid, mode)

    def _pdf(self):
        rid = self._rid()
        if rid:
            self.app.export_pdf(rid)

    def _history(self):
        rid = self._rid()
        if rid:
            self.app.export_history(self.db.get_report(rid)["project_id"])

    def _dup(self):
        rid = self._rid()
        if rid:
            self.app.duplicate_report(rid)

    def _delete(self):
        rid = self._rid()
        if not rid:
            return
        r = self.db.get_report(rid)
        if ask(self, "سڕینەوەی ڕاپۆرت", f"ڕاپۆرتی {r['report_number']} ({r['month']}) بگوازرێتەوە بۆ سەبەتەی "
                                         "سڕاوەکان؟\nژمارەکەی هەرگیز دووبارە بەکارنایەتەوە و دەتوانرێت بگەڕێندرێتەوە.",
               danger=True):
            self.db.soft_delete("reports", rid)
            self.refresh()


class NewReportDialog(QDialog):
    def __init__(self, app, project_id: int | None = None):
        super().__init__(app)
        self.app, self.db = app, app.db
        self.setWindowTitle("ڕاپۆرتی مانگانەی نوێ — New Monthly Report")
        self.setMinimumWidth(560)
        lay = QVBoxLayout(self)
        f = form()
        self.project = QComboBox()
        for p in self.db.list_projects():
            if p["status"] in ("cancelled",):
                continue
            self.project.addItem(f"{p['code']} — {p['name']}", p["id"])
        if project_id:
            combo_set(self.project, project_id)
        self.month = MonthField()
        today = date.today()
        self.month.set(pg.add_months(today.strftime("%Y-%m"), -1 if today.day <= 15 else 0))
        self.blank = QRadioButton("ڕاپۆرتی بەتاڵ")
        self.copy = QRadioButton("کۆپی لە ڕاپۆرتی مانگی پێشوو وەک خاڵی دەستپێک")
        self.copy_info = muted("")
        self.number_lbl = QLabel()
        self.number_lbl.setStyleSheet("font-weight:bold; color:#2f6fdb;")
        self.manual = QCheckBox("ژمارەی دەستی (پێویستی بە ڕێگەپێدانە)")
        self.number = QLineEdit()
        self.number.setEnabled(False)
        self.number.setLayoutDirection(Qt.LeftToRight)
        self.manual.toggled.connect(self._manual)
        f.addRow("پڕۆژە", self.project)
        f.addRow("مانگی ڕاپۆرت", self.month)
        f.addRow("", self.blank)
        f.addRow("", self.copy)
        f.addRow("", self.copy_info)
        f.addRow("ژمارەی ڕاپۆرت (خۆکار)", self.number_lbl)
        f.addRow("", self.manual)
        f.addRow("ژمارەی دەستی", self.number)
        lay.addLayout(f)
        self.msg = muted("")
        self.msg.setStyleSheet("color:#d64545;")
        lay.addWidget(self.msg)
        bb = QDialogButtonBox()
        self.ok = bb.addButton("دروستکردن", QDialogButtonBox.AcceptRole)
        self.ok.setObjectName("Primary")
        bb.addButton("پاشگەزبوونەوە", QDialogButtonBox.RejectRole)
        bb.accepted.connect(self._create)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self.project.currentIndexChanged.connect(self._update)
        self.month.changed.connect(self._update)
        self.created_id = None
        self._update()

    def _manual(self, on):
        if on and not check_pin(self, self.db):
            self.manual.setChecked(False)
            return
        self.number.setEnabled(on)
        if on and not self.number.text():
            self.number.setText(self.number_lbl.text())

    def _update(self, *_):
        pid = self.project.currentData()
        self.number_lbl.setText(numbering.preview_next(self.db, date.today().year))
        if not pid:
            self.msg.setText("هیچ پڕۆژەیەکی چالاک نییە — سەرەتا پڕۆژەیەک تۆمار بکە.")
            self.ok.setEnabled(False)
            return
        m = self.month.get()
        exists = self.db.report_for_month(pid, m)
        prev = self.db.previous_report(pid, m)
        self.copy.setEnabled(prev is not None)
        if prev:
            self.copy_info.setText(f"سەرچاوە: {prev['report_number']} — {labels.month_label(prev['month'], False)} "
                                   "(ڕاپۆرتی سەرچاوە دەستکاری ناکرێت)")
            self.copy.setChecked(True)
        else:
            self.copy_info.setText("هیچ ڕاپۆرتێکی پێشوو بۆ ئەم پڕۆژەیە نییە.")
            self.blank.setChecked(True)
        if exists:
            self.msg.setText(f"ڕاپۆرتی ئەم مانگە پێشتر دروستکراوە ({exists['report_number']}). "
                             "ڕاپۆرتە کۆنەکان هەرگیز سەر ناخرێنەوە — مانگێکی تر هەڵبژێرە یان ڕاپۆرتەکە بکەرەوە.")
            self.ok.setEnabled(False)
        else:
            self.msg.setText("")
            self.ok.setEnabled(True)

    def _create(self):
        pid = self.project.currentData()
        m = self.month.get()
        number = self.number.text().strip() if self.manual.isChecked() else None
        try:
            if self.copy.isChecked() and self.copy.isEnabled():
                prev = self.db.previous_report(pid, m)
                rid = self.db.duplicate_report(prev["id"], m)
                if number:
                    self.db.change_report_number(rid, number)
            else:
                rid = self.db.create_report(pid, m, {}, number=number, overridden=bool(number))
        except (DuplicateError, ValueError) as e:
            self.msg.setText(str(e))
            return
        self.created_id = rid
        self.accept()


class ReportEditor(Page):
    title = "ڕاپۆرتی مانگانە — Monthly Report"

    def __init__(self, app):
        super().__init__(app)
        self.rid: int | None = None
        self.dirty = False
        self._loading = False
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(2500)
        self.timer.timeout.connect(lambda: self.save(silent=True))

        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 12, 20, 14)
        self.head = h2("")
        self.saved_lbl = muted("")
        self.chip_holder = QVBoxLayout()
        exp = button("Word", "word", "Primary", None)
        m = QMenu(exp)
        m.addAction(icon("word"), "١. هەناردەکردنی ڕاپۆرتی مانگانەی تەواو", lambda: self._export("complete"))
        m.addAction(icon("photos"), "٢. ڕاپۆرت لەگەڵ هەموو وێنە و پاشکۆکان", lambda: self._export("full"))
        m.addAction(icon("compare"), "٣. مێژووی مانگانە و بەراوردی پێشکەوتن",
                    lambda: self.app.export_history(self.db.get_report(self.rid)["project_id"]))
        exp.setMenu(m)
        self.head.setWordWrap(True)
        outer.addLayout(hbox(self.head, self.chip_holder, None, stretch_end=False))
        outer.addLayout(hbox(self.saved_lbl, None,
                             button("پاشەکەوتکردن", "save", "", lambda: self.save()), exp,
                             button("PDF", "pdf", "", lambda: self.save(silent=True) and self.app.export_pdf(self.rid)),
                             button("کۆپی بۆ مانگی داهاتوو", "copy", "", self._dup), stretch_end=False))
        self.tabs = QTabWidget()
        self.tabs.setUsesScrollButtons(True)
        outer.addWidget(self.tabs, 1)
        self._build_tabs()

    # ---------------------------------------------------------------- build
    def _page(self, title: str) -> QVBoxLayout:
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        w = QWidget()
        w.setObjectName("Page")
        sc.setWidget(w)
        lay = QVBoxLayout(w)
        lay.setContentsMargins(14, 12, 14, 12)
        self.tabs.addTab(sc, title)
        return lay

    def _texts(self, lay, fields, height=90):
        out = {}
        for key, ku, en in fields:
            lay.addWidget(QLabel(f"<b>{ku}</b> <span style='color:#6b778a'>({en})</span>"))
            t = LongText(height=height)
            t.textChanged.connect(self._mark)
            lay.addWidget(t)
            out[key] = t
        lay.addStretch(1)
        return out

    def _build_tabs(self):
        # A
        lay = self._page("A. زانیاری")
        f = form()
        self.number = QLineEdit()
        self.number.setReadOnly(True)
        self.number.setLayoutDirection(Qt.LeftToRight)
        self.month = MonthField()
        self.report_date = DateField()
        self.prep_date = DateField()
        self.p_name = QLineEdit()
        self.p_code = QLineEdit()
        self.p_loc = QLineEdit()
        for w in (self.p_name, self.p_code, self.p_loc):
            w.setReadOnly(True)
        self.engineer = QLineEdit()
        self.supervisor = QLineEdit()
        self.approver = QLineEdit()
        self.status = choice_combo(labels.REPORT_STATUS)
        f.addRow("ژمارەی ڕاپۆرت (خۆکار)", hbox(self.number, button("گۆڕینی دەستی", "edit", "", self._renumber)))
        f.addRow("مانگی ڕاپۆرت", self.month)
        f.addRow("بەرواری ڕاپۆرت", self.report_date)
        f.addRow("ناوی پڕۆژە", self.p_name)
        f.addRow("ناسنامەی پڕۆژە", self.p_code)
        f.addRow("شوێنی پڕۆژە", self.p_loc)
        f.addRow("ئەندازیاری ڕاپۆرتنووس", self.engineer)
        f.addRow("بەرواری ئامادەکردنی ڕاپۆرت", self.prep_date)
        f.addRow("پێداچوونەوە لەلایەن (سەرپەرشتیار)", self.supervisor)
        f.addRow("پەسەندکردن لەلایەن", self.approver)
        f.addRow("دۆخی ڕاپۆرت", self.status)
        lay.addLayout(f)
        lay.addStretch(1)
        self.month.changed.connect(self._month_changed)
        for w in (self.engineer, self.supervisor, self.approver):
            w.textChanged.connect(self._mark)
        for w in (self.report_date, self.prep_date):
            w.changed.connect(self._mark)
        self.status.currentIndexChanged.connect(self._mark)

        # B
        self.summary = self._texts(self._page("B. پوختەی جێبەجێکار"), SUMMARY_FIELDS, 110)

        # C
        lay = self._page("C. پێشکەوتنی فیزیکی")
        top = QGridLayout()
        f = form()
        self.planned = NumField(lo=0, hi=100)
        self.actual = NumField(lo=0, hi=100)
        self.prev = NumField(lo=0, hi=100)
        self.planned_hint = muted("")
        self.prev_hint = muted("")
        f.addRow("پێشکەوتنی پلانکراوی کۆ % (Planned)", hbox(self.planned, self.planned_hint))
        f.addRow("پێشکەوتنی کرداری کۆ % (Actual cumulative)", self.actual)
        f.addRow("پێشکەوتنی کۆی مانگی پێشوو %", hbox(self.prev, self.prev_hint))
        for w in (self.planned, self.actual, self.prev):
            w.textChanged.connect(self._mark)
            w.textChanged.connect(self._recalc)
        fc, lc = card()
        lc.addLayout(f)
        lc.addWidget(muted("ئەگەر خانەی پلان بەتاڵ بێت، بەها لە خشتەی کاتی پەسەندکراوی پڕۆژە وەردەگیرێت. "
                           "هەموو جیاوازییەکان بە خۆکاری هەژمار دەکرێن."))
        top.addWidget(fc, 0, 0)
        fr, lr = card()
        lr.addWidget(h2("ئەنجامی هەژمارکردن"))
        self.calc_grid = QGridLayout()
        self.calc = {}
        items = [("planned", "پلانی کۆ"), ("actual", "کرداری کۆ"), ("previous", "کۆی مانگی پێشوو"),
                 ("monthly", "پێشکەوتنی ئەم مانگە"), ("planned_month", "پلانی ئەم مانگە"),
                 ("variance", "جیاوازی (کرداری − پلان)"), ("remaining", "کاری ماوە"), ("elapsed", "کاتی تێپەڕیو"),
                 ("remaining_days", "ماوەی ماوە"), ("spi", "SPI")]
        for i, (k, lab) in enumerate(items):
            v = QLabel("—")
            v.setStyleSheet("font-weight:bold; font-size:11pt;")
            self.calc_grid.addWidget(muted(lab), i // 2, (i % 2) * 2)
            self.calc_grid.addWidget(v, i // 2, (i % 2) * 2 + 1)
            self.calc[k] = v
        lr.addLayout(self.calc_grid)
        self.calc_status = QLabel()
        self.calc_status.setWordWrap(True)
        self.calc_status.setAlignment(Qt.AlignCenter)
        lr.addWidget(self.calc_status)
        top.addWidget(fr, 0, 1)
        lay.addLayout(top)
        self.chart = ChartWidget("progress", min_h=300)
        fch, lch = card()
        lch.addWidget(h2("پلان بەرامبەر کرداری (Planned vs Actual)"))
        lch.addWidget(self.chart)
        lay.addWidget(fch)
        lay.addStretch(1)

        # D, E, F
        self.tables = {}
        for key, title, cols in (("completed", "D. کارە تەواوکراوەکان", COMPLETED_COLS),
                                 ("ongoing", "E. کارە بەردەوامەکان", ONGOING_COLS),
                                 ("delays", "F. دواکەوتن و ڕێگرییەکان", DELAY_COLS)):
            lay = self._page(title)
            t = RowTable(cols, CHOICES, min_height=420)
            t.changed.connect(self._mark)
            lay.addWidget(t)
            self.tables[key] = t

        # G
        lay = self._page("G. ئاگادارکردنەوەکان")
        lay.addWidget(muted("ئاگادارکردنەوە و نووسراوە فەرمییەکانی ئەم ڕاپۆرتە (لەگەڵ ئەوانەی بەرواریان لەناو ئەم مانگەدایە). "
                            "بەڵگەنامە پاڵپشتەکان لە پەنجەرەی ئاگادارکردنەوە زیاد دەکرێن."))
        self.warn_table = readonly_table(["ژمارە", "بەروار", "بابەت", "بۆ", "دوا وادە", "دۆخی وەڵام"])
        self.warn_table.doubleClicked.connect(lambda *_: self._warn_edit())
        lay.addWidget(self.warn_table, 1)
        lay.addLayout(hbox(button("ئاگادارکردنەوەی نوێ", "plus", "Primary", self._warn_new),
                           button("دەستکاری", "edit", "", self._warn_edit), None,
                           button("سڕینەوە", "trash", "Danger", self._warn_delete), stretch_end=False))

        # H
        self.quality = self._texts(self._page("H. جۆری و تەکنیکی"), QUALITY_FIELDS, 85)
        # I
        lay = self._page("I. پلانی مانگی داهاتوو")
        t = RowTable(PLAN_COLS, CHOICES, min_height=420)
        t.changed.connect(self._mark)
        lay.addWidget(t)
        self.tables["plan"] = t
        # J
        self.recs = self._texts(self._page("J. ڕاسپاردەکان"), REC_FIELDS, 95)
        # K
        lay = self._page("K. هەڵسەنگاندنی کۆتایی")
        self.final = {}
        for key, ku, en in FINAL_FIELDS:
            lay.addWidget(QLabel(f"<b>{ku}</b> <span style='color:#6b778a'>({en})</span>"))
            if key == "final_on_schedule":
                w = choice_combo(labels.ON_SCHEDULE)
                w.currentIndexChanged.connect(self._mark)
                self.sys_assess = muted("")
                lay.addLayout(hbox(w, self.sys_assess))
            else:
                w = LongText(height=85)
                w.textChanged.connect(self._mark)
                lay.addWidget(w)
            self.final[key] = w
        lay.addStretch(1)

        # photos
        lay = self._page("وێنە و هاوپێچ")
        self.photo_placement = choice_combo(labels.PLACEMENT)
        self.photo_layout = choice_combo(labels.PHOTO_LAYOUT)
        self.photo_placement.currentIndexChanged.connect(self._mark)
        self.photo_layout.currentIndexChanged.connect(self._mark)
        lay.addLayout(hbox(QLabel("شوێنی وێنەکان لە Word:"), self.photo_placement, QLabel("ڕێکخستن:"),
                           self.photo_layout))
        self.att_holder = QVBoxLayout()
        lay.addLayout(self.att_holder, 1)
        self.att_panel = None

    # ---------------------------------------------------------------- load
    def load(self, rid: int):
        self._loading = True
        self.timer.stop()
        self.rid = rid
        r = self.db.get_report(rid)
        p = self.db.get_project(r["project_id"])
        self.project = p
        self.head.setText(f"{r['report_number']} — {p['name']} — {labels.month_label(r['month'])}")
        self.number.setText(r["report_number"] + ("  (دەستی)" if r["number_overridden"] else ""))
        self.month.set(r["month"])
        self.report_date.set(r["report_date"])
        self.prep_date.set(r["prep_date"])
        self.p_name.setText(p["name"])
        self.p_code.setText(p["code"])
        self.p_loc.setText(p["location"] or "")
        self.engineer.setText(r["engineer"] or "")
        self.supervisor.setText(r["supervisor_name"] or "")
        self.approver.setText(r["approver_name"] or "")
        combo_set(self.status, r["status"])
        for d in (self.summary, self.quality, self.recs):
            for k, w in d.items():
                w.set(r.get(k))
        for k, w in self.final.items():
            if k == "final_on_schedule":
                combo_set(w, r.get(k) or "")
            else:
                w.set(r.get(k))
        self.planned.set(r["planned_pct"])
        self.actual.set(r["actual_pct"])
        self.prev.set(r["prev_pct"])
        for k, t in self.tables.items():
            t.set_rows(self.db.get_items(rid, k))
        combo_set(self.photo_placement, r["photo_placement"])
        combo_set(self.photo_layout, r["photo_layout"])
        if self.att_panel:
            self.att_panel.setParent(None)
        self.att_panel = AttachmentPanel(self.app, "report", rid, p["id"])
        self.att_holder.addWidget(self.att_panel)
        self._load_warnings()
        self._loading = False
        self.dirty = False
        self._recalc()
        self.saved_lbl.setText(f"دوایین پاشەکەوت: {r['updated_at']}")

    def _load_warnings(self):
        rows, ids = [], []
        for w in self.db.warnings_for_report(self.rid):
            rows.append([w["warning_no"], w["warning_date"], w["subject"], w["recipient"], w["deadline"],
                         labels.WARNING_STATUS.get(w["response_status"], w["response_status"])])
            ids.append(w["id"])
        fill_table(self.warn_table, rows, ids)

    # ------------------------------------------------------------- compute
    def _current_report_dict(self) -> dict:
        r = dict(self.db.get_report(self.rid))
        r.update({"planned_pct": self.planned.get(), "actual_pct": self.actual.get(), "prev_pct": self.prev.get(),
                  "month": self.month.get(), "report_date": self.report_date.get()})
        return r

    def _recalc(self, *_):
        if not self.rid or self._loading:
            return
        r = self._current_report_dict()
        p = self.project
        sched = self.db.list_schedule(p["id"])
        prev_rep = self.db.previous_report(p["id"], r["month"])
        ext = self.db.total_extension_days(p["id"])
        pr = pg.compute(p, r, sched, prev_rep, ext, self.db.get_float("minor_delay_threshold", 5),
                        self.db.get_float("serious_delay_threshold", 10))
        base, src = pg.planned_from_baseline(p, sched, r["month"], ext)
        self.planned.setPlaceholderText(f"{base:g}" if base is not None else "خشتە نییە")
        self.planned_hint.setText(f"لە خشتە: {labels.fmt_pct(base)}" if base is not None else
                                  "خشتەی پەسەندکراو بۆ ئەم پڕۆژەیە نییە — بنووسە یان لە پڕۆژە زیادی بکە")
        if prev_rep:
            self.prev.setReadOnly(True)
            self.prev.set(prev_rep["actual_pct"])
            self.prev_hint.setText(f"لە ڕاپۆرتی {prev_rep['report_number']} ({prev_rep['month']})")
        else:
            self.prev.setReadOnly(False)
            self.prev_hint.setText("یەکەم ڕاپۆرت — ڕێژەی پێشکەوتنی پێش ئەم ڕاپۆرتە بنووسە (بنەڕەت 0)")
        c = self.calc
        c["planned"].setText(labels.fmt_pct(pr.planned))
        c["actual"].setText(labels.fmt_pct(pr.actual))
        c["previous"].setText(labels.fmt_pct(pr.previous))
        c["monthly"].setText(labels.fmt_signed(pr.monthly))
        c["planned_month"].setText(labels.fmt_signed(pr.planned_month))
        c["variance"].setText(labels.fmt_signed(pr.variance))
        c["variance"].setStyleSheet(f"font-weight:bold; font-size:11pt; color:{pr.color};")
        c["remaining"].setText(labels.fmt_pct(pr.remaining_work))
        c["elapsed"].setText(labels.fmt_pct(pr.elapsed_pct, 1))
        c["remaining_days"].setText("—" if pr.remaining_days is None else f"{pr.remaining_days} ڕۆژ")
        c["spi"].setText("—" if pr.spi is None else f"{pr.spi:.2f}")
        self.calc_status.setText(pr.label + ("<br><small>" + " — ".join(pr.reasons) + "</small>" if pr.reasons else ""))
        self.calc_status.setStyleSheet(f"background:{pr.color}; color:white; border-radius:8px; padding:8px; "
                                       "font-weight:bold;")
        self.sys_assess.setText("هەڵسەنگاندنی سیستەم: " + pg.STATUS_SHORT[pr.status])
        while self.chip_holder.count():
            it = self.chip_holder.takeAt(0)
            if it.widget():
                it.widget().setParent(None)
        self.chip_holder.addWidget(status_chip(pg.STATUS_SHORT[pr.status], pr.color))
        hist = [(h[0]["month"], h[1].planned, h[1].actual) for h in pg.project_history(self.db, p["id"])
                if h[0]["id"] != self.rid]
        hist.append((r["month"], pr.planned, pr.actual))
        hist.sort()
        self.chart.set_data([(m[2:].replace("-", "/"), a, b) for m, a, b in hist])

    # ---------------------------------------------------------------- save
    def _mark(self, *_):
        if self._loading or not self.rid:
            return
        self.dirty = True
        self.saved_lbl.setText("گۆڕانکاری پاشەکەوتنەکراو …")
        self.timer.start()

    def _month_changed(self):
        if self._loading:
            return
        self._mark()
        self._recalc()

    def collect(self) -> dict:
        d = {"month": self.month.get(), "report_date": self.report_date.get(), "prep_date": self.prep_date.get(),
             "engineer": self.engineer.text().strip(), "supervisor_name": self.supervisor.text().strip(),
             "approver_name": self.approver.text().strip(), "status": combo_get(self.status),
             "planned_pct": self.planned.get(), "actual_pct": self.actual.get(),
             "prev_pct": None if self.prev.isReadOnly() else self.prev.get(),
             "photo_placement": combo_get(self.photo_placement), "photo_layout": combo_get(self.photo_layout)}
        for dd in (self.summary, self.quality, self.recs):
            for k, w in dd.items():
                d[k] = w.get()
        for k, w in self.final.items():
            d[k] = combo_get(w) if k == "final_on_schedule" else w.get()
        return d

    def save(self, silent: bool = False) -> bool:
        self.timer.stop()
        if not self.rid:
            return True
        if not self.dirty:
            return True
        try:
            self.db.update_report(self.rid, self.collect())
            for k, t in self.tables.items():
                self.db.set_items(self.rid, k, t.get_rows())
        except DuplicateError as e:
            error(self, "پاشەکەوتکردن", str(e))
            r = self.db.get_report(self.rid)
            self._loading = True
            self.month.set(r["month"])
            self._loading = False
            return False
        except Exception as e:
            error(self, "پاشەکەوتکردن", f"هەڵە لە پاشەکەوتکردن: {e}")
            return False
        self.dirty = False
        r = self.db.get_report(self.rid)
        self.head.setText(f"{r['report_number']} — {self.project['name']} — {labels.month_label(r['month'])}")
        self.saved_lbl.setText(f"پاشەکەوت کرا ✓ {r['updated_at'][11:]}")
        if not silent:
            self.app.status("ڕاپۆرت پاشەکەوت کرا ✓")
        return True

    def can_leave(self) -> bool:
        return self.save(silent=True)

    # ------------------------------------------------------------- actions
    def _renumber(self):
        if not check_pin(self, self.db):
            return
        r = self.db.get_report(self.rid)
        val, ok = QInputDialog.getText(self, "گۆڕینی ژمارەی ڕاپۆرت",
                                       "ژمارەی نوێ (نابێت پێشتر بەکارهاتبێت):", text=r["report_number"])
        if not ok or val.strip() == r["report_number"]:
            return
        try:
            self.db.change_report_number(self.rid, val)
        except (DuplicateError, ValueError) as e:
            error(self, "ژمارەی ڕاپۆرت", str(e))
            return
        self.save(silent=True)
        self.load(self.rid)

    def _export(self, mode):
        if self.save(silent=True):
            self.app.export_report(self.rid, mode)

    def _dup(self):
        if self.save(silent=True):
            self.app.duplicate_report(self.rid)

    def _warn_new(self):
        from .warnings_page import WarningDialog
        self.save(silent=True)
        r = self.db.get_report(self.rid)
        d = WarningDialog(self.app, project_id=r["project_id"], report_id=self.rid)
        if d.exec():
            self._load_warnings()

    def _warn_edit(self):
        from .warnings_page import WarningDialog
        wid = selected_id(self.warn_table)
        if not wid:
            return
        if WarningDialog(self.app, wid=wid).exec():
            self._load_warnings()

    def _warn_delete(self):
        wid = selected_id(self.warn_table)
        if wid and ask(self, "سڕینەوە", "ئەم ئاگادارکردنەوەیە بگوازرێتەوە بۆ سەبەتەی سڕاوەکان؟", danger=True):
            self.db.soft_delete("warnings", wid)
            self._load_warnings()


