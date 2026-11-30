from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QComboBox, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QScrollArea, QSplitter,
                               QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from .. import export_docx, labels
from .. import progress as pg
from ..charts import ChartWidget
from .dashboard import Page
from .widgets import (StatCard, button, card, colored_item, combo_set, fill_table, h2, hbox, info, muted,
                      readonly_table, selected_id)


def project_combo(db, combo: QComboBox, current=None, all_label: str | None = None):
    combo.blockSignals(True)
    cur = current or combo.currentData()
    combo.clear()
    if all_label:
        combo.addItem(all_label, None)
    for p in db.list_projects():
        combo.addItem(f"{p['code']} — {p['name']}", p["id"])
    if cur:
        combo_set(combo, cur)
    combo.blockSignals(False)


class ProgressPage(Page):
    title = "چاودێری پێشکەوتن — Progress Monitoring"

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

        f, l = card()
        l.addWidget(h2("پوختەی هەموو پڕۆژەکان (بەپێی دوایین ڕاپۆرت)"))
        legend = QHBoxLayout()
        for k in (pg.GREEN, pg.YELLOW, pg.RED, pg.BLUE, pg.GRAY):
            lab = QLabel(f"● {pg.STATUS_LABELS[k]}")
            lab.setStyleSheet(f"color:{pg.STATUS_COLORS[k]}; font-weight:bold;")
            legend.addWidget(lab)
        legend.addStretch(1)
        l.addLayout(legend)
        self.overview = readonly_table(["پڕۆژە", "دوایین ڕاپۆرت", "مانگ", "پلان", "کرداری", "جیاوازی",
                                        "کاتی تێپەڕیو", "ماوەی ماوە", "هەڵسەنگاندن"])
        self.overview.setMinimumHeight(200)
        self.overview.itemSelectionChanged.connect(self._pick_from_overview)
        l.addWidget(self.overview)
        lay.addWidget(f)

        self.project = QComboBox()
        self.project.currentIndexChanged.connect(self._show_project)
        lay.addLayout(hbox(QLabel("پڕۆژە:"), self.project,
                           button("هەناردەکردنی مێژوو و بەراورد بۆ Word", "word", "",
                                  lambda: self.project.currentData() and app.export_history(self.project.currentData()))))
        g = QGridLayout()
        g.setSpacing(10)
        self.cards = {}
        for i, (k, lab, col) in enumerate((("planned", "پلانی کۆ", "#8a94a6"), ("actual", "کرداری کۆ", "#2f6fdb"),
                                           ("monthly", "پێشکەوتنی دوایین مانگ", "#1f3864"),
                                           ("variance", "جیاوازی لە پلان", "#d64545"),
                                           ("remaining", "کاری ماوە", "#6b778a"),
                                           ("days", "ماوەی ماوە (ڕۆژ)", "#6b778a"))):
            c = StatCard(lab, col, "progress")
            self.cards[k] = c
            g.addWidget(c, 0, i)
        lay.addLayout(g)
        self.status_lbl = QLabel()
        self.status_lbl.setAlignment(Qt.AlignCenter)
        self.status_lbl.setWordWrap(True)
        lay.addWidget(self.status_lbl)
        f2, l2 = card()
        l2.addWidget(h2("پلان بەرامبەر کرداری (Planned vs Actual Progress)"))
        self.chart = ChartWidget("progress", min_h=330)
        l2.addWidget(self.chart)
        lay.addWidget(f2)
        f3, l3 = card()
        l3.addWidget(h2("مێژووی پێشکەوتنی مانگانە"))
        self.hist = readonly_table(["ژمارەی ڕاپۆرت", "مانگ", "پلان", "کرداری", "کۆی پێشوو", "پێشکەوتنی مانگ",
                                    "پلانی مانگ", "جیاوازی", "SPI", "هەڵسەنگاندن"])
        self.hist.setMinimumHeight(220)
        self.hist.doubleClicked.connect(lambda *_: selected_id(self.hist) and app.open_report(selected_id(self.hist)))
        l3.addWidget(self.hist)
        lay.addWidget(f3)

    def refresh(self, project_id=None):
        project_combo(self.db, self.project, project_id)
        rows, ids = [], []
        for p in self.db.list_projects():
            hist = pg.project_history(self.db, p["id"])
            if hist:
                r, pr = hist[-1]
                rows.append([p["name"], r["report_number"], r["month"], labels.fmt_pct(pr.planned, 1),
                             labels.fmt_pct(pr.actual, 1), labels.fmt_signed(pr.variance),
                             labels.fmt_pct(pr.elapsed_pct, 1),
                             "—" if pr.remaining_days is None else str(pr.remaining_days),
                             colored_item(pg.STATUS_SHORT[pr.status], pr.color, True, True)])
            else:
                st = pg.project_status(self.db, p["id"])
                rows.append([p["name"], "—", "—", "—", "—", "—", "—", "—",
                             colored_item(pg.STATUS_SHORT[st.status] if st else "بێ ڕاپۆرت",
                                          st.color if st else None, True, True)])
            ids.append(p["id"])
        fill_table(self.overview, rows, ids)
        self._show_project()

    def _pick_from_overview(self):
        pid = selected_id(self.overview)
        if pid:
            combo_set(self.project, pid)

    def _show_project(self, *_):
        pid = self.project.currentData()
        hist = pg.project_history(self.db, pid) if pid else []
        rows, ids = [], []
        for r, pr in hist:
            rows.append([r["report_number"], labels.month_label(r["month"], False), labels.fmt_pct(pr.planned),
                         labels.fmt_pct(pr.actual), labels.fmt_pct(pr.previous), labels.fmt_signed(pr.monthly),
                         labels.fmt_signed(pr.planned_month), labels.fmt_signed(pr.variance),
                         "—" if pr.spi is None else f"{pr.spi:.2f}",
                         colored_item(pg.STATUS_SHORT[pr.status], pr.color, True, True)])
            ids.append(r["id"])
        fill_table(self.hist, rows, ids)
        self.chart.set_data([(r["month"][2:].replace("-", "/"), pr.planned, pr.actual) for r, pr in hist])
        if hist:
            pr = hist[-1][1]
            self.cards["planned"].set(labels.fmt_pct(pr.planned, 1))
            self.cards["actual"].set(labels.fmt_pct(pr.actual, 1))
            self.cards["monthly"].set(labels.fmt_signed(pr.monthly, 1))
            self.cards["variance"].set(labels.fmt_signed(pr.variance, 1))
            self.cards["remaining"].set(labels.fmt_pct(pr.remaining_work, 1))
            self.cards["days"].set("—" if pr.remaining_days is None else pr.remaining_days)
            self.status_lbl.setText(pr.label + (" — " + " — ".join(pr.reasons) if pr.reasons else ""))
            self.status_lbl.setStyleSheet(f"background:{pr.color}; color:white; border-radius:8px; padding:8px; "
                                          "font-weight:bold;")
        else:
            for c in self.cards.values():
                c.set("—")
            self.status_lbl.setText("هیچ ڕاپۆرتێکی مانگانە بۆ ئەم پڕۆژەیە نییە." if pid else "")
            self.status_lbl.setStyleSheet("")


