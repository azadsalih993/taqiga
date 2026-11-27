# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec — دروستکردنی exe:   pyinstaller packaging/ConstructionLab.spec
import os
ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))

a = Analysis(
    [os.path.join(ROOT, "run.py")],
    pathex=[ROOT],
    datas=[(os.path.join(ROOT, "web"), "web")],
    hiddenimports=[
        "server.api.core", "server.api.catalog", "server.api.reports", "server.api.analytics",
        "server.api.backup_api", "server.api.cases", "server.api.extras",
        "qrcode", "qrcode.image.svg", "openpyxl", "pypdf", "docx",
    ],
    excludes=["tkinter", "matplotlib", "numpy", "pandas", "PIL.ImageQt", "pytest"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="ConstructionLab",
    console=False,
    icon=os.path.join(SPECPATH, "app.ico"),
    version=os.path.join(SPECPATH, "version_info.txt") if os.name == "nt" else None,
)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="ConstructionLab")
