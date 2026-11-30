"""Internal notification centre (computed live from the data)."""
from __future__ import annotations

from datetime import date

from . import progress as pg

DANGER, WARNING, INFO = "danger", "warning", "info"
LEVEL_ORDER = {DANGER: 0, WARNING: 1, INFO: 2}


def _n(key, level, kind, title, detail, project_id=None, target=None, when=None):
    return {"key": key, "level": level, "kind": kind, "title": title, "detail": detail,
            "project_id": project_id, "target": target, "date": when}


def compute(db, today: date | None = None, include_dismissed: bool = False) -> list[dict]:
    today = today or date.today()
    out: list[dict] = []
    try:
        warn_days = int(db.get_setting("deadline_warning_days") or 30)
    except ValueError:
        warn_days = 30
    try:
        due_day = int(db.get_setting("report_due_day") or 10)
    except ValueError:
        due_day = 10

    projects = db.list_projects()
    for p in projects:
        pid = p["id"]
        active = p["status"] == "active"
        ext = db.total_extension_days(pid)
        end = pg.revised_end(p, ext)
        # contract deadlines
        if active and end:
            left = (end - today).days
            if left < 0:
                out.append(_n(f"deadline-passed-{pid}-{end}", DANGER, "deadline",
                              f"ماوەی گرێبەست تێپەڕیوە: {p['name']}",
                              f"کۆتایی (لەگەڵ درێژکردنەوە): {end} — {-left} ڕۆژ تێپەڕیوە",
                              pid, ("project", pid), end))
            elif left <= warn_days:
                out.append(_n(f"deadline-near-{pid}-{end}", WARNING, "deadline",
                              f"کۆتایی گرێبەست نزیکە: {p['name']}",
                              f"{left} ڕۆژ ماوە ({end})", pid, ("project", pid), end))
        # missing monthly reports
        if active:
            start = pg.parse_date(p.get("start_date"))
            last_due = pg.add_months(today.strftime("%Y-%m"), -1 if today.day > due_day else -2)
            first = start.strftime("%Y-%m") if start else last_due
            first = max(first, pg.add_months(last_due, -11))
            have = {r["month"] for r in db.list_reports(pid)}
            if first <= last_due:
                missing = [m for m in pg.months_between(first, last_due) if m not in have]
                if missing:
                    out.append(_n(f"missing-{pid}-{','.join(missing)}", WARNING, "missing_report",
                                  f"ڕاپۆرتی مانگانە نەنووسراوە: {p['name']}",
                                  "مانگەکان: " + "، ".join(missing), pid, ("new_report", pid),
                                  pg.month_end(missing[-1])))
        # delayed projects (only when compared with an approved baseline)
        st = pg.project_status(db, pid)
        if st and active and st.status in (pg.RED, pg.YELLOW):
            out.append(_n(f"delay-{pid}-{st.month}-{st.status}", DANGER if st.status == pg.RED else WARNING,
                          "delayed", f"{pg.STATUS_SHORT[st.status]}: {p['name']}",
                          f"ڕاپۆرتی {st.month}: پلان {st.planned:.1f}% — کرداری {st.actual:.1f}%"
                          + (" — " + st.reasons[-1] if st.reasons else ""),
                          pid, ("progress", pid), pg.month_end(st.month)))

    # warnings & pending responses
    for w in db.list_warnings():
        if w["response_status"] in ("resolved", "closed"):
            continue
        dl = pg.parse_date(w["deadline"])
        label = f"{w['warning_no'] or ''} — {w['subject'] or ''}"
        if w["response_status"] == "pending":
            if dl and dl < today:
                out.append(_n(f"warn-overdue-{w['id']}", DANGER, "warning",
                              f"وەڵامی ئاگادارکردنەوە دواکەوتووە: {label}",
                              f"{w['project_name']} — دوا وادە {dl}", w["project_id"], ("warning", w["id"]), dl))
            elif dl and (dl - today).days <= 7:
                out.append(_n(f"warn-near-{w['id']}", WARNING, "warning",
                              f"وادەی وەڵامی ئاگادارکردنەوە نزیکە: {label}",
                              f"{w['project_name']} — دوا وادە {dl}", w["project_id"], ("warning", w["id"]), dl))
            else:
                out.append(_n(f"warn-pending-{w['id']}", INFO, "pending",
                              f"چاوەڕوانی وەڵام: {label}", w["project_name"], w["project_id"],
                              ("warning", w["id"]), dl))
        else:  # responded but not resolved
            out.append(_n(f"warn-open-{w['id']}-{w['response_status']}", INFO, "warning",
                          f"ئاگادارکردنەوەی چارەسەرنەکراو: {label}", w["project_name"],
                          w["project_id"], ("warning", w["id"]), dl))

    # inspections & milestones
    for m in db.list_milestones(include_done=False):
        dd = pg.parse_date(m["due_date"])
        if not dd:
            continue
        left = (dd - today).days
        horizon = 14 if m["kind"] == "inspection" else warn_days
        kind_ku = {"inspection": "پشکنینی پێویست", "milestone": "قۆناغی سەرەکی",
                   "deadline": "وادە"}.get(m["kind"], "قۆناغ")
        if left < 0:
            out.append(_n(f"ms-over-{m['id']}", DANGER, m["kind"], f"{kind_ku} دواکەوتووە: {m['title']}",
                          f"{m['project_name']} — {dd}", m["project_id"], ("project", m["project_id"]), dd))
        elif left <= horizon:
            out.append(_n(f"ms-near-{m['id']}", WARNING if left <= 7 else INFO, m["kind"],
                          f"{kind_ku} نزیکە: {m['title']}", f"{m['project_name']} — {dd} ({left} ڕۆژ)",
                          m["project_id"], ("project", m["project_id"]), dd))

    # reports awaiting approval
    for r in db.list_reports(status="submitted"):
        out.append(_n(f"approval-{r['id']}", INFO, "approval",
                      f"ڕاپۆرت چاوەڕوانی پەسەندکردنە: {r['report_number']}",
                      f"{r['project_name']} — {r['month']}", r["project_id"], ("report", r["id"])))

    if not include_dismissed:
        gone = db.dismissed()
        out = [n for n in out if n["key"] not in gone]
    out.sort(key=lambda n: (LEVEL_ORDER[n["level"]], str(n["date"] or "9999")))
    return out
