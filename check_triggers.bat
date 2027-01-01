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
if not "%MAP%"=="" goto :map_ready
for /f "usebackq delims=" %%A in (`python -c "import json;print(json.load(open('configs/transfer_config.json',encoding='utf-8'))['target'])" 2^>nul`) do set "MAP=%%A"
if "%MAP%"=="" set "MAP=%~dp0..\..\LOWWWW222"
:map_ready
if not "%MAP%"=="" set "MAP=%MAP:/=\%"


rem -- selftest mode
if "%MAP%"=="--selftest" (
    python tool_cjass_check.py --selftest
    echo.
    python tool_trigger_check.py --selftest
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

rem -- optional reference stage: ORIGINAL pjass.exe (BSD-2), if present.
rem -- pjass knows PURE JASS2 only: run it on the monolith war3map.j,
rem -- never on dialect trigger files (cjass/vjass/zinc).
if not exist "%~dp0pjass.exe" goto skip_pjass
if not exist "%MAP%\map\war3map.j" goto skip_pjass
echo === pjass stage (original exe, reference JASS2 syntax check) ===
if exist "%~dp0common.j" if exist "%~dp0Blizzard.j" goto pjass_full
echo [INFO] common.j/Blizzard.j not found next to pjass.exe - syntax-only mode
echo [INFO] put common.j and Blizzard.j from JNGP here for a full check
pjass +nosemanticerror +noruntimeerror +nomodulooperator +checkstringlength "%MAP%\map\war3map.j" > "%TEMP%\pjass_out.txt" 2>&1
goto pjass_probe
:pjass_full
pjass +nomodulooperator +checkstringlength "%~dp0common.j" "%~dp0Blizzard.j" "%MAP%\map\war3map.j" > "%TEMP%\pjass_out.txt" 2>&1
:pjass_probe
findstr /c:"Cannot open +" "%TEMP%\pjass_out.txt" >nul 2>&1
if errorlevel 1 goto pjass_show
echo [INFO] this pjass.exe does not recognize +flags - rerun without them
if exist "%~dp0common.j" if exist "%~dp0Blizzard.j" goto pjass_rerun_full
pjass "%MAP%\map\war3map.j" > "%TEMP%\pjass_out.txt" 2>&1
goto pjass_show
:pjass_rerun_full
pjass "%~dp0common.j" "%~dp0Blizzard.j" "%MAP%\map\war3map.j" > "%TEMP%\pjass_out.txt" 2>&1
:pjass_show
type "%TEMP%\pjass_out.txt"
if exist "%~dp0check_report_last.txt" type "%TEMP%\pjass_out.txt" >> "%~dp0check_report_last.txt"
echo [INFO] pjass is a reference stage; the python verdict above stays authoritative.
echo.
:skip_pjass
pause
exit /b %RC%
