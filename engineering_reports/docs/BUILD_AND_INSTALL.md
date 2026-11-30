# Build & Installation Instructions

## A. Install (end user)
| File | Use |
|---|---|
| `EngReport-Setup-1.0.0.exe` | Installer: Start-menu + optional desktop shortcut. No admin rights needed (per-user install). |
| `EngReport-Portable.exe` | Single file, no installation (first start takes a few seconds while it unpacks). |
| `EngReport-1.0.0-folder.zip` | Portable folder version; unzip and run `EngReport.exe` (fastest start). |

Requirements: Windows 10 or 11 (64-bit). Python is **not** required.
Optional: Microsoft Word (for automatic table-of-contents page numbers and best-quality PDF) or LibreOffice.

User data: `%APPDATA%\EngReportSystem` (database `engreport.db`, `files\` attachments, `backups\`, `logs\`).
Updating or uninstalling the program never deletes this folder.
USB/portable mode: create an empty `portable.txt` next to the EXE → data is stored in `EngReportData\` beside it.

Verify an installation at any time (uses a temporary folder, never the real data):
```
EngReport.exe --selftest --selftest-out C:\Temp\engreport-selftest
```
Result: `selftest.txt` (PASSED/FAILED per feature), sample Word/PDF reports and screenshots.

## B. Automatic build on GitHub (no local tools needed)
Workflow `.github/workflows/build-engreport-windows.yml` runs on every push that changes `engineering_reports/`:
1. runs the full test-suite on Windows,
2. builds `EngReport.exe` with PyInstaller and runs its `--selftest`,
3. builds `EngReport-Portable.exe` and runs its `--selftest`,
4. builds the Inno Setup installer.

Download: GitHub → **Actions** → *Build EngReport (Windows)* → latest run → **Artifacts**
(`EngReport-Windows-Setup`, `EngReport-Windows-Portable`, `EngReport-selftest-results`).
It can also be started manually with **Run workflow**.

## C. Build locally on Windows
1. Install Python 3.11+ from python.org (tick *Add python.exe to PATH*).
2. Optional: Inno Setup 6 (https://jrsoftware.org/isinfo.php) for the installer.
3. Double-click `build_exe.bat` in `engineering_reports\`. It creates a virtual environment, installs
   `requirements-dev.txt`, runs the tests, builds the EXE, runs the self-test, builds the portable EXE and the installer.

Outputs in `dist\`: `EngReport\EngReport.exe`, `EngReport-Portable.exe`, `EngReport-Setup-1.0.0.exe`.

## D. Run from source (developers)
```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
python main.py                 # start the application
python -m pytest tests -q      # 26 tests: core, Word export, GUI
python main.py --selftest      # end-to-end self test
python tools\make_template.py  # regenerate docs\template\Monthly_Report_Template.docx
python packaging\make_icon.py  # regenerate the icons
```

## E. Project layout
```
main.py                      entry point (--selftest, --data DIR)
engreport/
  db.py                      SQLite schema, migrations, data access (soft delete, recycle bin)
  numbering.py               REP-YYYY-NNN numbering (unique, never reused)
  progress.py                progress calculation & schedule-based classification
  attachments.py             file storage, EXIF orientation, quality-preserving export
  export_docx.py             Word reports (complete / full with appendices / history & comparison)
  docx_rtl.py                RTL/OOXML helpers (bidi paragraphs, RTL tables, fields, schema order)
  export_pdf.py              PDF: MS Word → LibreOffice → built-in Qt renderer
  charts.py                  charts shared by the UI and the Word export
  backup.py                  ZIP backup / verify / restore / daily auto-backup
  notifications.py search.py labels.py sections.py
  selftest.py sample.py      built-in end-to-end test (temporary data only)
  ui/                        PySide6 interface (main window + 12 sections)
  resources/                 app icon, bundled Noto Arabic fonts (OFL)
packaging/                   PyInstaller spec, Inno Setup script, icon, version info
tests/                       pytest suite
docs/                        user guide, database structure, template, samples
```
