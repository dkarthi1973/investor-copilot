@echo off
rem  Shortcut for the investor CLI from any cmd window, without activating the venv:
rem     scripts\windows\cli.cmd health
rem     scripts\windows\cli.cmd stock PRILI
rem     scripts\windows\cli.cmd report --llm
setlocal
chcp 65001 >nul
cd /d "%~dp0..\.."
set PYTHONUTF8=1
rem  Use .venv if it exists, otherwise system Python (same lookup order as setup.cmd)
set "PY="
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
if not defined PY where py >nul 2>&1 && set "PY=py -3"
if not defined PY where python >nul 2>&1 && set "PY=python"
if not defined PY (echo Python not found on PATH. & exit /b 1)
%PY% -m investor.cli %*
endlocal
