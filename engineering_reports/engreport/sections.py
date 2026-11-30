"""Column definitions of the unlimited-row tables of a monthly report.
(key, Kurdish header, English header, kind, width-cm-in-Word)"""
from __future__ import annotations

from . import labels

COMPLETED_COLS = [
    ("description", "وەسفی کار", "Work description", "text", 4.4),
    ("location", "شوێن", "Location", "text", 2.2),
    ("quantity", "بڕ", "Quantity", "number", 1.6),
    ("unit", "یەکەی پێوان", "Unit", "text", 1.5),
    ("percent", "ڕێژەی تەواوبوون %", "Completion %", "pct", 1.8),
    ("date", "بەرواری جێبەجێکردن", "Execution date", "date", 2.2),
    ("remarks", "تێبینی تەکنیکی", "Technical remarks", "text", 3.3),
]
ONGOING_COLS = [
    ("activity", "چالاکی ئێستا", "Current activity", "text", 4.6),
    ("location", "شوێنی کار", "Work location", "text", 2.6),
    ("status", "دۆخی جێبەجێکردن", "Execution status", "choice:exec", 2.6),
    ("percent", "ڕێژەی پێشکەوتن %", "Progress %", "pct", 2.0),
    ("notes", "تێبینی تەکنیکی", "Technical observations", "text", 5.2),
]
DELAY_COLS = [
    ("problem", "وەسفی کێشە", "Problem description", "text", 0),
    ("date", "بەرواری دەستنیشانکردن", "Date identified", "date", 0),
    ("responsible", "لایەنی بەرپرسیار", "Responsible party", "text", 0),
    ("reason", "هۆکاری دواکەوتن", "Reason for delay", "text", 0),
    ("effect", "کاریگەری لەسەر پڕۆژە", "Effect on the project", "text", 0),
    ("solution", "چارەسەری پێشنیارکراو", "Proposed solution", "text", 0),
    ("action", "کرداری پێویست", "Required action", "text", 0),
    ("followup", "دۆخی بەدواداچوون", "Follow-up status", "choice:followup", 0),
]
PLAN_COLS = [
    ("activity", "چالاکی پلانکراو", "Planned activity", "text", 4.6),
    ("quantity", "بڕی چاوەڕوانکراو", "Expected quantity", "number", 2.0),
    ("unit", "یەکە", "Unit", "text", 1.5),
    ("percent", "ڕێژەی پێشکەوتنی چاوەڕوانکراو %", "Expected progress %", "pct", 2.2),
    ("resources", "سەرچاوە پێویستەکان", "Required resources", "text", 4.3),
    ("date", "بەرواری تەواوبوونی چاوەڕوانکراو", "Expected completion", "date", 2.4),
]

SECTION_COLS = {"completed": COMPLETED_COLS, "ongoing": ONGOING_COLS, "delays": DELAY_COLS, "plan": PLAN_COLS}

CHOICES = {"exec": labels.EXEC_STATUS, "followup": labels.FOLLOWUP_STATUS}

SUMMARY_FIELDS = [
    ("summary_general", "دۆخی گشتی پڕۆژە", "General project situation"),
    ("summary_status", "دۆخی ئێستای جێبەجێکردن", "Current implementation status"),
    ("summary_developments", "گرنگترین پێشهاتەکانی ئەم مانگە", "Important developments during the month"),
    ("summary_assessment", "هەڵسەنگاندنی گشتی", "Overall assessment"),
]
QUALITY_FIELDS = [
    ("quality_inspection", "ئەنجامی پشکنینەکانی جۆری", "Quality inspection results"),
    ("quality_violations", "سەرپێچییە تەکنیکییەکان", "Technical violations"),
    ("quality_materials", "تێبینییەکانی کەرەستە", "Material observations"),
    ("quality_safety", "تێبینییەکانی سەلامەتی", "Safety observations"),
    ("quality_corrective", "کردارە چاکسازییەکان", "Corrective actions"),
]
REC_FIELDS = [
    ("rec_engineer", "ڕاسپاردەکانی ئەندازیار", "Engineer recommendations"),
    ("rec_decisions", "بڕیارە پێویستەکان لە بەڕێوەبەرایەتی", "Decisions required from management"),
    ("rec_requests", "داواکارییەکان لە بەڕێوەبەرایەتی", "Requests to the Directorate"),
    ("rec_approvals", "ڕەزامەندییە پێویستەکان", "Required approvals"),
]
FINAL_FIELDS = [
    ("final_condition", "دۆخی گشتی پڕۆژە", "Overall project condition"),
    ("final_on_schedule", "ئایا پڕۆژە بەپێی خشتەی کات دەڕوات؟", "Progressing according to schedule?"),
    ("final_critical", "کێشە هەستیارەکان", "Critical issues"),
    ("final_remarks", "تێبینی کۆتایی ئەندازیاری", "Final engineering remarks"),
]
