@echo off
rem ============================================================
rem  !CheckSyntax.bat - pjass syntax check on LOWWWW222 monolith.
rem  Parser is %~dp0Parser\ (in repo next to this bat).
rem  Read-only: the map is NOT modified.
rem  Report: pjass_report.txt next to this bat (overwritten).
rem ============================================================
setlocal
cd /d "%~dp0"
set MAP=C:\AgentLetta\LOWWWW222
call check_pjass.bat "%MAP%"
set RC=%ERRORLEVEL%
if not "%RC%"=="0" (
    echo [ERROR] check_pjass.bat finished with exit code %RC%.
    echo Report: pjass_report.txt next to this bat, if a check ran.
    pause
)
exit /b %RC%
