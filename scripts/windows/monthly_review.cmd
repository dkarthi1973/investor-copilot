@echo off
rem ======================================================================
rem  Headless monthly review - no Claude Code needed. Schedule (one line, in cmd):
rem   schtasks /Create /SC MONTHLY /D 1 /ST 08:00 /TN "InvestorCopilot Monthly" /TR "\"C:\work\investor-copilot\scripts\windows\monthly_review.cmd\""
rem  Uses the newest workbook in data\input: ingest -> Screener -> AMFI -> rules -> Claude API -> reports.
rem ======================================================================
setlocal
cd /d "%~dp0..\.."
set PYTHONUTF8=1
if not exist data\output mkdir data\output
rem  Use .venv if it exists, otherwise system Python (same lookup order as setup.cmd)
set "PY="
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
if not defined PY where py >nul 2>&1 && set "PY=py -3"
if not defined PY where python >nul 2>&1 && set "PY=python"
if not defined PY (echo Python not found on PATH. & exit /b 1)
%PY% -m investor.cli run-all latest --llm > "data\output\monthly_last_run.log" 2>&1
type "data\output\monthly_last_run.log"
endlocal
