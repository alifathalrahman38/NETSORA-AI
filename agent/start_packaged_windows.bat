@echo off
setlocal
cd /d "%~dp0"
if not exist "NETSORA-Agent.exe" (
  echo NETSORA-Agent.exe is missing. Extract the complete ZIP folder first.
  pause
  exit /b 1
)
echo Starting NETSORA AI Windows Agent...
echo Local health endpoint: http://127.0.0.1:8765/health
echo Keep this window open while using NETSORA.
echo Do NOT expose port 8765 or MikroTik management ports to the Internet.
"NETSORA-Agent.exe"
echo.
echo NETSORA Agent stopped. Review any error shown above.
pause
