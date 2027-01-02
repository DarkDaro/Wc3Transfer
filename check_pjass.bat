@echo off
rem ============================================================
rem  check_pjass.bat - reference JASS2 syntax check via pjass.exe
rem
rem  What it does: runs the REFERENCE parser pjass.exe on the
rem  monolith map\war3map.j of a lni-map and shows the exact
rem  error (file:line:col: message). pjass is the same classic
rem  checker shipped with JNGP (1.26 era). It does not lie and
rem  does not cascade: the first compile error -> exact location.
rem
rem  Why: if the map editor crashes with a vague "parser error",
rem  pjass names the line. Fix the SOURCE in trigger\**\*.j (the
rem  monolith is regenerated from the tree), resave in the editor
rem  (rebuilds the monolith), then rerun this check to verify.
rem
rem  Usage:
rem    check_pjass.bat                          - default target from configs/transfer_config.json
rem    check_pjass.bat C:\path\to\lni-map       - custom map path
rem
rem  Requires: Parser\ subfolder next to this bat with
rem    pjass.exe, common.j, Blizzard.j (see commit "loaded parser").
rem  If common.j/Blizzard.j are missing - runs in syntax-only mode
rem  (+nosemanticerror +noruntimeerror), without native resolution.
rem
rem  Read-only: the map is NOT modified. Only reads map\war3map.j.
rem  Report: pjass_report.txt next to this bat (overwritten).
rem ============================================================
setlocal enabledelayedexpansion
cd /d "%~dp0"

set MAP=%~1
if not "%MAP%"=="" goto :map_ready
for /f "usebackq delims=" %%A in (`python -c "import json;print(json.load(open('configs/transfer_config.json',encoding='utf-8'))['target'])" 2^>nul`) do set "MAP=%%A"
if "%MAP%"=="" set "MAP=%~dp0..\..\LOWWWW222"
:map_ready
if not "%MAP%"=="" set "MAP=%MAP:/=\%"


if not exist "%MAP%" (
    echo [ERROR] map folder not found: %MAP%
    echo Usage: check_pjass.bat "C:\path\to\lni-map"
    echo Default: %MAP%
    pause
    exit /b 2
)

set MONO=%MAP%\map\war3map.j
if not exist "%MONO%" (
    echo [ERROR] monolith not found: %MONO%
    echo lni-map must have map\war3map.j (run the editor save first).
    pause
    exit /b 2
)

set PJASS=%~dp0Parser\pjass.exe
set COMMON=%~dp0Parser\common.j
set BLIZZ=%~dp0Parser\Blizzard.j

if not exist "%PJASS%" (
    echo [ERROR] pjass.exe not found: %PJASS%
    echo Put Parser\pjass.exe next to this bat (see commit "loaded parser").
    pause
    exit /b 2
)

echo === pjass: reference JASS2 syntax check ===
echo Map:    %MAP%
echo Mono:   %MONO%
echo Parser: %PJASS%
echo.

rem -- 1.26 flags: +nomodulooperator +checkstringlength
rem    (without common.j/Blizzard.j add +nosemanticerror +noruntimeerror,
rem    else false complaints about unresolved natives).
set FLAGS=+nomodulooperator +checkstringlength
set FULL=0
if exist "%COMMON%" if exist "%BLIZZ%" set FULL=1

if "%FULL%"=="1" (
    echo Mode: full (with common.j + Blizzard.j)
    echo.
    "%PJASS%" %FLAGS% "%COMMON%" "%BLIZZ%" "%MONO%" > "%TEMP%\pjass_out.txt" 2>&1
    findstr /c:"Cannot open +" "%TEMP%\pjass_out.txt" >nul 2>&1
    if !errorlevel! equ 0 (
        echo [INFO] this pjass.exe does not recognize +flags - rerun without them
        "%PJASS%" "%COMMON%" "%BLIZZ%" "%MONO%" > "%TEMP%\pjass_out.txt" 2>&1
    )
) else (
    echo [INFO] common.j or Blizzard.j missing - syntax-only mode
    echo        (natives not resolved, but block/decl errors are accurate)
    echo.
    set FLAGS=%FLAGS% +nosemanticerror +noruntimeerror
    "%PJASS%" !FLAGS! "%MONO%" > "%TEMP%\pjass_out.txt" 2>&1
    findstr /c:"Cannot open +" "%TEMP%\pjass_out.txt" >nul 2>&1
    if !errorlevel! equ 0 (
        echo [INFO] this pjass.exe does not recognize +flags - rerun without them
        "%PJASS%" "%MONO%" > "%TEMP%\pjass_out.txt" 2>&1
    )
)

set RC=!errorlevel!
type "%TEMP%\pjass_out.txt"

rem -- save report next to bat (overwritten)
copy /y "%TEMP%\pjass_out.txt" "%~dp0pjass_report.txt" >nul 2>&1
echo.
echo [INFO] full report: %~dp0pjass_report.txt
echo [INFO] pjass exit code: !RC!  (0 = clean, 1 = syntax error found)

rem -- hint: first error = likely cause of editor parser crash
findstr /r /n "." "%TEMP%\pjass_out.txt" | findstr /b "[1-9]" >nul 2>&1
if !errorlevel! equ 0 (
    echo.
    echo === FIRST ERROR = likely cause of editor parser crash ===
    echo Fix the SOURCE in trigger\**\*.j (NOT the monolith - it is
    echo regenerated from the tree on every save). After the fix:
    echo resave the map in the editor (rebuilds the monolith) and
    echo rerun this check to verify.
)

del "%TEMP%\pjass_out.txt" 2>nul
pause
exit /b !RC!
