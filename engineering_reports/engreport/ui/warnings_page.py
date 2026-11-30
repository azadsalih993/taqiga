from __future__ import annotations

from datetime import date

from PySide6.QtWidgets import QComboBox, QDialog, QDialogButtonBox, QLineEdit, QVBoxLayout

from .. import labels
from .. import progress as pg
from .attachments_page import AttachmentPanel
from .dashboard import Page
from .widgets import (DateField, LongText, ask, button, choice_combo, colored_item, combo_get, combo_set, error,
                      fill_table, form, hbox, info, muted, readonly_table, selected_id)


class WarningDialog(QDialog):
    def __init__(self, app, wid: int | None = None, project_id: int | None = None, report_id: int | None = None):
        super().__init__(app)
        self.app, self.db = app, app.db
        self.wid = wid
        w = self.db.get_warning(wid) if wid else {}
        self.setWindowTitle("ئاگادارکردنەوە / نووسراوی فەرمی — Warning & Official Notification")
        self.resize(820, 760)
        lay = QVBoxLayout(self)
        f = form()
        self.project = QComboBox()
        for p in self.db.list_projects():
            self.project.addItem(f"{p['code']} — {p['name']}", p["id"])
        combo_set(self.project, w.get("project_id") or project_id)
        self.report = QComboBox()
        self.project.currentIndexChanged.connect(self._reports)
        self._reports()
        combo_set(self.report, w.get("report_id") or report_id)
        self.no = QLineEdit(w.get("warning_no") or "")
        if not wid and self.project.currentData():
            self.no.setText(self.db.next_warning_no(self.project.currentData()))
        self.wdate = DateField(value=w.get("warning_date") or date.today().isoformat())
        self.subject = QLineEdit(w.get("subject") or "")
        self.recipient = QLineEdit(w.get("recipient") or "")
        self.description = LongText(height=80)
        self.description.set(w.get("description"))
        self.action = LongText(height=60)
        self.action.set(w.get("corrective_action"))
        self.deadline = DateField(value=w.get("deadline"))
        self.status = choice_combo(labels.WARNING_STATUS)
        combo_set(self.status, w.get("response_status") or "pending")
        self.rdate = DateField(value=w.get("response_date"))
        self.rnotes = LongText(height=50)
        self.rnotes.set(w.get("response_notes"))
        for lab, wid_ in (("پڕۆژە", self.project), ("پەیوەست بە ڕاپۆرتی", self.report),
                          ("ژمارەی ئاگادارکردنەوە", self.no), ("بەرواری ئاگادارکردنەوە", self.wdate),
                          ("بابەت", self.subject), ("ئاراستەکراو بۆ", self.recipient), ("وەسف", self.description),
                          ("کرداری چاکسازی داواکراو", self.action), ("دوا وادەی وەڵامدانەوە", self.deadline),
                          ("دۆخی وەڵام", self.status), ("بەرواری وەڵام", self.rdate), ("تێبینی وەڵام", self.rnotes)):
            f.addRow(lab, wid_)
        lay.addLayout(f)
        self.docs_holder = QVBoxLayout()
        lay.addLayout(self.docs_holder, 1)
        self._docs()
        bb = QDialogButtonBox()
        ok = bb.addButton("پاشەکەوتکردن", QDialogButtonBox.AcceptRole)
        ok.setObjectName("Primary")
        bb.addButton("داخستن", QDialogButtonBox.RejectRole)
        bb.accepted.connect(self._save)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def _reports(self, *_):
        pid = self.project.currentData()
        self.report.clear()
        self.report.addItem("— بێ ڕاپۆرت (بەپێی بەروار) —", None)
        if pid:
            for r in sorted(self.db.list_reports(pid), key=lambda r: r["month"], reverse=True):
                self.report.addItem(f"{r['report_number']} — {r['month']}", r["id"])

    def _docs(self):
        while self.docs_holder.count():
            it = self.docs_holder.takeAt(0)
            if it.widget():
                it.widget().setParent(None)
        if self.wid:
            self.docs_holder.addWidget(muted("بەڵگەنامە پاڵپشتەکان (Supporting documents):"))
            self.docs_holder.addWidget(AttachmentPanel(self.app, "warning", self.wid,
                                                       self.project.currentData(), compact=True))
        else:
            self.docs_holder.addWidget(muted("دوای پاشەکەوتکردن دەتوانیت بەڵگەنامەی پاڵپشت زیاد بکەیت."))

    def _save(self):
        if not self.project.currentData():
            error(self, "ئاگادارکردنەوە", "پڕۆژە هەڵبژێرە.")
            return
        if not self.subject.text().strip():
            error(self, "ئاگادارکردنەوە", "بابەت پێویستە.")
            return
        data = {"project_id": self.project.currentData(), "report_id": self.report.currentData(),
                "warning_no": self.no.text().strip(), "warning_date": self.wdate.get(),
                "subject": self.subject.text().strip(), "recipient": self.recipient.text().strip(),
                "description": self.description.get(), "corrective_action": self.action.get(),
                "deadline": self.deadline.get(), "response_status": combo_get(self.status),
                "response_date": self.rdate.get(), "response_notes": self.rnotes.get()}
        new = self.wid is None
        self.wid = self.db.save_warning(data, self.wid)
        if new and ask(self, "ئاگادارکردنەوە", "پاشەکەوت کرا ✓\nئێستا بەڵگەنامەی پاڵپشت زیاد دەکەیت؟"):
            self._docs()
            return
        self.accept()


