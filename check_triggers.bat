@echo off
rem ============================================================
rem  check_triggers.bat - trigger build check for lni map
rem  Usage:
rem    check_triggers.bat                 - default map path
rem    check_triggers.bat C:\path\to\map  - custom map path
rem    check_triggers.bat --selftest      - parser selftest
rem  Report: <map>_check_report.txt (next to the map folder)
rem  Read-only: no files of the map are modified.
rem ============================================================
setlocal enabledelayedexpansion
cd /d "%~dp0"

set MAP=%~1
if "%MAP%"=="" set MAP=C:\AgentLetta\LOWWWWNEWEX

rem -- selftest mode
if "%MAP%"=="--selftest" (
    python tool_cjass_check.py --selftest
    echo.
    pause
    exit /b %errorlevel%
)

rem -- python present?
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] python not found in PATH. Install Python 3 and retry.
    pause
    exit /b 2
)

if not exist "%MAP%" (
    echo [ERROR] map folder not found: %MAP%
    echo Usage: check_triggers.bat "C:\path\to\lni-map"
    pause
    exit /b 2
)

echo === Trigger build check ===
echo Map: %MAP%
echo.

python tool_trigger_check.py "%MAP%" --report "%~dp0check_report_last.txt"
set RC=%errorlevel%
echo.
if "%RC%"=="0" (
    echo [OK] no critical problems. Editor should open the map.
) else (
    echo [FAIL] errors found - fix the FIRST error of each file, then rerun.
)
echo Report copy: check_report_last.txt
echo.
pause
exit /b %RC%
