@echo off
rem ======================================================================
rem  Start the stack (Command Prompt).
rem      scripts\windows\start.cmd              API + Streamlit + Claude Code
rem      scripts\windows\start.cmd noclaude     API + Streamlit only
rem      scripts\windows\start.cmd noui         API + Claude Code only
rem ======================================================================
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0..\.."
if not exist ".env" (echo Run scripts\windows\setup.cmd first. & exit /b 1)

rem Use .venv if it exists, otherwise system Python (same lookup order as setup.cmd)
set "PY="
if exist ".venv\Scripts\activate.bat" call .venv\Scripts\activate.bat && set "PY=python"
if not defined PY where py >nul 2>&1 && set "PY=py -3"
if not defined PY where python >nul 2>&1 && set "PY=python"
if not defined PY (echo Python not found on PATH. & exit /b 1)

rem Only WEBHOOK_TOKEN goes into the environment. Screener credentials stay in .env,
rem read by Python, so Claude's shell can never print them.
set "WEBHOOK_TOKEN="
for /f "usebackq tokens=1,* delims==" %%A in (".env") do (
    if /i "%%A"=="WEBHOOK_TOKEN" set "WEBHOOK_TOKEN=%%B"
)
if not defined WEBHOOK_TOKEN (echo WEBHOOK_TOKEN missing in .env - run setup.cmd & exit /b 1)
set PYTHONUTF8=1

start "Investor API :8000" cmd /k "%PY% -m uvicorn api.main:app --port 8000 --reload"
echo FastAPI    -^> http://localhost:8000/docs

if /i not "%~1"=="noui" (
    start "Investor UI :8501" cmd /k "%PY% -m streamlit run app\streamlit_app.py"
    echo Streamlit  -^> http://localhost:8501
)

if /i "%~1"=="noclaude" goto :done
timeout /t 3 /nobreak >nul
rem The skills run "python -m investor.cli", so "python" on PATH must have the packages
echo.
echo Starting Claude Code as agent "portfolio-analyst". Type /investor-report for a full review.
echo.
claude
:done
endlocal