class WarningsPage(Page):
    title = "ئاگادارکردنەوە و نووسراوە فەرمییەکان — Warnings & Notifications"

    def __init__(self, app):
        super().__init__(app)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 20)
        self.search = QLineEdit()
        self.search.setPlaceholderText("گەڕان: ژمارەی ئاگادارکردنەوە، بابەت، لایەن، پڕۆژە ...")
        self.search.textChanged.connect(self.refresh)
        self.project = QComboBox()
        self.project.currentIndexChanged.connect(self.refresh)
        self.status = QComboBox()
        self.status.addItem("هەموو دۆخەکان", "")
        for k, v in labels.WARNING_STATUS.items():
            self.status.addItem(v, k)
        self.status.currentIndexChanged.connect(self.refresh)
        lay.addLayout(hbox(self.search, self.project, self.status, None,
                           button("ئاگادارکردنەوەی نوێ", "plus", "Primary", self._new), stretch_end=False))
        self.table = readonly_table(["ژمارە", "پڕۆژە", "بەروار", "بابەت", "ئاراستەکراو بۆ", "دوا وادە",
                                     "دۆخی وەڵام", "ڕاپۆرت"])
        self.table.doubleClicked.connect(lambda *_: self._edit())
        lay.addWidget(self.table, 1)
        lay.addLayout(hbox(button("دەستکاری / بەڵگەنامەکان", "edit", "", self._edit),
                           button("نیشانکردن وەک چارەسەرکراو", "check", "", self._resolve), None,
                           button("سڕینەوە", "trash", "Danger", self._delete), stretch_end=False))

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
        today = date.today()
        rows, ids = [], []
        for w in self.db.list_warnings(self.project.currentData(), text=self.search.text().strip(),
                                       status=self.status.currentData() or ""):
            dl = pg.parse_date(w["deadline"])
            overdue = w["response_status"] == "pending" and dl and dl < today
            st = labels.WARNING_STATUS.get(w["response_status"], w["response_status"])
            color = "#d64545" if overdue else {"resolved": "#1e9e5a", "responded": "#2f6fdb",
                                                "pending": "#e0a800", "escalated": "#8e44ad"}.get(w["response_status"])
            rows.append([w["warning_no"], w["project_name"], w["warning_date"], w["subject"], w["recipient"],
                         w["deadline"], colored_item(st + (" — دواکەوتووە" if overdue else ""), color, True, True),
                         w["report_number"] or "—"])
            ids.append(w["id"])
        fill_table(self.table, rows, ids)

    def _new(self):
        if not self.db.list_projects():
            info(self, "ئاگادارکردنەوە", "سەرەتا پڕۆژەیەک تۆمار بکە.")
            return
        if WarningDialog(self.app, project_id=self.project.currentData()).exec():
            self.refresh()

    def _edit(self):
        wid = selected_id(self.table)
        if wid and WarningDialog(self.app, wid=wid).exec():
            self.refresh()
        self.refresh()

    def _resolve(self):
        wid = selected_id(self.table)
        if wid:
            w = self.db.get_warning(wid)
            self.db.save_warning({**{k: w[k] for k in ("project_id",)}, "response_status": "resolved",
                                  "response_date": w["response_date"] or date.today().isoformat()}, wid)
            self.refresh()

    def _delete(self):
        wid = selected_id(self.table)
        if wid and ask(self, "سڕینەوە", "ئەم ئاگادارکردنەوەیە بگوازرێتەوە بۆ سەبەتەی سڕاوەکان؟", danger=True):
            self.db.soft_delete("warnings", wid)
            self.refresh()
