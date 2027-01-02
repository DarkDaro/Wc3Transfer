@echo off
rem ============================================================
rem  restore_map.bat - restore the lni map from a backup stamp
rem  or from a source folder (clone map / stage backup).
rem  Interactive: shows a plan first; writes only after confirm;
rem  keeps an undo point in ^<map^>_backups\undo_^<stamp^>.
rem  Restores ADD/OVERWRITE only - nothing is deleted from the map.
rem  Usage:
rem    restore_map.bat                 - default map (target from configs/transfer_config.json)
rem    restore_map.bat C:\path\to\map  - custom lni map folder
rem ============================================================
setlocal enabledelayedexpansion
cd /d "%~dp0"

set MAP=%~1
if not "%MAP%"=="" goto :map_ready
for /f "usebackq delims=" %%A in (`python -c "import json;print(json.load(open('configs/transfer_config.json',encoding='utf-8'))['target'])" 2^>nul`) do set "MAP=%%A"
if "%MAP%"=="" set "MAP=%~dp0..\..\LOWWWW222"
:map_ready
if not "%MAP%"=="" set "MAP=%MAP:/=\%"


python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] python not found in PATH. Install Python 3 and retry.
    pause
    exit /b 2
)

if not exist "%MAP%" (
    echo [ERROR] map folder not found: %MAP%
    echo Usage: restore_map.bat "C:\path\to\lni-map"
    pause
    exit /b 2
)

echo Sources: backup stamps in ^<map^>_backups, or a folder path
echo (clone map, stage backup ^<config^>_work\transfer_backup\code).
echo.
python tool_map_backup.py "%MAP%" restore
set RC=%errorlevel%
echo.
echo exit code: %RC%
pause
exit /b %RC%
