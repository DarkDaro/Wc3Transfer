@echo off
rem ============================================================
rem  fix_gg_null.bat - null-convert of broken gg_* references in
rem  the NATIVE trigger files of the lni map (UFS-lib refs to
rem  gg_unit_/gg_rct_/gg_snd_ of the UFS map -> UNDEFINE on save).
rem  Same convert as stage_code does for donor JAR files (21.09),
rem  now for the recipient's own tree (roadmap item 6, 05.11).
rem  Usage:
rem    fix_gg_null.bat                 - default map (target from configs/transfer_config.json), report + optional apply
rem    fix_gg_null.bat C:\path\to\map  - custom lni map folder
rem    fix_gg_null.bat --selftest      - tool selftest
rem  Safety: report first (read-only); apply only after Y confirm;
rem  changed files are backed up to <map>_gg_null_backup\<stamp>\.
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
    python tool_gg_null.py --selftest
    echo.
    rem -- !errorlevel!: expands BEFORE the block runs, see check_mono.bat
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
    echo Usage: fix_gg_null.bat "C:\path\to\lni-map"
    pause
    exit /b 2
)

echo === Broken gg_* scan (native trigger files) ===
echo Map: %MAP%
echo.

python tool_gg_null.py "%MAP%"
set RC=%errorlevel%
echo.
if "%RC%"=="0" (
    echo [OK] no broken gg_* references - nothing to fix.
    pause
    exit /b 0
)
if "%RC%"=="2" (
    echo [ERROR] input problem - see message above.
    pause
    exit /b 2
)

rem -- RC=1: broken refs found (report above is read-only)
choice /c YN /m "Replace broken gg_* with null (backup will be made)?"
if errorlevel 2 (
    echo [INFO] nothing changed - the map was NOT modified.
    pause
    exit /b 1
)

echo.
python tool_gg_null.py "%MAP%" --apply
set RC=%errorlevel%
echo.
if "%RC%"=="0" (
    echo [OK] fixed. Re-open the map in the editor and check the compile log.
) else (
    echo [WARN] some references are still broken - see list above.
)
pause
exit /b %RC%
