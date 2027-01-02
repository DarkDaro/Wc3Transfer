@echo off
rem ============================================================
rem  check_lml.bat - .lml check against the REFERENCE grammar
rem  of the w3x2lni lml parser (actboy168/lml, LmlParse.h):
rem  unterminated quote = parser CRASH; unquoted value with
rem  space/tab/quote/second colon = "'\n' expected"; tab or
rem  NBSP in indent = line jumps to wrong tree level; NUL =
rem  silent truncation. Plus: U+FFFD (baked encoding damage),
rem  BOM (breaks purge - duplicate sections), invisible chars
rem  in trigger NAMES, mixed line endings, duplicate sections/
rem  records/values (InitTrig collisions), records without
rem  files on disk, unknown flags, bad names in variable.lml.
rem  Read-only: no files of the map are modified.
rem  Usage:
rem    check_lml.bat                       - default map (target from configs/transfer_config.json)
rem    check_lml.bat C:\path\to\map        - custom lni map folder
rem    check_lml.bat C:\map\trigger\x.lml  - single .lml/.txt file
rem    check_lml.bat --selftest            - tool selftest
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
    python tool_lml_check.py --selftest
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
    echo Usage: check_lml.bat "C:\path\to\lni-map"  or  "C:\path\to\file.lml"
    pause
    exit /b 2
)

echo === lml grammar + junk check (reference: actboy168/lml LmlParse.h) ===
echo Target: %MAP%
echo.

python tool_lml_check.py "%MAP%"
set RC=%errorlevel%
echo.
if "%RC%"=="0" (
    echo [OK] lml structure and chars are clean.
    echo   If the editor still crashes, run:
    echo     check_triggers.bat   ^(build: balance, dups, catalog^)
    echo     check_garbage.bat    ^(invisible junk in .j code^)
    echo     check_mono.bat       ^(monolith vs tree diff^)
) else (
    echo [FOUND] fix E-codes first - they crash the w3x2lni lml parser.
    echo [INFO] full report: lml_check_report_*.txt next to the map.
)
pause
exit /b %RC%
