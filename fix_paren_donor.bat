@echo off
rem ============================================================
rem  fix_paren_donor.bat - repair of unbalanced parentheses ")"
rem  in the DONOR map .j files (07.11 LOWSG incident: LG_v_0.9112dev
rem  carries 31 extra ")" in 1-Init.j + 1 in portals/HandleCounter
rem  from its own past as a transfer receiver; every re-transfer
rem  faithfully ships the damage into the new receiver).
rem  Usage:
rem    fix_paren_donor.bat                        - default donor (source from configs/transfer_config.json), report + optional apply
rem    fix_paren_donor.bat C:\path\to\donor\map   - custom lni map folder
rem  Safety: report first (read-only); apply only after Y confirm;
rem  every changed file is backed up next to itself (.bak_parenN).
rem ============================================================
setlocal enabledelayedexpansion
cd /d "%~dp0"

set MAP=%~1
if not "%MAP%"=="" goto :map_ready
for /f "usebackq delims=" %%A in (`python -c "import json;print(json.load(open('configs/transfer_config.json',encoding='utf-8'))['source'])" 2^>nul`) do set "MAP=%%A"
if "%MAP%"=="" set "MAP=%~dp0..\..\LG_v_0.9112dev"
:map_ready
if not "%MAP%"=="" set "MAP=%MAP:/=\%"


rem -- python present?
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] python not found in PATH. Install Python 3 and retry.
    pause
    exit /b 2
)

if not exist "%MAP%" (
    echo [ERROR] map folder not found: %MAP%
    echo Usage: fix_paren_donor.bat "C:\path\to\lni-map"
    pause
    exit /b 2
)

echo === Parenthesis balance scan (.j files) ===
echo Map: %MAP%
echo.

python tool_paren_repair.py "%MAP%"
set RC=%errorlevel%
echo.
if "%RC%"=="2" (
    echo [ERROR] input problem - see message above.
    pause
    exit /b 2
)

choice /c YN /m "Remove excess close-parens shown above (backup will be made)?"
if errorlevel 2 (
    echo [INFO] nothing changed - the map was NOT modified.
    pause
    exit /b 1
)

echo.
python tool_paren_repair.py "%MAP%" --fix
set RC=%errorlevel%
echo.
if "%RC%"=="0" (
    echo [OK] repaired. Now re-run the transfer: --config configs\transfer_config2.json --reset then --all.
) else (
    echo [WARN] some files are still unbalanced - see list above.
)
pause
exit /b %RC%
