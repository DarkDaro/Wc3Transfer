@echo off
rem ============================================================
rem  check_mono.bat - monolith vs trigger tree diff for lni map
rem  (TODO 04.11: monolith and tree can diverge after re-save)
rem  Usage:
rem    check_mono.bat                 - default map path
rem    check_mono.bat C:\path\to\map  - custom map path
rem    check_mono.bat --selftest      - tool selftest
rem  Read-only: no files of the map are modified.
rem ============================================================
setlocal enabledelayedexpansion
cd /d "%~dp0"

set MAP=%~1
if not "%MAP%"=="" goto :map_ready
for /f "usebackq delims=" %%A in (`python -c "import json;print(json.load(open('configs/transfer_config.json',encoding='utf-8'))['target'])" 2^>nul`) do set "MAP=%%A"
if "%MAP%"=="" set "MAP=%~dp0..\..\LOWWWW222"
:map_ready
if not "%MAP%"=="" set "MAP=%MAP:/=\%"


rem -- selftest mode
if "%MAP%"=="--selftest" (
    python tool_mono_diff.py --selftest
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
    echo Usage: check_mono.bat "C:\path\to\lni-map"
    pause
    exit /b 2
)

echo === Monolith vs trigger tree diff ===
echo Map: %MAP%
echo.

python tool_mono_diff.py "%MAP%"
set RC=%errorlevel%
echo.
if "%RC%"=="0" (
    echo [OK] monolith is covered by the trigger tree.
) else (
    echo [DIFF] monolith and tree diverged - see lists above.
    echo [INFO] edits of monolith directly are lost on re-save: fix the TREE,
    echo [INFO] or re-apply the same edit to both sides.
)
pause
exit /b %RC%
