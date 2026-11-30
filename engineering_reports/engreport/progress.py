"""Progress calculation engine.

All values are cumulative percentages (0-100) unless stated otherwise.

Planned progress comes ONLY from the approved baseline of the project:
* ``table``  – the monthly planned-progress schedule entered by the engineer
               (values between two entries are interpolated linearly),
* ``linear`` – an explicit choice to plan linearly between the contract start
               and the (extended) completion date,
* or a value typed in the report itself (overrides the baseline).
If none exists, the project is *not classified* (gray) — it is never marked
"delayed" without comparing with an approved schedule.
"""
from __future__ import annotations

import calendar
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

GREEN, YELLOW, RED, BLUE, GRAY = "on_track", "attention", "delayed", "completed", "unclassified"

STATUS_COLORS = {
    GREEN: "#1e9e5a",
    YELLOW: "#e0a800",
    RED: "#d64545",
    BLUE: "#2f6fdb",
    GRAY: "#8a94a6",
}

STATUS_LABELS = {
    GREEN: "بەپێی خشتەی کات (On schedule)",
    YELLOW: "دواکەوتنی کەم — پێویستی بە سەرنجە (Minor delay)",
    RED: "دواکەوتنی جددی (Serious delay)",
    BLUE: "تەواوبووە (Completed)",
    GRAY: "پۆلێن نەکراوە — خشتەی پەسەندکراو نییە (No baseline)",
}

STATUS_SHORT = {
    GREEN: "بەپێی خشتە",
    YELLOW: "پێویستی بە سەرنجە",
    RED: "دواکەوتووە",
    BLUE: "تەواوبووە",
    GRAY: "پۆلێن نەکراوە",
}


