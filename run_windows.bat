@echo off
cd /d %~dp0
if not exist .venv\Scripts\python.exe (
 echo Run install_windows.bat first.
 pause
 exit /b 1
)
start "Current Mirror Lab" http://127.0.0.1:5000
.venv\Scripts\python.exe app.py
pause
