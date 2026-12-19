@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Agent environment is missing. Run setup_windows.bat first.
  pause
  exit /b 1
)
echo Starting NETSORA AI Local Agent...
echo Local-only address: http://127.0.0.1:8765
echo Do not configure port forwarding for this Agent.
".venv\Scripts\python.exe" netsora_agent.py
echo.
echo NETSORA Agent stopped.
pause
