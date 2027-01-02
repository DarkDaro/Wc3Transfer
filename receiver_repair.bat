@echo off
rem ============================================================
rem  receiver_repair.bat - self-service repair kit for lni map.
rem  Why: the editor / w3x2lni may crash on the map code
rem  (e.g. "JASS syntax error, line 1: library cjLib..." - a
rem  dialect source got into the monolith, diagnosis 05.11).
rem  Menu = repair presets; engine is tool_map_backup.py.
rem  Usage:
rem    receiver_repair.bat                 - default map (target from configs/transfer_config.json)
rem    receiver_repair.bat C:\path\to\map  - custom lni map folder
rem  Rule of thumb: BACKUP FIRST (item 2), then repair.
rem ============================================================
setlocal enabledelayedexpansion
cd /d "%~dp0"

set MAP=%~1
if not "%MAP%"=="" goto :map_ready
for /f "usebackq delims=" %%A in (`python -c "import json;print(json.load(open('configs/transfer_config.json',encoding='utf-8'))['target'])" 2^>nul`) do set "MAP=%%A"
if "%MAP%"=="" set "MAP=%~dp0..\..\LOWWWW222"
:map_ready
if not "%MAP%"=="" set "MAP=%MAP:/=\%"


python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] python not found in PATH. Install Python 3 and retry.
    pause
    exit /b 2
)

:menu
set "CH="
cls
echo === Receiver repair kit ===
echo Map: %MAP%
if not exist "%MAP%" (
    echo [WARN] map folder NOT found - pass it as an argument:
    echo     receiver_repair.bat C:\path\to\lni-map
)
echo.
echo   Checks (nothing is modified):
echo    [1] Full diagnostics (CJass, code, junk, icons, w3r, dups)
echo    [7] Junk scan of the code (invisible chars, homoglyphs,
echo        glued keywords like endifendif, block balance incl.
echo        globals - catches broken triggers after transfers/cleanups)
echo    [8] JASS2 parser-breakers, line by line (vJass/CJass lines,
echo        textmacro directives, globals initializers - what a PURE
echo        JASS2 parser refuses to compile; fix the SOURCE, the
echo        monolith is regenerated from trigger\ on every build)
echo    [9] pjass REFERENCE check on map\war3map.j (Parser\pjass.exe +
echo        common.j + Blizzard.j) - exact line:col of the syntax
echo        error as the editor parser sees it. Read-only.
echo   Repair:
echo    [2] Backup map now (full snapshot - DO THIS FIRST)
echo    [3] List backups
echo    [4] Restore from backup / source folder (interactive)
echo    [5] Restore MONOLITH map\war3map.j only
echo        - typical fix when the editor crashes on the code;
echo        sources: your backup, or ^<config^>_work\transfer_backup\code,
echo        or a clone map folder (LOWSTOUFS / LOWSUFSU)
echo    [6] Null broken gg_* references (same as fix_gg_null.bat)
echo    [0] Exit
echo.
set /p CH=Choose:
if "%CH%"=="1" goto check
if "%CH%"=="7" goto garbage
if "%CH%"=="8" goto jcheck
if "%CH%"=="9" goto pjass
if "%CH%"=="2" goto backup
if "%CH%"=="3" goto list
if "%CH%"=="4" goto restore
if "%CH%"=="5" goto restore_mono
if "%CH%"=="6" goto ggnull
if "%CH%"=="0" exit /b 0
goto menu

:check
echo.
python tool_map_diag.py "%MAP%"
set RC=%errorlevel%
echo.
echo exit code: %RC%  (0 = clean, 1 = problems found, 2 = input error)
pause
goto menu

:garbage
echo.
echo Scans map\war3map.j + trigger\...  (read-only). Files with
echo errors are listed TOPMOST = likely crash cause.
echo To see WHAT a cleanup changed, compare with a backup:
echo   python tool_trig_scan.py "%MAP%" --vs "%~dp0configs\transfer_config_work\transfer_backup\globals"
echo.
python tool_trig_scan.py "%MAP%"
set RC=%errorlevel%
echo.
echo exit code: %RC%
if "%RC%"=="0" echo [OK] no junk found. Next: item [1] or check_triggers.bat.
pause
goto menu

:jcheck
echo.
echo Scans map\war3map.j + trigger\... (read-only). Lists the EXACT
echo lines a pure JASS2 parser (editor / w3x2lni) cannot compile:
echo vJass (library/struct/method/private...), CJass ({} and #),
echo textmacro directives, globals issues (second block, block after
echo functions, initializers without constant, initialized arrays).
echo Monolith hits come with a hint: fix the SOURCE and repack -
echo rolling the monolith back does NOT remove the junk for good.
echo Full report: j_check_report.txt next to the map.
echo.
python tool_j_check.py "%MAP%"
set RC=%errorlevel%
echo.
echo exit code: %RC%  (0 = nothing breaks the parser, 1 = found)
pause
goto menu

:pjass
echo.
echo Runs the REFERENCE pjass.exe on map\war3map.j (read-only).
echo Parser\pjass.exe + common.j + Blizzard.j next to this bat.
echo If common.j/Blizzard.j are missing - syntax-only mode
echo (natives not resolved, but block/decl errors are accurate).
echo The monolith is read directly; the map is NOT modified.
echo Full report: pjass_report.txt next to this bat (overwritten).
echo.
if not exist "%~dp0Parser\pjass.exe" (
    echo [ERROR] Parser\pjass.exe not found next to this bat.
    echo See commit "loaded parser" - put Parser\ next to receiver_repair.bat.
    pause
    goto menu
)
if not exist "%MAP%\map\war3map.j" (
    echo [ERROR] map\war3map.j not found in %MAP%.
    echo Run the editor save first to build the monolith.
    pause
    goto menu
)
call check_pjass.bat "%MAP%"
goto menu

:backup
echo.
python tool_map_backup.py "%MAP%" backup
set RC=%errorlevel%
echo.
echo exit code: %RC%
pause
goto menu

:list
echo.
python tool_map_backup.py "%MAP%" list
echo.
pause
goto menu

:restore
echo.
echo Restores ADD/OVERWRITE only - nothing is deleted from the map.
echo.
python tool_map_backup.py "%MAP%" restore
set RC=%errorlevel%
echo.
echo exit code: %RC%
pause
goto menu

:restore_mono
echo.
echo Typical sources for map\war3map.j:
echo  - a backup made by item [2]  (^<map^>_backups\...)
echo  - stage backup: ^<config^>_work\transfer_backup\code
echo  - a clone map folder (e.g. LOWSTOUFS / LOWSUFSU)
echo.
python tool_map_backup.py "%MAP%" restore --only map/war3map.j
set RC=%errorlevel%
echo.
echo exit code: %RC%  After restore run item [1] to verify.
pause
goto menu

:ggnull
echo.
python tool_gg_null.py "%MAP%"
set RC=%errorlevel%
echo.
if "%RC%"=="0" (
    echo [OK] no broken gg_* references - nothing to fix.
    pause
    goto menu
)
if "%RC%"=="2" (
    echo [ERROR] input problem - see message above.
    pause
    goto menu
)
choice /c YN /m "Replace broken gg_* with null (backup will be made)?"
if errorlevel 2 (
    echo [INFO] nothing changed - the map was NOT modified.
    pause
    goto menu
)
echo.
python tool_gg_null.py "%MAP%" --apply
set RC=%errorlevel%
echo.
echo exit code: %RC%  Re-open the map in the editor and check the compile log.
pause
goto menu
