@echo off
rem Starts wowFishing. Press Ctrl+Alt+F in the game to start/stop fishing, Ctrl+Alt+Q to quit.
cd /d "%~dp0"
set WOWFISHING_NO_PAUSE=1
title wowFishing
wowFishing.exe
echo.
pause
