@echo off
REM Run from source (needs Python 3.11+). First run installs the dependencies.
cd /d %~dp0
if not exist .venv (python -m venv .venv && call .venv\Scripts\activate && pip install -r requirements.txt) else call .venv\Scripts\activate
start "" pythonw main.py
