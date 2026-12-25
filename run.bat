@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if %ERRORLEVEL%==0 (
  py -3 run.py %*
) else (
  python run.py %*
)
if errorlevel 1 (
  echo.
  echo The studio did not start. Install Python 3.11 or later from https://www.python.org/downloads/ and try again.
  pause
)