def parse_date(s) -> date | None:
    if not s:
        return None
    if isinstance(s, date):
        return s
    for f in ("%Y-%m-%d", "%Y/%m/%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(str(s)[:10], f).date()
        except ValueError:
            pass
    return None


def month_end(month: str) -> date:
    y, m = int(month[:4]), int(month[5:7])
    return date(y, m, calendar.monthrange(y, m)[1])


def month_start(month: str) -> date:
    return date(int(month[:4]), int(month[5:7]), 1)


def add_months(month: str, n: int) -> str:
    y, m = int(month[:4]), int(month[5:7])
    t = y * 12 + (m - 1) + n
    return f"{t // 12:04d}-{t % 12 + 1:02d}"


def months_between(a: str, b: str) -> list[str]:
    out, cur = [], a
    while cur <= b and len(out) < 600:
        out.append(cur)
        cur = add_months(cur, 1)
    return out


def revised_end(project: dict, extension_days: int) -> date | None:
    end = parse_date(project.get("end_date"))
    if end is None:
        start = parse_date(project.get("start_date"))
        if start and project.get("duration_days"):
            end = start + timedelta(days=int(project["duration_days"]))
    if end is None:
        return None
    return end + timedelta(days=int(extension_days or 0))


def planned_from_baseline(project: dict, schedule: list[dict], month: str,
                          extension_days: int = 0) -> tuple[float | None, str]:
    """Planned cumulative % at the end of ``month``; returns (value, source)."""
    mode = project.get("baseline_mode") or "table"
    if mode == "linear":
        start = parse_date(project.get("start_date"))
        end = revised_end(project, extension_days)
        if not start or not end or end <= start:
            return None, "none"
        t = month_end(month)
        frac = (t - start).days / (end - start).days
        return round(max(0.0, min(1.0, frac)) * 100, 2), "linear"
    if mode == "table" and schedule:
        pts = sorted((s["month"], float(s["planned_pct"])) for s in schedule)
        for m, v in pts:
            if m == month:
                return v, "schedule"
        if month < pts[0][0]:
            # before the first planned month: interpolate from 0 at contract start
            return 0.0, "schedule"
        if month > pts[-1][0]:
            return pts[-1][1], "schedule"
        for (m1, v1), (m2, v2) in zip(pts, pts[1:]):
            if m1 < month < m2:
                span = len(months_between(m1, m2)) - 1
                k = len(months_between(m1, month)) - 1
                return round(v1 + (v2 - v1) * k / span, 2), "interpolated"
    return None, "none"


@dataclass
class Progress:
    month: str
    planned: float | None = None          # planned cumulative %
    planned_source: str = "none"          # report | schedule | interpolated | linear | none
    planned_prev: float | None = None     # planned cumulative at previous month
    planned_month: float | None = None    # planned progress for this month
    actual: float | None = None           # actual cumulative % (current)
    previous: float = 0.0                 # actual cumulative at end of previous report
    previous_source: str = "opening"      # previous_report | opening
    monthly: float | None = None          # achieved during the month
    variance: float | None = None         # actual - planned
    remaining_work: float | None = None
    spi: float | None = None              # actual / planned
    elapsed_pct: float | None = None      # time elapsed of (revised) contract duration
    remaining_days: int | None = None
    revised_end: date | None = None
    total_days: int | None = None
    status: str = GRAY
    reasons: list[str] = field(default_factory=list)

    @property
    def color(self) -> str:
        return STATUS_COLORS[self.status]

    @property
    def label(self) -> str:
        return STATUS_LABELS[self.status]


def _num(v) -> float | None:
    if v is None or v == "":
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def compute(project: dict, report: dict, schedule: list[dict], previous_report: dict | None,
            extension_days: int = 0, minor: float = 5.0, serious: float = 10.0,
            as_of: date | None = None) -> Progress:
    month = report["month"]
    p = Progress(month=month)

    planned = _num(report.get("planned_pct"))
    if planned is not None:
        p.planned, p.planned_source = planned, "report"
    else:
        p.planned, p.planned_source = planned_from_baseline(project, schedule, month, extension_days)
    prev_month = add_months(month, -1)
    if previous_report and _num(previous_report.get("planned_pct")) is not None \
            and previous_report["month"] == prev_month:
        p.planned_prev = _num(previous_report["planned_pct"])
    else:
        p.planned_prev, _ = planned_from_baseline(project, schedule, prev_month, extension_days)
    if p.planned is not None and p.planned_prev is not None:
        p.planned_month = round(p.planned - p.planned_prev, 2)

    if previous_report is not None and _num(previous_report.get("actual_pct")) is not None:
        p.previous, p.previous_source = _num(previous_report["actual_pct"]), "previous_report"
    else:
        p.previous, p.previous_source = _num(report.get("prev_pct")) or 0.0, "opening"

    p.actual = _num(report.get("actual_pct"))
    if p.actual is not None:
        p.monthly = round(p.actual - p.previous, 2)
        p.remaining_work = round(max(0.0, 100.0 - p.actual), 2)
        if p.planned is not None:
            p.variance = round(p.actual - p.planned, 2)
            if p.planned > 0:
                p.spi = round(p.actual / p.planned, 3)

    start = parse_date(project.get("start_date"))
    p.revised_end = revised_end(project, extension_days)
    ref = as_of or parse_date(report.get("report_date")) or month_end(month)
    if start and p.revised_end and p.revised_end > start:
        p.total_days = (p.revised_end - start).days
        p.elapsed_pct = round(max(0.0, min(100.0, (ref - start).days / p.total_days * 100)), 1)
        p.remaining_days = (p.revised_end - ref).days

    # --- classification -------------------------------------------------
    if project.get("status") == "completed" or (p.actual is not None and p.actual >= 100):
        p.status = BLUE
        p.reasons.append("کارەکان بە تەواوی جێبەجێکراون")
    elif p.actual is None:
        p.status = GRAY
        p.reasons.append("ڕێژەی پێشکەوتنی کرداری تۆمار نەکراوە")
    elif p.planned is None:
        p.status = GRAY
        p.reasons.append("خشتەی کاتی پەسەندکراو (پلانی پێشکەوتن) بۆ ئەم پڕۆژەیە تۆمار نەکراوە")
    else:
        if p.variance >= -minor:
            p.status = GREEN
        elif p.variance >= -serious:
            p.status = YELLOW
            p.reasons.append(f"جیاوازی {p.variance:+.2f}% لە پلانی پەسەندکراو")
        else:
            p.status = RED
            p.reasons.append(f"جیاوازی {p.variance:+.2f}% لە پلانی پەسەندکراو")
        if p.remaining_days is not None and p.remaining_days < 0 and p.actual < 100:
            p.status = RED
            p.reasons.append(f"ماوەی گرێبەست (لەگەڵ درێژکردنەوەکان) {-p.remaining_days} ڕۆژ تێپەڕیوە")
    return p


def compute_for_report(db, report_id: int, as_of: date | None = None) -> Progress:
    r = db.get_report(report_id)
    proj = db.get_project(r["project_id"])
    return compute(proj, r, db.list_schedule(proj["id"]), db.previous_report(proj["id"], r["month"]),
                   db.total_extension_days(proj["id"]), db.get_float("minor_delay_threshold", 5),
                   db.get_float("serious_delay_threshold", 10), as_of)


def project_history(db, pid: int) -> list[tuple[dict, Progress]]:
    reps = [r for r in db.list_reports(pid)]
    reps.sort(key=lambda r: r["month"])
    proj = db.get_project(pid)
    sched = db.list_schedule(pid)
    ext = db.total_extension_days(pid)
    minor, serious = db.get_float("minor_delay_threshold", 5), db.get_float("serious_delay_threshold", 10)
    out, prev = [], None
    for r in reps:
        out.append((r, compute(proj, r, sched, prev, ext, minor, serious)))
        prev = r
    return out


def project_status(db, pid: int) -> Progress | None:
    """Status based on the latest report of the project (None if no report)."""
    hist = project_history(db, pid)
    if not hist:
        proj = db.get_project(pid)
        if proj and proj["status"] == "completed":
            p = Progress(month="")
            p.status = BLUE
            return p
        return None
    return hist[-1][1]
