from __future__ import annotations

from datetime import timedelta

from PySide6.QtWidgets import (QComboBox, QLabel, QLineEdit, QScrollArea, QTabWidget,
                               QVBoxLayout, QWidget)

from .. import labels
from .. import progress as pg
from ..progress import parse_date
from .attachments_page import AttachmentPanel
from .dashboard import Page
from .widgets import (DateField, LongText, NumField, RowTable, ask, button, choice_combo, colored_item,
                      combo_get, combo_set, error, fill_table, form, h2, hbox, info, muted, readonly_table,
                      selected_id)

EXT_COLS = [("days", "ماوە (ڕۆژ)", "Days", "number", 0), ("approval_date", "بەرواری پەسەندکردن", "Approval date", "date", 0),
            ("reference", "ژمارەی نووسراو", "Reference", "text", 0), ("reason", "هۆکار", "Reason", "text", 0)]
SCHED_COLS = [("month", "مانگ (YYYY-MM)", "Month", "date", 0),
              ("planned_pct", "پێشکەوتنی پلانکراوی کۆ %", "Planned cumulative %", "pct", 0),
              ("note", "تێبینی", "Note", "text", 0)]
MS_COLS = [("title", "ناونیشان", "Title", "text", 0), ("kind", "جۆر", "Kind", "choice:kind", 0),
           ("due_date", "وادە", "Due date", "date", 0), ("done", "ئەنجامدراوە؟", "Done", "choice:done", 0),
           ("notes", "تێبینی", "Notes", "text", 0)]
KIND_KU = {v: k for k, v in labels.MILESTONE_KIND.items()}


class ProjectsPage(Page):
    title = "پڕۆژەکان — Projects"

    def __init__(self, app):
        super().__init__(app)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 20)
        self.search = QLineEdit()
        self.search.setPlaceholderText("گەڕان: ناو، ژمارەی پڕۆژە/گرێبەست، جێبەجێکار، وەبەرهێنەر، شوێن ...")
        self.search.textChanged.connect(self.refresh)
        self.status = QComboBox()
        self.status.addItem("هەموو دۆخەکان", "")
        for k, v in labels.PROJECT_STATUS.items():
            self.status.addItem(v, k)
        self.status.currentIndexChanged.connect(self.refresh)
        lay.addLayout(hbox(self.search, self.status, None,
                           button("پڕۆژەی نوێ", "add_project", "Primary", lambda: app.open_project(None)),
                           stretch_end=False))
        self.table = readonly_table(["ناسنامە", "ناوی پڕۆژە", "ژمارەی پڕۆژە", "ژمارەی گرێبەست", "جێبەجێکار",
                                     "وەبەرهێنەر", "دۆخ", "پێشکەوتن", "هەڵسەنگاندن", "ڕاپۆرت", "کۆتایی گرێبەست"])
        self.table.doubleClicked.connect(lambda *_: self._edit())
        lay.addWidget(self.table, 1)
        lay.addLayout(hbox(
            button("کردنەوە / دەستکاری", "edit", "", self._edit),
            button("ڕاپۆرتی مانگانەی نوێ", "new_report", "", self._new_report),
            button("ئەرشیفی ڕاپۆرتەکان", "archive", "", self._archive),
            button("مێژوو و بەراورد (Word)", "word", "", self._history),
            None,
            button("سڕینەوە", "trash", "Danger", self._delete), stretch_end=False))

    def set_filter(self, status: str = ""):
        combo_set(self.status, status)

    def refresh(self):
        rows, ids = [], []
        for p in self.db.list_projects(status=self.status.currentData() or None, text=self.search.text().strip()):
            st = pg.project_status(self.db, p["id"])
            n = len(self.db.list_reports(p["id"]))
            end = pg.revised_end(p, self.db.total_extension_days(p["id"]))
            rows.append([p["code"], p["name"], p["project_number"], p["contract_number"], p["contractor"],
                         p["investor"], labels.PROJECT_STATUS.get(p["status"], p["status"]),
                         labels.fmt_pct(st.actual if st else None, 1),
                         colored_item(pg.STATUS_SHORT[st.status] if st else "بێ ڕاپۆرت",
                                      st.color if st else None, True, True),
                         str(n), str(end or "—")])
            ids.append(p["id"])
        fill_table(self.table, rows, ids)

    def _pid(self):
        pid = selected_id(self.table)
        if pid is None:
            info(self, "پڕۆژە", "تکایە سەرەتا پڕۆژەیەک لە خشتەکە هەڵبژێرە.")
        return pid

    def _edit(self):
        pid = self._pid()
        if pid:
            self.app.open_project(pid)

    def _new_report(self):
        pid = self._pid()
        if pid:
            self.app.new_report(pid)

    def _archive(self):
        pid = self._pid()
        if pid:
            self.app.goto("archive", project_id=pid)

    def _history(self):
        pid = self._pid()
        if pid:
            self.app.export_history(pid)

    def _delete(self):
        pid = self._pid()
        if not pid:
            return
        p = self.db.get_project(pid)
        n = len(self.db.list_reports(pid))
        if ask(self, "سڕینەوەی پڕۆژە",
               f"پڕۆژەی «{p['name']}» و {n} ڕاپۆرتەکەی دەگوازرێنەوە بۆ سەبەتەی سڕاوەکان.\n"
               "دەتوانیت لە ڕێکخستنەکان ← سەبەتەی سڕاوەکان بیگەڕێنیتەوە.\n\nبەردەوام دەبیت؟", danger=True):
            self.db.soft_delete("projects", pid)
            self.refresh()
            self.app.status(f"پڕۆژە گوازرایەوە بۆ سەبەتەی سڕاوەکان: {p['name']}")


