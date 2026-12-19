@echo off
setlocal
echo Checking NETSORA Local Agent health...
where curl >nul 2>nul
if errorlevel 1 (
  echo curl was not found. Open http://127.0.0.1:8765/health in your browser.
  pause
  exit /b 1
)
curl --fail --silent --show-error http://127.0.0.1:8765/health
if errorlevel 1 (
  echo.
  echo Agent is not responding. Start it with start_windows.bat.
  pause
  exit /b 1
)
echo.
echo Agent health check completed.
pause
