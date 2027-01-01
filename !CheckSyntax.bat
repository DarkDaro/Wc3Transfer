@echo off
rem ============================================================
rem  !CheckSyntax.bat - pjass syntax check on the default receiver monolith.
rem  Parser is %~dp0Parser\ (in repo next to this bat).
rem  Read-only: the map is NOT modified.
rem  Report: pjass_report.txt next to this bat (overwritten).
rem ============================================================
setlocal
cd /d "%~dp0"
if not "%MAP%"=="" goto :map_ready
for /f "usebackq delims=" %%A in (`python -c "import json;print(json.load(open('configs/transfer_config.json',encoding='utf-8'))['target'])" 2^>nul`) do set "MAP=%%A"
if "%MAP%"=="" set "MAP=%~dp0..\..\LOWWWW222"
:map_ready
if not "%MAP%"=="" set "MAP=%MAP:/=\%"

call check_pjass.bat "%MAP%"
set RC=%ERRORLEVEL%
if not "%RC%"=="0" (
    echo [ERROR] check_pjass.bat finished with exit code %RC%.
    echo Report: pjass_report.txt next to this bat, if a check ran.
    pause
)
exit /b %RC%
