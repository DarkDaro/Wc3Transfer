@echo off
rem ============================================================
rem  check_garbage.bat - "invisible junk" scan of the map code:
rem  NBSP / zero-width / U+FFFD / broken encoding with exact
rem  file:line:col, homoglyphs (Cyrillic 'e' in endfunction!),
rem  glued keywords (endifendif), block balance incl. globals
rem  (the usual victim of the globals cleanup), and --vs diff
rem  against a backup folder.
rem  Read-only: no files of the map are modified.
rem  Usage:
rem    check_garbage.bat                       - default map (target from configs/transfer_config.json)
rem    check_garbage.bat C:\path\to\map        - custom lni map folder
rem    check_garbage.bat C:\map C:\backup      - also diff vs backup
rem    check_garbage.bat --selftest            - tool selftest
rem ============================================================
setlocal enabledelayedexpansion
cd /d "%~dp0"

set MAP=%~1
set VS=%~2
if not "%MAP%"=="" goto :map_ready
for /f "usebackq delims=" %%A in (`python -c "import json;print(json.load(open('configs/transfer_config.json',encoding='utf-8'))['target'])" 2^>nul`) do set "MAP=%%A"
if "%MAP%"=="" set "MAP=%~dp0..\..\LOWWWW222"
:map_ready
if not "%MAP%"=="" set "MAP=%MAP:/=\%"


rem -- selftest mode
if "%MAP%"=="--selftest" (
    python tool_trig_scan.py --selftest
    echo.
    rem -- !errorlevel!: %errorlevel% inside a block expands BEFORE the block runs
    pause
    exit /b !errorlevel!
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
    echo Usage: check_garbage.bat "C:\path\to\lni-map" ["C:\path\to\backup"]
    pause
    exit /b 2
)

echo === Invisible junk / glue / balance scan ===
echo Map: %MAP%
if not "%VS%"=="" echo Diff vs: %VS%
echo.

if "%VS%"=="" (
    python tool_trig_scan.py "%MAP%"
) else (
    python tool_trig_scan.py "%MAP%" --vs "%VS%"
)
set RC=%errorlevel%
echo.
if "%RC%"=="0" (
    echo [OK] no junk found. If the editor still crashes, run:
    echo   check_triggers.bat  (build check: balance, dups, catalog)
    echo   check_mono.bat      (monolith vs tree diff)
) else (
    echo [FOUND] see files listed above - topmost are the likely crash cause.
    echo [INFO] to see WHAT changed after a cleanup, rerun with a backup folder:
    echo   check_garbage.bat "%MAP%" "%~dp0configs\transfer_config_work\transfer_backup\globals"
)
pause
exit /b %RC%
