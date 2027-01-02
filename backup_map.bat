@echo off
rem ============================================================
rem  backup_map.bat - full snapshot of the lni map folder into
rem  <map>_backups\<stamp>[_label]  (engine: tool_map_backup.py).
rem  Make a backup BEFORE any repair or re-run.
rem  Usage:
rem    backup_map.bat                 - default map (target from configs/transfer_config.json)
rem    backup_map.bat C:\path\to\map  - custom lni map folder
rem    backup_map.bat --selftest      - engine selftest
rem ============================================================
setlocal enabledelayedexpansion
cd /d "%~dp0"

set MAP=%~1
if not "%MAP%"=="" goto :map_ready
for /f "usebackq delims=" %%A in (`python -c "import json;print(json.load(open('configs/transfer_config.json',encoding='utf-8'))['target'])" 2^>nul`) do set "MAP=%%A"
if "%MAP%"=="" set "MAP=%~dp0..\..\LOWWWW222"
:map_ready
if not "%MAP%"=="" set "MAP=%MAP:/=\%"


if "%MAP%"=="--selftest" (
    python tool_map_backup.py --selftest
    echo.
    rem -- !errorlevel!: %errorlevel% inside a block expands BEFORE the block runs
    pause
    exit /b !errorlevel!
)

python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] python not found in PATH. Install Python 3 and retry.
    pause
    exit /b 2
)

if not exist "%MAP%" (
    echo [ERROR] map folder not found: %MAP%
    echo Usage: backup_map.bat "C:\path\to\lni-map"
    pause
    exit /b 2
)

set "LB="
set /p LB=Label for this backup (Enter = none):
echo.
python tool_map_backup.py "%MAP%" backup --label "%LB%"
set RC=%errorlevel%
echo.
echo exit code: %RC%
pause
exit /b %RC%
