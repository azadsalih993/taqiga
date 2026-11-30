@echo off
chcp 65001 >nul
REM ===================================================================
REM  Build EngReport.exe + installer on Windows
REM  Requires: Python 3.11+ (python.org, tick "Add to PATH")
REM  Optional: Inno Setup 6 (https://jrsoftware.org) for the Setup.exe
REM ===================================================================
cd /d %~dp0
if not exist .venv python -m venv .venv
call .venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements-dev.txt || goto :err

echo === 1/5 Tests ===
python -m pytest tests -q || goto :err

echo === 2/5 PyInstaller (folder) ===
pyinstaller --noconfirm --clean packaging\EngReport.spec || goto :err

echo === 3/5 Self-test of the built EXE ===
start "" /wait dist\EngReport\EngReport.exe --selftest --selftest-out build\selftest
if errorlevel 1 goto :err
type build\selftest\selftest.txt

echo === 4/5 Portable single-file EXE ===
set ONEFILE=1
pyinstaller --noconfirm packaging\EngReport.spec || goto :err
set ONEFILE=

echo === 5/5 Installer (Inno Setup) ===
set ISCC="%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if exist %ISCC% (
  %ISCC% packaging\installer.iss || goto :err
) else (
  echo Inno Setup not found - skipping installer.
)
echo.
echo DONE:
echo   dist\EngReport\EngReport.exe        (program folder)
echo   dist\EngReport-Portable.exe         (single file, no installation)
echo   dist\EngReport-Setup-1.0.0.exe      (installer, if Inno Setup is installed)
pause
exit /b 0
:err
echo BUILD FAILED
pause
exit /b 1
