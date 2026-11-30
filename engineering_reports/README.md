# سیستەمی چاودێری پڕۆژە ئەندازیارییەکان و ڕاپۆرتی مانگانە
**Engineering Project Monitoring & Monthly Reporting System** — v1.0.0
بەڕێوەبەرایەتی وەبەرهێنانی سلێمانی — Sulaymaniyah Investment Directorate

Offline Windows desktop application (Python + PySide6 + SQLite + python-docx) for managing engineering
projects, monthly progress reports, warnings, site photographs and attachments, with official RTL Kurdish
Microsoft Word (and PDF) reports.

![Dashboard](docs/samples/screenshot_dashboard.png)

| | |
|---|---|
| User guide (Kurdish) | [docs/USER_GUIDE.md](docs/USER_GUIDE.md) |
| Build & installation | [docs/BUILD_AND_INSTALL.md](docs/BUILD_AND_INSTALL.md) |
| Database structure | [docs/DATABASE.md](docs/DATABASE.md) |
| Word report template | [docs/template/Monthly_Report_Template.docx](docs/template/Monthly_Report_Template.docx) |
| Sample report pages (internal TEST project) | [docs/samples/sample_report_pages.png](docs/samples/sample_report_pages.png) |

**Download the Windows EXE:** GitHub → Actions → *Build EngReport (Windows)* → Artifacts.
**Build yourself:** run `build_exe.bat` on Windows. **Run from source:** `pip install -r requirements.txt && python main.py`.

Main features: dashboard with charts and notifications · permanent project profiles with extensions, approved
baseline schedule, milestones and photos · monthly reports (sections A–K) with autosave, unlimited-row tables,
duplication of the previous month · automatic progress engine with schedule-based colour classification ·
attachments with photo metadata · automatic unique numbering `REP-YYYY-NNN` (authorised override) · report
archive, comparison of two months · three Word exports + PDF · global search & filters · backup/restore,
recycle bin, daily auto-backup · `--selftest` end-to-end verification.

Sample data (`engreport/sample.py`) is used only by tests and `--selftest`, always in a temporary folder —
it is never written to the user's database.
