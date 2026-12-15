@echo off
rem Test mode: listens to your game's sound and reports splashes. Presses NO keys.
cd /d "%~dp0"
set WOWFISHING_NO_PAUSE=1
title wowFishing - Test Detection
wowFishing.exe --test-mode
echo.
pause