class ArchivePage(Page):
    title = "ئەرشیفی ڕاپۆرتەکان — Report Archive"

    def __init__(self, app):
        super().__init__(app)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 20)
        self.search = QLineEdit()
        self.search.setPlaceholderText("گەڕان بە ژمارەی ڕاپۆرت یان مانگ/بەروار (2026-03) ...")
        self.search.textChanged.connect(self.refresh)
        self.project = QComboBox()
        self.project.currentIndexChanged.connect(self.refresh)
        lay.addLayout(hbox(self.search, self.project))
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["پڕۆژە / ڕاپۆرت", "مانگ", "بەرواری ڕاپۆرت", "پێشکەوتن", "هەڵسەنگاندن", "دۆخ"])
        self.tree.setColumnWidth(0, 360)
        self.tree.itemDoubleClicked.connect(self._dbl)
        lay.addWidget(self.tree, 1)
        lay.addLayout(hbox(
            button("کردنەوە / دەستکاری", "edit", "", self._open),
            button("کۆپی وەک خاڵی دەستپێکی مانگی داهاتوو", "copy", "", self._dup),
            button("Word (تەواو)", "word", "", lambda: self._export("complete")),
            button("Word (هەموو وێنە و پاشکۆ)", "photos", "", lambda: self._export("full")),
            button("PDF", "pdf", "", self._pdf),
            button("بەراوردکردن", "compare", "", self._compare), stretch_end=True))
        lay.addWidget(muted("هەر پڕۆژەیەک ئەرشیفی تایبەتی خۆی هەیە بە ڕیزبەندی مێژوویی. ڕاپۆرتی نوێ هەرگیز ڕاپۆرتێکی "
                            "کۆن سەر ناخاتەوە؛ بۆ هەر مانگێک تەنها یەک ڕاپۆرت دەبێت."))

    def refresh(self, *_, project_id=None):
        project_combo(self.db, self.project, project_id, "هەموو پڕۆژەکان")
        text = self.search.text().strip()
        self.tree.clear()
        projects = self.db.list_projects()
        sel = self.project.currentData()
        for p in projects:
            if sel and p["id"] != sel:
                continue
            reps = self.db.list_reports(p["id"], text=text)
            if text and not reps:
                continue
            hist = {r["id"]: pr for r, pr in pg.project_history(self.db, p["id"])}
            top = QTreeWidgetItem([f"{p['code']} — {p['name']}", "", "", "", "", f"{len(reps)} ڕاپۆرت"])
            f = top.font(0)
            f.setBold(True)
            top.setFont(0, f)
            self.tree.addTopLevelItem(top)
            for r in sorted(reps, key=lambda x: x["month"]):
                pr = hist.get(r["id"])
                it = QTreeWidgetItem([f"{r['report_number']}", labels.month_label(r["month"], False),
                                      r["report_date"] or "", labels.fmt_pct(pr.actual if pr else None, 1),
                                      pg.STATUS_SHORT[pr.status] if pr else "",
                                      labels.REPORT_STATUS.get(r["status"], r["status"])])
                if pr:
                    it.setForeground(4, Qt.white)
                    it.setBackground(4, QColor(pr.color))
                it.setData(0, Qt.UserRole, r["id"])
                top.addChild(it)
            top.setExpanded(True)

    def _rid(self):
        it = self.tree.currentItem()
        rid = it.data(0, Qt.UserRole) if it else None
        if not rid:
            info(self, "ئەرشیف", "ڕاپۆرتێک هەڵبژێرە.")
        return rid

    def _dbl(self, it, _col):
        rid = it.data(0, Qt.UserRole)
        if rid:
            self.app.open_report(rid)

    def _open(self):
        rid = self._rid()
        if rid:
            self.app.open_report(rid)

    def _dup(self):
        rid = self._rid()
        if rid:
            self.app.duplicate_report(rid)

    def _export(self, mode):
        rid = self._rid()
        if rid:
            self.app.export_report(rid, mode)

    def _pdf(self):
        rid = self._rid()
        if rid:
            self.app.export_pdf(rid)

    def _compare(self):
        rid = self._rid()
        if rid:
            self.app.goto("compare", report_id=rid)


