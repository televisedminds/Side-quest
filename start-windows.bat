@echo off
cd /d %~dp0
echo Starting VALEV v7 local engine...
py server.py 2>nul || python server.py 2>nul || python3 server.py
echo.
echo If nothing started: install Python from https://www.python.org/downloads/
echo (tick "Add Python to PATH" during install), then run this again.
pause
