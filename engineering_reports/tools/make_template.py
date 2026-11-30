"""Regenerates docs/template/Monthly_Report_Template.docx — the official report
layout with every field shown as a [placeholder].  Uses a temporary database."""
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from engreport import export_docx, paths  # noqa: E402
from engreport.qt_runtime import ensure_gui  # noqa: E402

ensure_gui()
paths.set_data_dir(tempfile.mkdtemp())
from engreport.db import Database  # noqa: E402
from engreport.sections import SECTION_COLS  # noqa: E402

db = Database()
ph = lambda k: f"[{k}]"  # noqa: E731
pid = db.create_project({k: ph(k) for k in ("name", "project_number", "contract_number", "location", "project_type",
                                            "investor", "contractor", "consultant", "supervising_engineer",
                                            "description", "specifications")})
rid = db.create_report(pid, "2026-01", {
    **{k: ph(k) for k in ("engineer", "summary_general", "summary_status", "summary_developments",
                          "summary_assessment", "quality_inspection", "quality_violations", "quality_materials",
                          "quality_safety", "quality_corrective", "rec_engineer", "rec_decisions", "rec_requests",
                          "rec_approvals", "final_condition", "final_critical", "final_remarks", "supervisor_name",
                          "approver_name")},
    "report_date": "YYYY-MM-DD", "prep_date": "YYYY-MM-DD"}, number="REP-YYYY-NNN")
for sec, cols in SECTION_COLS.items():
    db.set_items(rid, sec, [{c[0]: ph(c[2]) for c in cols}])
out = ROOT / "docs" / "template" / "Monthly_Report_Template.docx"
export_docx.build_report(db, rid, out)
print(out)
