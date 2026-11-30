from __future__ import annotations

from datetime import date

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QGridLayout, QHBoxLayout, QListWidget, QListWidgetItem, QScrollArea,
                               QVBoxLayout, QWidget)

from .. import labels, notifications
from .. import progress as pg
from ..charts import ChartWidget
from . import theme
from .icons import icon
from .widgets import StatCard, card, h2, muted

ACTION_KU = {"create": "زیادکرا", "update": "نوێکرایەوە", "delete": "سڕایەوە", "restore": "گەڕێندرایەوە",
             "export": "هەناردەکرا", "duplicate": "کۆپیکرا", "renumber": "ژمارە گۆڕدرا", "purge": "بە یەکجاری سڕایەوە"}
ENTITY_KU = {"project": "پڕۆژە", "report": "ڕاپۆرت", "warning": "ئاگادارکردنەوە", "attachment": "هاوپێچ",
             "milestone": "قۆناغ"}


class Page(QWidget):
    title = ""

    def __init__(self, app):
        super().__init__()
        self.app = app
        self.db = app.db
        self.setObjectName("Page")

    def refresh(self):
        pass


class DashboardPage(Page):
    title = "داشبۆرد — Dashboard"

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
        lay.setSpacing(14)

        g = QGridLayout()
        g.setSpacing(12)
        specs = [
            ("total", "کۆی پڕۆژە تۆمارکراوەکان", theme.PRIMARY, "projects", lambda: app.goto("projects")),
            ("active", "پڕۆژە چالاکەکان", theme.ACCENT, "progress", lambda: app.goto("projects", status="active")),
            ("completed", "پڕۆژە تەواوبووەکان", theme.BLUE, "check", lambda: app.goto("projects", status="completed")),
            ("suspended", "پڕۆژە ڕاگیراوەکان", theme.GRAY, "archive", lambda: app.goto("projects", status="suspended")),
            ("attention", "پڕۆژەی پێویست بە سەرنج", theme.RED, "warning", lambda: app.goto("progress")),
            ("reports", "کۆی ڕاپۆرتە مانگانەکان", theme.PRIMARY, "reports", lambda: app.goto("reports")),
            ("awaiting", "ڕاپۆرتی چاوەڕوانی پەسەندکردن", theme.YELLOW, "edit",
             lambda: app.goto("reports", status="submitted")),
            ("open_warn", "ئاگادارکردنەوەی چارەسەرنەکراو", "#c0392b", "bell", lambda: app.goto("warnings")),
        ]
        self.cards = {}
        for i, (k, lab, col, ic, fn) in enumerate(specs):
            c = StatCard(lab, col, ic)
            c.clicked.connect(fn)
            self.cards[k] = c
            g.addWidget(c, i // 4, i % 4)
        lay.addLayout(g)

        row = QHBoxLayout()
        row.setSpacing(12)
        f, l = card()
        l.addWidget(h2("پێشکەوتنی پڕۆژەکان: کرداری بەرامبەر پلان"))
        l.addWidget(muted("ڕەنگ بەپێی بەراورد لەگەڵ خشتەی پەسەندکراو: سەوز = بەپێی خشتە، زەرد = دواکەوتنی کەم، "
                          "سوور = دواکەوتنی جددی، شین = تەواوبووە، خۆڵەمێشی = خشتەی پەسەندکراو نییە. "
                          "هێڵی تاریک = پلان."))
        self.bars = ChartWidget("hbars", min_h=280)
        l.addWidget(self.bars)
        row.addWidget(f, 3)
        f2, l2 = card()
        l2.addWidget(h2("دۆخی پڕۆژەکان"))
        self.donut = ChartWidget("donut", min_h=220)
        l2.addWidget(self.donut)
        l2.addWidget(h2("ڕاپۆرتی مانگانە — ١٢ مانگی ڕابردوو"))
        self.monthly = QListWidget()
        self.monthly.setMaximumHeight(170)
        l2.addWidget(self.monthly)
        row.addWidget(f2, 2)
        lay.addLayout(row)

        row2 = QHBoxLayout()
        row2.setSpacing(12)
        f3, l3 = card()
        l3.addWidget(h2("ئاگادارییەکان و وادە نزیکەکان"))
        self.notes = QListWidget()
        self.notes.setMinimumHeight(240)
        self.notes.itemDoubleClicked.connect(lambda it: app.open_target(it.data(Qt.UserRole)))
        l3.addWidget(self.notes)
        row2.addWidget(f3, 3)
        f4, l4 = card()
        l4.addWidget(h2("دوایین نوێکارییەکان"))
        self.recent = QListWidget()
        self.recent.itemDoubleClicked.connect(self._open_recent)
        l4.addWidget(self.recent)
        row2.addWidget(f4, 2)
        lay.addLayout(row2)

    def _open_recent(self, it):
        ent, eid = it.data(Qt.UserRole)
        if ent == "report" and self.db.get_report(eid) and not self.db.get_report(eid)["deleted_at"]:
            self.app.open_report(eid)
        elif ent == "project" and self.db.get_project(eid) and not self.db.get_project(eid)["deleted_at"]:
            self.app.open_project(eid)

    def refresh(self):
        db = self.db
        projects = db.list_projects()
        cnt = lambda s: sum(1 for p in projects if p["status"] == s)  # noqa: E731
        statuses = {p["id"]: pg.project_status(db, p["id"]) for p in projects}
        attention = sum(1 for p in projects if p["status"] == "active" and statuses[p["id"]]
                        and statuses[p["id"]].status in (pg.RED, pg.YELLOW))
        reps = db.list_reports()
        self.cards["total"].set(len(projects))
        self.cards["active"].set(cnt("active"))
        self.cards["completed"].set(cnt("completed"))
        self.cards["suspended"].set(cnt("suspended"))
        self.cards["attention"].set(attention)
        self.cards["reports"].set(len(reps))
        self.cards["awaiting"].set(sum(1 for r in reps if r["status"] == "submitted"))
        self.cards["open_warn"].set(sum(1 for w in db.list_warnings()
                                        if w["response_status"] not in ("resolved",)))

        rows = []
        for p in projects:
            st = statuses[p["id"]]
            if st is None or p["status"] in ("cancelled",):
                continue
            rows.append((p["name"], st.planned, st.actual, st.color))
        rows.sort(key=lambda r: (r[2] is None, -(r[2] or 0)))
        self.bars.setMinimumHeight(max(200, 40 * min(len(rows), 12) + 20))
        self.bars.set_data(rows[:12])

        by_cls = {k: 0 for k in (pg.GREEN, pg.YELLOW, pg.RED, pg.BLUE, pg.GRAY)}
        for p in projects:
            st = statuses[p["id"]]
            by_cls[st.status if st else pg.GRAY] += 1
        self.donut.set_data([(pg.STATUS_SHORT[k], v, pg.STATUS_COLORS[k]) for k, v in by_cls.items()])

        self.monthly.clear()
        today = date.today().strftime("%Y-%m")
        counts = {}
        for r in reps:
            counts[r["month"]] = counts.get(r["month"], 0) + 1
        active_n = max(1, cnt("active"))
        for m in reversed(pg.months_between(pg.add_months(today, -11), today)):
            n = counts.get(m, 0)
            bar = "█" * min(20, n) if n else "—"
            it = QListWidgetItem(f"{labels.month_label(m, False)}:  {n} ڕاپۆرت   {bar}")
            if n >= active_n:
                it.setForeground(Qt.darkGreen)
            self.monthly.addItem(it)

        self.notes.clear()
        colors = {"danger": theme.RED, "warning": "#b8860b", "info": theme.ACCENT}
        ic_name = {"danger": "warning", "warning": "bell", "info": "bell"}
        notes = notifications.compute(db)
        for n in notes[:40]:
            it = QListWidgetItem(icon(ic_name[n["level"]], colors[n["level"]]), f"{n['title']}\n{n['detail']}")
            it.setData(Qt.UserRole, n["target"])
            it.setForeground(Qt.black)
            self.notes.addItem(it)
        if not notes:
            self.notes.addItem("هیچ ئاگادارییەک نییە ✓")
        self.app.set_badge(len(notes))

        self.recent.clear()
        for a in db.recent_activity(20):
            t = f"{ENTITY_KU.get(a['entity'], a['entity'])} {ACTION_KU.get(a['action'], a['action'])}"
            det = a["details"] or ""
            it = QListWidgetItem(f"{t}: {det}\n{a['project_name'] or ''} — {a['ts']}")
            it.setData(Qt.UserRole, (a["entity"], a["entity_id"]))
            self.recent.addItem(it)
        if self.recent.count() == 0:
            self.recent.addItem("هێشتا هیچ چالاکییەک نییە — بە زیادکردنی پڕۆژەیەک دەست پێبکە.")