class ComparePage(Page):
    title = "شیکاری بەراوردکاری — Comparative Analysis"

    def __init__(self, app):
        super().__init__(app)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 20)
        self.project = QComboBox()
        self.a = QComboBox()
        self.b = QComboBox()
        self.project.currentIndexChanged.connect(self._fill_reports)
        self.a.currentIndexChanged.connect(self._compare)
        self.b.currentIndexChanged.connect(self._compare)
        lay.addLayout(hbox(QLabel("پڕۆژە:"), self.project, QLabel("ڕاپۆرتی A:"), self.a, QLabel("ڕاپۆرتی B:"), self.b))
        split = QSplitter(Qt.Horizontal)
        lay.addWidget(split, 1)
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.addWidget(h2("بەراوردی دوو مانگ"))
        self.table = readonly_table(["پێوەر", "ڕاپۆرتی A", "ڕاپۆرتی B", "گۆڕانکاری"])
        ll.addWidget(self.table, 1)
        split.addWidget(left)
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.addWidget(h2("ڕەوتی پێشکەوتن"))
        self.chart = ChartWidget("progress", min_h=300)
        rl.addWidget(self.chart, 1)
        self.changes = muted("")
        rl.addWidget(self.changes)
        split.addWidget(right)
        lay.addLayout(hbox(button("هەناردەکردنی ڕاپۆرتی مێژوو و بەراورد (Word)", "word", "Primary", self._export),
                           button("PDF", "pdf", "", self._export_pdf)))

    def refresh(self, report_id=None, project_id=None):
        if report_id:
            project_id = self.db.get_report(report_id)["project_id"]
        project_combo(self.db, self.project, project_id)
        self._fill_reports(focus=report_id)

    def _fill_reports(self, *_, focus=None):
        pid = self.project.currentData()
        reps = sorted(self.db.list_reports(pid), key=lambda r: r["month"]) if pid else []
        for c in (self.a, self.b):
            c.blockSignals(True)
            c.clear()
            for r in reps:
                c.addItem(f"{r['report_number']} — {labels.month_label(r['month'], False)}", r["id"])
            c.blockSignals(False)
        if len(reps) >= 2:
            if focus:
                i = [r["id"] for r in reps].index(focus)
                self.b.setCurrentIndex(i)
                self.a.setCurrentIndex(max(0, i - 1))
            else:
                self.a.setCurrentIndex(len(reps) - 2)
                self.b.setCurrentIndex(len(reps) - 1)
        hist = pg.project_history(self.db, pid) if pid else []
        self.chart.set_data([(r["month"][2:].replace("-", "/"), pr.planned, pr.actual) for r, pr in hist])
        self._compare()

    def _compare(self, *_):
        a, b = self.a.currentData(), self.b.currentData()
        if not a or not b:
            fill_table(self.table, [["بۆ بەراورد لانیکەم دوو ڕاپۆرت پێویستە", "", "", ""]])
            self.changes.setText("")
            return
        rows = export_docx.compare_rows(self.db, a, b)
        fill_table(self.table, [list(r) for r in rows])
        pa, pb = pg.compute_for_report(self.db, a), pg.compute_for_report(self.db, b)
        if pa.actual is not None and pb.actual is not None:
            d = pb.actual - pa.actual
            self.changes.setText(f"لە نێوان دوو ڕاپۆرتەکەدا پێشکەوتنی کرداری {d:+.2f}% گۆڕاوە؛ "
                                 f"هەڵسەنگاندن: {pg.STATUS_SHORT[pa.status]} ← {pg.STATUS_SHORT[pb.status]}.")

    def _export(self):
        pid = self.project.currentData()
        if pid:
            self.app.export_history(pid, self.a.currentData(), self.b.currentData())

    def _export_pdf(self):
        pid = self.project.currentData()
        if pid:
            self.app.export_history(pid, self.a.currentData(), self.b.currentData(), pdf=True)