class ProjectForm(Page):
    title = "پڕۆژە — Project profile"

    def __init__(self, app):
        super().__init__(app)
        self.pid: int | None = None
        self.dirty = False
        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 12, 20, 16)
        self.header = h2("")
        self.sub = muted("")
        outer.addLayout(hbox(self.header, None,
                             button("پاشەکەوتکردن", "save", "Primary", self.save),
                             button("ڕاپۆرتی مانگانەی نوێ", "new_report", "", self._new_report),
                             button("پاشگەزبوونەوە", "restore", "", self._revert), stretch_end=False))
        outer.addWidget(self.sub)
        self.tabs = QTabWidget()
        outer.addWidget(self.tabs, 1)

        # --- general
        w = QWidget()
        f = form()
        w.setLayout(f)
        self.code = QLineEdit()
        self.code.setReadOnly(True)
        self.name = QLineEdit()
        self.project_number = QLineEdit()
        self.contract_number = QLineEdit()
        self.location = QLineEdit()
        self.project_type = choice_combo(labels.PROJECT_TYPES, editable=True)
        self.investor = QLineEdit()
        self.contractor = QLineEdit()
        self.consultant = QLineEdit()
        self.supervising_engineer = QLineEdit()
        self.status = choice_combo(labels.PROJECT_STATUS)
        for lab, wid in (("ناسنامەی پڕۆژە (خۆکار)", self.code), ("ناوی پڕۆژە *", self.name),
                         ("ژمارەی پڕۆژە", self.project_number), ("ژمارەی گرێبەست", self.contract_number),
                         ("شوێنی پڕۆژە", self.location), ("جۆری پڕۆژە", self.project_type),
                         ("ناوی وەبەرهێنەر / کۆمپانیا", self.investor), ("کۆمپانیای جێبەجێکار", self.contractor),
                         ("ئەندازیار / کۆمپانیای ڕاوێژکار", self.consultant),
                         ("ئەندازیاری سەرپەرشتیار", self.supervising_engineer), ("دۆخی ئێستای پڕۆژە", self.status)):
            f.addRow(lab, wid)
        self.tabs.addTab(self._scroll(w), "زانیاری گشتی")

        # --- contract
        w = QWidget()
        v = QVBoxLayout(w)
        f = form()
        self.contract_value = NumField(placeholder="بۆ نموونە 2500000000", lo=0)
        self.contract_value.setMaximumWidth(260)
        self.currency = choice_combo(["IQD", "USD"], editable=True)
        self.start_date = DateField()
        self.end_date = DateField()
        self.duration_days = NumField(lo=0)
        self.start_date.changed.connect(self._dates_changed)
        self.end_date.changed.connect(self._dates_changed)
        f.addRow("بەهای گرێبەست", hbox(self.contract_value, self.currency))
        f.addRow("بەرواری دەستپێکردنی گرێبەست", self.start_date)
        f.addRow("بەرواری تەواوبوونی گرێبەست", self.end_date)
        f.addRow("ماوەی گرێبەست (ڕۆژ)", hbox(self.duration_days, muted("بە خۆکاری لە بەروارەکان هەژمار دەکرێت")))
        v.addLayout(f)
        v.addWidget(h2("ماوە درێژکراوە پەسەندکراوەکان (Approved extension periods)"))
        self.ext = RowTable(EXT_COLS, min_height=150)
        self.ext.changed.connect(self._dates_changed)
        v.addWidget(self.ext)
        self.revised = muted("")
        v.addWidget(self.revised)
        self.tabs.addTab(self._scroll(w), "گرێبەست و ماوە")

        # --- baseline
        w = QWidget()
        v = QVBoxLayout(w)
        v.addWidget(muted("خشتەی کاتی پەسەندکراو (Baseline): ڕێژەی پێشکەوتنی پلانکراوی کۆ بۆ کۆتایی هەر مانگێک. "
                          "سیستەم پڕۆژە وەک «دواکەوتوو» پۆلێن ناکات تەنها بە بەراوردکردنی پێشکەوتنی کرداری لەگەڵ "
                          "ئەم خشتەیە. بۆ مانگە ناوەندییەکان بەهاکە بە هێڵی ڕاست هەژمار دەکرێت."))
        self.baseline_mode = choice_combo({"table": "خشتەی مانگانەی پەسەندکراو (پێشنیارکراو)",
                                           "linear": "پلانی هێڵی لە نێوان دەستپێک و کۆتایی گرێبەست",
                                           "none": "هیچ — پلان لە هەر ڕاپۆرتێکدا دەنووسرێت"})
        v.addLayout(hbox(QLabel("سەرچاوەی پلان:"), self.baseline_mode,
                         button("دروستکردنی مانگەکان لە ماوەی گرێبەست", "calendar", "", self._gen_months,
                                "ڕیزی مانگەکان زیاد دەکات؛ بەهاکان خۆت بنووسە یان «پڕکردنەوەی هێڵی» هەڵبژێرە")))
        self.sched = RowTable(SCHED_COLS, min_height=300)
        v.addWidget(self.sched)
        self.sched_warn = muted("")
        self.sched_warn.setStyleSheet("color:#b8860b;")
        self.sched.changed.connect(self._check_sched)
        v.addWidget(self.sched_warn)
        self.tabs.addTab(self._scroll(w), "خشتەی کاتی پەسەندکراو")

        # --- milestones
        w = QWidget()
        v = QVBoxLayout(w)
        v.addWidget(muted("قۆناغە سەرەکییەکان، پشکنینە پێویستەکان و وادەکان — لە سەنتەری ئاگادارییەکان پیشان دەدرێن."))
        self.ms = RowTable(MS_COLS, {"kind": list(labels.MILESTONE_KIND.values()), "done": ["نەخێر", "بەڵێ"]},
                           min_height=260)
        v.addWidget(self.ms)
        self.tabs.addTab(self._scroll(w), "قۆناغ و پشکنینەکان")

        # --- description
        w = QWidget()
        v = QVBoxLayout(w)
        v.addWidget(h2("وەسفی پڕۆژە (Project description)"))
        self.description = LongText(height=170)
        v.addWidget(self.description)
        v.addWidget(h2("تایبەتمەندییەکانی پڕۆژە (Project specifications)"))
        self.specifications = LongText(height=170)
        v.addWidget(self.specifications)
        self.tabs.addTab(self._scroll(w), "وەسف و تایبەتمەندی")

        # --- photos
        self.photos_holder = QWidget()
        self.photos_lay = QVBoxLayout(self.photos_holder)
        self.photo_panel = None
        self.tabs.addTab(self.photos_holder, "وێنەکانی پڕۆژە")

        for wdg in (self.name, self.project_number, self.contract_number, self.location, self.investor,
                    self.contractor, self.consultant, self.supervising_engineer, self.contract_value,
                    self.duration_days):
            wdg.textChanged.connect(self._mark)
        for wdg in (self.description, self.specifications):
            wdg.textChanged.connect(self._mark)
        for wdg in (self.project_type, self.status, self.currency, self.baseline_mode):
            wdg.currentIndexChanged.connect(self._mark)
        for wdg in (self.ext, self.sched, self.ms):
            wdg.changed.connect(self._mark)
        for wdg in (self.start_date, self.end_date):
            wdg.changed.connect(self._mark)

    @staticmethod
    def _scroll(w):
        s = QScrollArea()
        s.setWidgetResizable(True)
        w.setObjectName("Page")
        s.setWidget(w)
        return s

    def _mark(self, *_):
        if not getattr(self, "_loading", False):
            self.dirty = True

    def _dates_changed(self, *_):
        s, e = parse_date(self.start_date.get()), parse_date(self.end_date.get())
        if s and e and e > s and not getattr(self, "_loading", False):
            self.duration_days.set((e - s).days)
        ext = sum(int(r.get("days") or 0) for r in self.ext.get_rows()
                  if isinstance(r.get("days"), (int, float)))
        if e:
            self.revised.setText(f"کۆی درێژکردنەوە: {ext} ڕۆژ — بەرواری تەواوبوونی نوێکراوە: {e + timedelta(days=ext)}")
        else:
            self.revised.setText(f"کۆی درێژکردنەوە: {ext} ڕۆژ")

    def _gen_months(self):
        s, e = parse_date(self.start_date.get()), parse_date(self.end_date.get())
        if not s or not e or e <= s:
            error(self, "خشتەی کات", "سەرەتا بەرواری دەستپێکردن و تەواوبوونی گرێبەست بنووسە.")
            return
        ext = sum(int(r.get("days") or 0) for r in self.ext.get_rows() if isinstance(r.get("days"), (int, float)))
        e2 = e + timedelta(days=ext)
        existing = {r["month"]: r for r in self.sched.get_rows()}
        months = pg.months_between(s.strftime("%Y-%m"), e2.strftime("%Y-%m"))
        linear = ask(self, "خشتەی کات", f"{len(months)} مانگ دروست دەکرێت.\n\nبەهای پلان بە شێوەی هێڵی پڕبکرێتەوە؟ "
                                        "(دەتوانیت دواتر دەستکاری بکەیت — بەهاکانی ئێستا ناگۆڕدرێن)")
        rows = []
        total = (e2 - s).days
        for m in months:
            if m in existing:
                rows.append(existing[m])
                continue
            v = None
            if linear:
                v = round(max(0, min(1, (pg.month_end(m) - s).days / total)) * 100, 1)
            rows.append({"month": m, "planned_pct": v, "note": ""})
        self.sched.set_rows(rows)
        self._mark()
        self._check_sched()

    def _check_sched(self):
        rows = self.sched.get_rows()
        msgs = []
        last = -1.0
        import re
        for r in rows:
            m = str(r.get("month") or "")
            if not re.fullmatch(r"\d{4}-\d{2}", m):
                msgs.append(f"مانگی «{m}» دروست نییە (YYYY-MM)")
                continue
            v = r.get("planned_pct")
            if not isinstance(v, (int, float)):
                msgs.append(f"{m}: بەهای پلان ژمارە نییە")
                continue
            if v < last:
                msgs.append(f"{m}: پلانی کۆ لە مانگی پێشوو کەمترە")
            if v > 100:
                msgs.append(f"{m}: لە 100% زیاترە")
            last = v
        self.sched_warn.setText(" • ".join(msgs[:6]))
        return msgs

    def load(self, pid: int | None):
        self._loading = True
        self.pid = pid
        self.tabs.setCurrentIndex(0)
        p = self.db.get_project(pid) if pid else {}
        self.code.setText(p.get("code") or f"{self.db.next_project_code()} (دوای پاشەکەوت)")
        for k in ("name", "project_number", "contract_number", "location", "investor", "contractor",
                  "consultant", "supervising_engineer"):
            getattr(self, k).setText(p.get(k) or "")
        combo_set(self.project_type, p.get("project_type") or "")
        combo_set(self.status, p.get("status") or "active")
        combo_set(self.currency, p.get("currency") or "IQD")
        combo_set(self.baseline_mode, p.get("baseline_mode") or "table")
        self.contract_value.set(p.get("contract_value"))
        self.start_date.set(p.get("start_date"))
        self.end_date.set(p.get("end_date"))
        self.duration_days.set(p.get("duration_days"))
        self.description.set(p.get("description"))
        self.specifications.set(p.get("specifications"))
        self.ext.set_rows(self.db.list_extensions(pid) if pid else [])
        self.sched.set_rows(self.db.list_schedule(pid) if pid else [])
        ms = []
        for m in (self.db.list_milestones(pid) if pid else []):
            ms.append({**m, "kind": labels.MILESTONE_KIND.get(m["kind"], m["kind"]),
                       "done": "بەڵێ" if m["done"] else "نەخێر"})
        self.ms.set_rows(ms)
        self.header.setText(p.get("name") or "تۆمارکردنی پڕۆژەی نوێ — Add New Project")
        if pid:
            n = len(self.db.list_reports(pid))
            self.sub.setText(f"{p['code']} — تۆمارکراوە لە {p['created_at']} — دوایین گۆڕانکاری {p['updated_at']} — "
                             f"{n} ڕاپۆرتی مانگانە (گۆڕینی زانیاری پڕۆژە کار لە ڕاپۆرتە کۆنەکان ناکات)")
        else:
            self.sub.setText("خانەکانی * پێویستن. ناسنامەی پڕۆژە بە خۆکاری دەدرێت.")
        if self.photo_panel:
            self.photo_panel.setParent(None)
            self.photo_panel = None
        if pid:
            self.photo_panel = AttachmentPanel(self.app, "project", pid, pid)
            self.photos_lay.addWidget(self.photo_panel)
        else:
            self.photo_panel = muted("سەرەتا پڕۆژەکە پاشەکەوت بکە، پاشان وێنە زیاد بکە.")
            self.photos_lay.addWidget(self.photo_panel)
        self._dates_changed()
        self._check_sched()
        self._loading = False
        self.dirty = False

    def _revert(self):
        if self.dirty and not ask(self, "پاشگەزبوونەوە", "گۆڕانکارییە پاشەکەوتنەکراوەکان لادەبرێن؟"):
            return
        self.load(self.pid)

    def collect(self) -> dict:
        return {
            "name": self.name.text().strip(), "project_number": self.project_number.text().strip(),
            "contract_number": self.contract_number.text().strip(), "location": self.location.text().strip(),
            "project_type": combo_get(self.project_type) or "", "investor": self.investor.text().strip(),
            "contractor": self.contractor.text().strip(), "consultant": self.consultant.text().strip(),
            "supervising_engineer": self.supervising_engineer.text().strip(),
            "contract_value": self.contract_value.get(), "currency": combo_get(self.currency) or "IQD",
            "start_date": self.start_date.get(), "end_date": self.end_date.get(),
            "duration_days": int(self.duration_days.get()) if self.duration_days.get() is not None else None,
            "status": combo_get(self.status), "description": self.description.get(),
            "specifications": self.specifications.get(), "baseline_mode": combo_get(self.baseline_mode),
        }

    def save(self) -> bool:
        data = self.collect()
        if not data["name"]:
            error(self, "پاشەکەوتکردن", "ناوی پڕۆژە پێویستە.")
            self.tabs.setCurrentIndex(0)
            self.name.setFocus()
            return False
        if not (self.start_date.is_valid() and self.end_date.is_valid()):
            error(self, "پاشەکەوتکردن", "بەروارێکی نادروست هەیە (YYYY-MM-DD).")
            return False
        s, e = parse_date(data["start_date"]), parse_date(data["end_date"])
        if s and e and e < s:
            error(self, "پاشەکەوتکردن", "بەرواری تەواوبوون پێش بەرواری دەستپێکردنە.")
            return False
        msgs = self._check_sched()
        if msgs and not ask(self, "خشتەی کات", "تێبینی لە خشتەی کات:\n" + "\n".join(msgs[:8]) +
                            "\n\nڕیزە نادروستەکان پاشەکەوت ناکرێن. بەردەوام دەبیت؟"):
            return False
        try:
            if self.pid:
                self.db.update_project(self.pid, data)
            else:
                self.pid = self.db.create_project(data)
            ext_rows = [r for r in self.ext.get_rows() if isinstance(r.get("days"), (int, float))]
            self.db.replace_extensions(self.pid, ext_rows)
            import re
            sched = [r for r in self.sched.get_rows() if re.fullmatch(r"\d{4}-\d{2}", str(r.get("month") or ""))
                     and isinstance(r.get("planned_pct"), (int, float))]
            self.db.replace_schedule(self.pid, sched)
            self.db.exec("DELETE FROM milestones WHERE project_id=? AND deleted_at IS NULL", (self.pid,))
            for m in self.ms.get_rows():
                if not m.get("title"):
                    continue
                self.db.save_milestone({"project_id": self.pid, "title": m["title"],
                                        "kind": KIND_KU.get(m.get("kind"), "milestone"),
                                        "due_date": parse_date(m.get("due_date")) and str(parse_date(m["due_date"])),
                                        "done": 1 if m.get("done") == "بەڵێ" else 0, "notes": m.get("notes", "")})
        except Exception as ex:
            error(self, "پاشەکەوتکردن", f"هەڵە: {ex}")
            return False
        self.load(self.pid)
        self.app.status("پڕۆژە پاشەکەوت کرا ✓")
        return True

    def _new_report(self):
        if self.dirty or not self.pid:
            if not self.save():
                return
        self.app.new_report(self.pid)

    def can_leave(self) -> bool:
        if not self.dirty:
            return True
        if ask(self, "گۆڕانکاری پاشەکەوتنەکراو", "گۆڕانکارییەکانی ئەم پڕۆژەیە پاشەکەوت بکرێن؟"):
            return self.save()
        self.dirty = False
        return True


