@echo off
rem  Health check of the whole local setup:  scripts\windows\doctor.cmd
setlocal
chcp 65001 >nul
cd /d "%~dp0..\.."
rem  Use .venv if it exists, otherwise system Python (same lookup order as setup.cmd)
set "PY="
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
if not defined PY where py >nul 2>&1 && set "PY=py -3"
if not defined PY where python >nul 2>&1 && set "PY=python"
if not defined PY (echo Python not found on PATH. & pause & exit /b 1)
set PYTHONUTF8=1
%PY% scripts\windows\winsetup.py doctor
pause
endlocal
