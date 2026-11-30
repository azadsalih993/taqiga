"""Sample data for INTERNAL TESTING ONLY (used by the test-suite and the
``--selftest`` command, always in a temporary database).  It is never
inserted into the user's real database."""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

from . import attachments


def make_image(path: Path, w: int, h: int, color=(70, 110, 160), label: str = "") -> Path:
    im = Image.new("RGB", (w, h), color)
    d = ImageDraw.Draw(im)
    for i in range(0, w, 80):
        d.line([(i, 0), (i - h // 2, h)], fill=(min(255, color[0] + 40), min(255, color[1] + 40), 200), width=6)
    d.rectangle([w * 0.25, h * 0.35, w * 0.75, h * 0.9], outline=(255, 255, 255), width=8)
    d.text((30, 30), label or f"{w}x{h}", fill=(255, 255, 255))
    im.save(path, quality=95)
    return path


def make_pdf(path: Path, pages: int = 2) -> Path:
    from PySide6.QtCore import QMarginsF, QRectF, Qt
    from PySide6.QtGui import QFont, QPageLayout, QPageSize, QPainter, QPdfWriter
    from .qt_runtime import ensure_gui
    ensure_gui()
    wr = QPdfWriter(str(path))
    wr.setPageLayout(QPageLayout(QPageSize(QPageSize.A4), QPageLayout.Portrait, QMarginsF(15, 15, 15, 15)))
    p = QPainter(wr)
    f = QFont("Noto Sans Arabic")
    f.setPointSize(16)
    p.setFont(f)
    for i in range(pages):
        if i:
            wr.newPage()
        p.drawText(QRectF(0, 0, wr.width(), 2000), Qt.AlignCenter,
                   f"نووسراوی فەرمی — پەڕەی {i + 1}\nOfficial letter page {i + 1}")
        p.drawRect(QRectF(200, 2500, wr.width() - 400, 3000))
    p.end()
    return path


def build(db, workdir: Path) -> dict:
    """Create one sample project with three monthly reports."""
    workdir.mkdir(parents=True, exist_ok=True)
    pid = db.create_project({
        "name": "پڕۆژەی تاقیکردنەوە — کۆمەڵگەی نیشتەجێبوونی نموونەیی",
        "project_number": "TEST-001", "contract_number": "C-TEST-2026/01",
        "location": "سلێمانی — ڕێگای کەرکووک", "project_type": "نیشتەجێبوون (Residential)",
        "investor": "کۆمپانیای وەبەرهێنانی نموونە", "contractor": "کۆمپانیای جێبەجێکاری نموونە",
        "consultant": "نووسینگەی ڕاوێژکاری نموونە", "supervising_engineer": "ئەندازیاری تاقیکردنەوە",
        "contract_value": 12500000000, "currency": "IQD", "start_date": "2026-01-01",
        "end_date": "2026-12-31", "duration_days": 364, "status": "active",
        "description": "دروستکردنی ٤ باڵەخانەی نیشتەجێبوون بە ١٢ نهۆم.\n- ژێرخانی ئاو و ئاوەڕۆ\n- ڕێگای ناوخۆ",
        "specifications": "پێکهاتەی کۆنکریتی بەهێزکراو C30، پاڵپشتی بوومەلەرزە.",
        "baseline_mode": "table",
    })
    db.replace_schedule(pid, [{"month": f"2026-{m:02d}", "planned_pct": v} for m, v in
                              [(1, 5), (2, 12), (3, 20), (4, 30), (5, 40), (6, 50), (7, 60), (8, 70),
                               (9, 78), (10, 86), (11, 94), (12, 100)]])
    db.replace_extensions(pid, [{"days": 45, "approval_date": "2026-03-15", "reference": "No. 123",
                                 "reason": "گۆڕانکاری لە نەخشەی بنچینە"}])
    proj_img = make_image(workdir / "project.jpg", 2400, 1600, (40, 80, 130), "PROJECT")
    attachments.add_file(db, proj_img, "project", pid, pid, caption="وێنەی گشتی پڕۆژە")
    rids = []
    for m, actual in ((1, 4.5), (2, 10.0), (3, 15.0)):
        rid = db.create_report(pid, f"2026-{m:02d}", {
            "report_date": f"2026-{m:02d}-28", "engineer": "ئەندازیاری تاقیکردنەوە",
            "summary_general": f"کارەکان لە مانگی {m} بەردەوام بوون.",
            "summary_status": "جێبەجێکردنی کۆنکریتی بنچینە.",
            "summary_developments": "- تەواوبوونی هەڵکەندن\n- دەستپێکردنی کۆنکریت",
            "summary_assessment": "پێشکەوتن کەمێک دواکەوتووە.",
            "actual_pct": actual, "prev_pct": 0 if m == 1 else None,
            "quality_inspection": "پشکنینی کیوبی کۆنکریت: 32 MPa — سەرکەوتوو",
            "quality_safety": "پێویستە کڵاوی سەلامەتی بەکاربهێنرێت.",
            "rec_engineer": "زیادکردنی ژمارەی کرێکاران.",
            "final_condition": "مامناوەند", "final_on_schedule": "partly",
            "final_critical": "دواکەوتنی گەیاندنی ئاسن.",
            "final_remarks": "پێویستە بەدواداچوون بکرێت.",
        })
        db.set_items(rid, "completed", [
            {"description": "هەڵکەندنی بنچینە", "location": "باڵەخانەی A", "quantity": 1250, "unit": "m³",
             "percent": 100, "date": f"2026-{m:02d}-10", "remarks": "بەپێی نەخشە"},
            {"description": "کۆنکریتی ڕێخۆشکەر", "location": "باڵەخانەی A", "quantity": 85.5, "unit": "m³",
             "percent": 100, "date": f"2026-{m:02d}-20", "remarks": "C15"},
        ])
        db.set_items(rid, "ongoing", [{"activity": "بەستنی ئاسنی بنچینە", "location": "باڵەخانەی B",
                                       "status": "لە جێبەجێکردندایە", "percent": 60, "notes": "—"}])
        db.set_items(rid, "delays", [{"problem": "دواکەوتنی گەیاندنی ئاسن", "date": f"2026-{m:02d}-05",
                                      "responsible": "جێبەجێکار", "reason": "کێشەی بازاڕ",
                                      "effect": "٢ هەفتە دواکەوتن", "solution": "دابینکەری دووەم",
                                      "action": "نووسراو بۆ جێبەجێکار", "followup": "کراوەیە"}])
        db.set_items(rid, "plan", [{"activity": "کۆنکریتی بنچینە", "quantity": 400, "unit": "m³",
                                    "percent": 8, "resources": "پەمپی کۆنکریت، ٢٠ کرێکار",
                                    "date": f"2026-{m + 1:02d}-25"}])
        for k in range(3):
            img = make_image(workdir / f"r{m}_{k}.jpg", 3000 if k != 1 else 1200, 2000 if k != 1 else 1800,
                             (60 + 30 * k, 100, 140), f"M{m}-{k}")
            attachments.add_file(db, img, "report", rid, pid, category="progress_photo",
                                 caption=f"کاری بنچینە — وێنەی {k + 1}", location="باڵەخانەی A",
                                 activity="کۆنکریت", description="وەسفی وێنە")
        pdf = make_pdf(workdir / f"letter{m}.pdf", 2)
        attachments.add_file(db, pdf, "report", rid, pid, category="letter", description="نووسراوی فەرمی")
        wid = db.save_warning({"project_id": pid, "report_id": rid, "warning_no": f"W-{m:02d}",
                               "warning_date": f"2026-{m:02d}-12", "subject": "دواکەوتنی کار",
                               "recipient": "کۆمپانیای جێبەجێکار", "description": "ئاگادارکردنەوە بۆ خێراکردن",
                               "corrective_action": "زیادکردنی کرێکار", "deadline": f"2026-{m:02d}-26",
                               "response_status": "responded" if m < 3 else "pending"})
        attachments.add_file(db, pdf, "warning", wid, pid, category="letter", description="نووسراوی ئاگادارکردنەوە")
        rids.append(rid)
    db.save_milestone({"project_id": pid, "title": "پشکنینی ئاسنی بنچینە", "kind": "inspection",
                       "due_date": "2026-04-05", "done": 0, "notes": ""})
    return {"project_id": pid, "report_ids": rids}
