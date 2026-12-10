@echo off
rem Launches wowFishing. Creates .venv and installs requirements on first run
rem (or whenever requirements.txt changes). Extra args go to main.py, e.g.:
rem     run.bat --dry-run
rem     run.bat --log-level DEBUG
setlocal
cd /d "%~dp0"

set "VENV_PY=.venv\Scripts\python.exe"
set "REQ_STAMP=.venv\requirements.installed"

if not exist "%VENV_PY%" (
    echo [run] Creating .venv ...
    where py >nul 2>nul
    if %errorlevel%==0 ( py -3 -m venv .venv ) else ( python -m venv .venv )
    if not exist "%VENV_PY%" (
        echo [run] ERROR: could not create .venv - is Python 3.11+ installed and on PATH?
        exit /b 1
    )
    if exist "%REQ_STAMP%" del "%REQ_STAMP%"
)

fc /b requirements.txt "%REQ_STAMP%" >nul 2>nul
if errorlevel 1 (
    echo [run] Installing requirements ...
    "%VENV_PY%" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo [run] ERROR: pip install failed.
        exit /b 1
    )
    copy /y requirements.txt "%REQ_STAMP%" >nul
)

echo [run] Starting wowFishing  (ctrl+alt+f = start/stop, ctrl+alt+q = quit)
"%VENV_PY%" main.py %*
exit /b %errorlevel%
