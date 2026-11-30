"""Kurdish (Sorani) labels shared by the interface and the reports."""
from __future__ import annotations

MONTHS_KU = ["کانونی دووەم", "شوبات", "ئازار", "نیسان", "ئایار", "حوزەیران",
             "تەممووز", "ئاب", "ئەیلوول", "تشرینی یەکەم", "تشرینی دووەم", "کانونی یەکەم"]
MONTHS_EN = ["January", "February", "March", "April", "May", "June", "July", "August",
             "September", "October", "November", "December"]

PROJECT_STATUS = {
    "not_started": "دەستی پێنەکردووە",
    "active": "چالاک (لە جێبەجێکردندایە)",
    "suspended": "ڕاگیراو",
    "completed": "تەواوبووە",
    "cancelled": "هەڵوەشاوەتەوە",
}
PROJECT_STATUS_EN = {"not_started": "Not started", "active": "Active", "suspended": "Suspended",
                     "completed": "Completed", "cancelled": "Cancelled"}

PROJECT_TYPES = ["نیشتەجێبوون (Residential)", "بازرگانی (Commercial)", "پیشەسازی (Industrial)",
                 "گەشتیاری (Tourism)", "تەندروستی (Health)", "پەروەردە (Education)",
                 "کشتوکاڵ (Agriculture)", "ژێرخان (Infrastructure)", "وەرزشی (Sports)",
                 "تێکەڵ (Mixed-use)", "هی تر (Other)"]

REPORT_STATUS = {"draft": "ڕەشنووس", "submitted": "نێردراوە — چاوەڕوانی پەسەندکردن", "approved": "پەسەندکراوە"}

WARNING_STATUS = {"pending": "چاوەڕوانی وەڵام", "responded": "وەڵام دراوەتەوە",
                  "resolved": "چارەسەرکراوە", "escalated": "بەرزکراوەتەوە"}

FOLLOWUP_STATUS = ["کراوەیە", "لە چارەسەرکردندایە", "چارەسەرکراوە", "بەرزکراوەتەوە"]
EXEC_STATUS = ["لە جێبەجێکردندایە", "بەپێی پلان", "دواکەوتووە", "ڕاگیراوە", "نزیکی تەواوبوونە"]

ON_SCHEDULE = {"yes": "بەڵێ — بەپێی خشتەی کات", "partly": "بەشێوەیەکی بەشەکی",
               "no": "نەخێر — دواکەوتووە", "": "—"}

MILESTONE_KIND = {"milestone": "قۆناغی سەرەکی (Milestone)", "inspection": "پشکنین (Inspection)",
                  "deadline": "وادە (Deadline)"}

PLACEMENT = {"inline": "لەناو ڕاپۆرت (بەشی بەڵگەی وێنەیی)", "appendix": "لە پاشکۆی جیاواز"}
PHOTO_LAYOUT = {"grid2": "دوو وێنە لە هەر ڕیزێک", "large": "یەک وێنەی گەورە لە هەر ڕیزێک",
                "medium": "یەک وێنەی مامناوەند لە هەر ڕیزێک"}


def month_label(month: str, english: bool = True) -> str:
    if not month or len(month) < 7:
        return month or ""
    y, m = int(month[:4]), int(month[5:7])
    s = f"{MONTHS_KU[m - 1]} {y}"
    if english:
        s += f" ({MONTHS_EN[m - 1]} {y})"
    return s


def fmt_pct(v, digits: int = 2) -> str:
    if v is None or v == "":
        return "—"
    try:
        return f"{float(v):.{digits}f}%"
    except (TypeError, ValueError):
        return str(v)


def fmt_signed(v, digits: int = 2) -> str:
    if v is None:
        return "—"
    return f"{v:+.{digits}f}%"


def fmt_money(v, currency: str = "IQD") -> str:
    if v in (None, ""):
        return "—"
    try:
        return f"{float(v):,.0f} {currency or ''}".strip()
    except (TypeError, ValueError):
        return str(v)
