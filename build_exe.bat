@echo off
chcp 65001 >nul
REM ============================================================
REM  دروستکردنی ConstructionLab.exe + فایلی دامەزراندن (Setup)
REM  پێویستی:  Python 3.10+  (python.org — Add to PATH)
REM  ئارەزوومەندانە: Inno Setup 6 بۆ دروستکردنی Setup.exe
REM ============================================================
cd /d %~dp0
if not exist .venv python -m venv .venv
call .venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements-dev.txt || goto :err

echo.
echo === 1/3  Tests ===
python -m pytest tests -q || goto :err

echo.
echo === 2/3  PyInstaller ===
pyinstaller --noconfirm --clean packaging\ConstructionLab.spec || goto :err
copy /y start_lan_server.bat dist\ConstructionLab\ >nul

echo.
echo === 3/3  Installer (Inno Setup) ===
set ISCC="%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if exist %ISCC% (
  %ISCC% packaging\installer.iss || goto :err
  echo Setup: dist\ConstructionLab-Setup-1.1.0.exe
) else (
  echo Inno Setup not found - skipping installer. Portable folder is ready.
)
echo.
echo DONE:  dist\ConstructionLab\ConstructionLab.exe
pause
exit /b 0
:err
echo.
echo BUILD FAILED
pause
exit /b 1
