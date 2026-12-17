@echo off
setlocal
cd /d "%~dp0"

where py >nul 2>&1
if not errorlevel 1 (
  py -3 src\bootstrap.py
  goto after
)
where python >nul 2>&1
if not errorlevel 1 (
  python src\bootstrap.py
  goto after
)
echo Python 3 is missing.
echo Install it from https://www.python.org/downloads/ and tick "Add python.exe to PATH".
pause
exit /b 1

:after
if errorlevel 1 pause
