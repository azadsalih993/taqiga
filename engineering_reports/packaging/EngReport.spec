# PyInstaller spec — build with:  pyinstaller --noconfirm --clean packaging/EngReport.spec
# Produces dist/EngReport/EngReport.exe (folder version, used by the installer)
# and, with ONEFILE=1 in the environment, dist/EngReport-Portable.exe (single file).
import os
from pathlib import Path

ROOT = Path(SPECPATH).parent
ONEFILE = os.environ.get("ONEFILE") == "1"

from PyInstaller.utils.hooks import collect_data_files  # noqa: E402

# bundled fonts/icons + python-docx's default template (package data)
datas = [(str(ROOT / "engreport" / "resources"), "engreport/resources")] + collect_data_files("docx")
hidden = ["PySide6.QtSvg", "PySide6.QtPdf", "PIL.Image", "docx", "lxml.etree", "lxml._elementpath"]
try:
    import win32com  # noqa: F401  (optional: MS Word automation for TOC update / PDF)
    hidden += ["win32com.client", "pythoncom", "pywintypes"]
except ImportError:
    pass

excludes = ["tkinter", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtQml",
            "PySide6.QtQuick", "PySide6.Qt3DCore", "PySide6.QtMultimedia", "PySide6.QtBluetooth",
            "PySide6.QtCharts", "PySide6.QtDataVisualization", "PySide6.QtNetworkAuth", "matplotlib",
            "numpy", "pandas", "scipy", "IPython", "pytest"]

a = Analysis([str(ROOT / "main.py")], pathex=[str(ROOT)], datas=datas, hiddenimports=hidden,
             excludes=excludes, noarchive=False,
             module_collection_mode={"docx": "pyz+py"})  # docx resolves files relative to its own folders
pyz = PYZ(a.pure)

common = dict(name="EngReport-Portable" if ONEFILE else "EngReport", icon=str(ROOT / "packaging" / "app.ico"),
              version=str(ROOT / "packaging" / "version_info.txt"), console=False, upx=False,
              debug=False, strip=False)

if ONEFILE:
    exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], runtime_tmpdir=None, **common)
else:
    exe = EXE(pyz, a.scripts, [], exclude_binaries=True, **common)
    coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="EngReport")
