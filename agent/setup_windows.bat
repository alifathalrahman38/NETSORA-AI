@echo off
setlocal
cd /d "%~dp0"
echo ==========================================
echo NETSORA AI - Windows Agent Setup
echo ==========================================
where py >nul 2>nul
if errorlevel 1 (
  echo Python launcher was not found.
  echo Install Python 3.11 or newer from https://www.python.org/downloads/windows/
  echo During setup, enable "Add Python to PATH".
  pause
  exit /b 1
)
py -3.11 --version
if errorlevel 1 (
  echo Python 3.11 is required. Install it, then run this file again.
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  py -3.11 -m venv .venv
  if errorlevel 1 goto failed
)
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto failed
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
echo.
echo Base Agent dependencies installed.
echo Optional SNMPv3 dependencies can be installed with:
echo .venv\Scripts\python.exe -m pip install -r requirements-snmpv3.txt
echo.
echo Setup complete. Double-click start_windows.bat to run the local Agent.
pause
exit /b 0
:failed
echo.
echo Setup failed. Check your Internet connection and Python installation.
pause
exit /b 1
