@echo off
rem ============================================================
rem  preflight_map.bat - PREFLIGHT check before handing out a
rem  map (tool_preflight.py, REWORK_PLAN R-01 / TD-12).
rem  One run = one verdict: READY / NOT READY.
rem  Steps: tool_lml_check (lml grammar), tool_trigger_check
rem  (code balance) and - if a w3x2lni base is found via
rem  configs/transfer_config.json or the second argument - a full
rem  lni->w3x build into a TEMP folder (sources untouched).
rem  PF-E* codes block the map, PF-W* are warnings only.
rem  Read-only: no files of the map are modified.
rem  Usage:
rem    preflight_map.bat                      - default map (target from configs/transfer_config.json)
rem    preflight_map.bat C:\path\to\map       - custom lni map folder
rem    preflight_map.bat C:\map C:\w3x2lni    - map + explicit base
rem    preflight_map.bat --selftest           - tool selftest
rem ============================================================
setlocal enabledelayedexpansion
cd /d "%~dp0"

set MAP=%~1
set BASE=%~2
if not "%MAP%"=="" goto :map_ready
for /f "usebackq delims=" %%A in (`python -c "import json;print(json.load(open('configs/transfer_config.json',encoding='utf-8'))['target'])" 2^>nul`) do set "MAP=%%A"
if "%MAP%"=="" set "MAP=%~dp0..\..\LOWWWW222"
:map_ready
if not "%MAP%"=="" set "MAP=%MAP:/=\%"


rem -- selftest mode
if "%MAP%"=="--selftest" (
    python tool_preflight.py --selftest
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
    echo [ERROR] target not found: %MAP%
    echo Usage: preflight_map.bat "C:\path\to\lni-map" ["C:\path\to\w3x2lni-base"]
    pause
    exit /b 2
)

echo === PREFLIGHT: one run, one verdict (R-01/TD-12) ===
echo Target: %MAP%
if not "%BASE%"=="" echo Base:   %BASE%
echo.
set ARGS="%MAP%"
if not "%BASE%"=="" set ARGS=%ARGS% --base "%BASE%"
python tool_preflight.py %ARGS%
set RC=%errorlevel%
echo.
if "%RC%"=="0" (
    echo [OK] verdict READY above. If PF-I1 says the build was skipped,
    echo   run this bat on the PC with the w3x2lni base for step 3.
) else if "%RC%"=="1" (
    echo [NOT READY] fix PF-E codes above first, then rerun.
    echo [INFO] full report: preflight_report.txt next to the map.
) else (
    echo [ERROR] input error, see the message above.
)
pause
exit /b %RC%
