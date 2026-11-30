"""Global search across projects, reports and warnings."""
from __future__ import annotations


def search(db, text: str, limit: int = 50) -> list[dict]:
    text = (text or "").strip()
    if not text:
        return []
    out = []
    for p in db.list_projects(text=text)[:limit]:
        out.append({"type": "project", "id": p["id"], "title": f"{p['code']} — {p['name']}",
                    "detail": " | ".join(x for x in (p["project_number"], p["contract_number"],
                                                     p["contractor"], p["investor"], p["location"]) if x)})
    for r in db.list_reports(text=text)[:limit]:
        out.append({"type": "report", "id": r["id"], "title": f"{r['report_number']} — {r['project_name']}",
                    "detail": f"مانگ: {r['month']} | {r['engineer'] or ''}"})
    for w in db.list_warnings(text=text)[:limit]:
        out.append({"type": "warning", "id": w["id"], "title": f"{w['warning_no']} — {w['subject']}",
                    "detail": f"{w['project_name']} | {w['warning_date'] or ''}"})
    return out
