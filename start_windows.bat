@echo off
REM کردنەوەی بەرنامە بەبێ exe (بۆ ماوەی پەرەپێدان)
cd /d %~dp0
if not exist .venv ( python -m venv .venv & .venv\Scripts\pip install -r requirements.txt )
.venv\Scripts\python run.py %*
