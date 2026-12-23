@echo off
setlocal
cd /d "%~dp0.."
set PYTHONUTF8=1
where py >nul 2>nul
if errorlevel 1 goto trypython
py -3.14 -c "import sys" >nul 2>nul
if errorlevel 1 goto trypy3
py -3.14 scripts\run_tests.py %*
exit /b %errorlevel%
:trypy3
py -3 scripts\run_tests.py %*
exit /b %errorlevel%
:trypython
where python >nul 2>nul
if errorlevel 1 goto nopython
python scripts\run_tests.py %*
exit /b %errorlevel%
:nopython
echo Python not found. Install Python 3.10+ and retry.
exit /b 2