@echo off
rem ============================================================
rem  restore_monolith.bat - targeted rollback of map\war3map.j
rem  (the monolith script). Typical fix when the editor / w3x2lni
rem  crashes on the map code ("JASS syntax error, line 1:
rem  library cjLib..."): put back the receiver's OWN monolith.
rem  Does NOT touch the trigger tree, tables, imports.
rem  Usage:
rem    restore_monolith.bat                 - default map (target from configs/transfer_config.json)
rem    restore_monolith.bat C:\path\to\map  - custom lni map folder
rem  Typical sources (choose when asked):
rem    - a backup made by backup_map.bat / receiver_repair.bat [2]
rem    - stage backup: ^<config^>_work\transfer_backup\code
rem      (created automatically when stage code overwrote the monolith)
rem    - a clone map folder (LOWSTOUFS / LOWSUFSU)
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
    echo Usage: restore_monolith.bat "C:\path\to\lni-map"
    pause
    exit /b 2
)

if not exist "%MAP%\map\war3map.j" (
    echo [WARN] no monolith at %MAP%\map\war3map.j - continue anyway.
)

echo This restores ONLY map\war3map.j from a backup/source folder.
echo The trigger tree, tables and imports are NOT touched.
echo.
python tool_map_backup.py "%MAP%" restore --only map/war3map.j
set RC=%errorlevel%
echo.
echo exit code: %RC%
if "%RC%"=="0" echo Next: verify the map (receiver_repair.bat item 1) and open it in the editor.
pause
exit /b %RC%
