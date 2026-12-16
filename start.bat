@echo off
title shelf - close this window to stop
cd /d "%~dp0"
python server.py --transport http --port 8787 --no-window --open-browser
pause
