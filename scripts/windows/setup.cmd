@echo off
rem ======================================================================
rem  Investor Copilot - one-time setup (Command Prompt). Double-click or:
rem      scripts\windows\setup.cmd
rem  Safe to re-run.
rem
rem  Virtual environment is DISABLED for now: packages go into your
rem  system Python. To enable it later, change USE_VENV=0 to USE_VENV=1.
rem ======================================================================
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0..\.."

set "USE_VENV=0"

echo.
echo == Python
set "PY="
where py >nul 2>&1 && set "PY=py -3"
if not defined PY where python >nul 2>&1 && set "PY=python"
if not defined PY (echo   [FAIL] Python not found on PATH & goto :end)
%PY% -c "import sys; sys.exit(0 if sys.version_info >= (3,11) else 1)"
if errorlevel 1 (echo   [FAIL] Python 3.11+ required & goto :end)
for /f "delims=" %%V in ('%PY% -c "import sys;print(sys.version.split()[0])"') do echo   [OK]   Python %%V

if "%USE_VENV%"=="1" (
    echo.
    echo == Virtual environment
    if not exist ".venv\Scripts\python.exe" (
        %PY% -m venv .venv || (echo   [FAIL] venv creation failed & goto :end)
        echo   [OK]   created .venv
    ) else (
        echo   [OK]   .venv exists
    )
    set "PY=.venv\Scripts\python.exe"
) else (
    echo   [OK]   using system Python - no virtual environment
)

echo.
echo == Packages
%PY% -m pip install --upgrade pip -q
%PY% -m pip install -r requirements.txt -q
if errorlevel 1 (echo   [FAIL] pip install failed - check proxy / internet & goto :end)
echo   [OK]   packages installed

set PYTHONUTF8=1
%PY% scripts\windows\winsetup.py setup

:end
echo.
pause
endlocal