@echo off
rem ============================================================
rem  fix_lni_escape.bat - repair invalid Lua escapes in table/*.ini
rem  of the RECEIVER map (07.11 LOWWWW222 incident: map build failed
rem  with "ability:93973: invalid escape sequence near '\V'").
rem  w3x2lni compiles lni tables as Lua code: a single "\" before an
rem  invalid char (donor path like "war3mapImported\<cyrillic>.blp")
rem  is a compile error. This tool doubles those backslashes.
rem  Usage:
rem    fix_lni_escape.bat          - dry-run report first, then Y/N
rem    fix_lni_escape.bat apply    - fix immediately (no prompt)
rem ============================================================
setlocal
cd /d "%~dp0"

python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] python not found in PATH. Install Python 3 and retry.
    pause
    exit /b 2
)

if not exist configs\transfer_config2.json (
    echo [ERROR] configs\transfer_config2.json not found in %CD%
    echo Run this bat from the transfer tool folder.
    pause
    exit /b 2
)

if /i "%~1"=="apply" goto apply

echo === LNI escape scan (dry-run, nothing is written) ===
echo.
python tool_lni_escape_fix.py configs\transfer_config2.json --dry-run
echo.

choice /c YN /m "Apply the fix (double the invalid backslashes)?"
if errorlevel 2 (
    echo [INFO] nothing changed - the map was NOT modified.
    pause
    exit /b 1
)

:apply
echo.
python tool_lni_escape_fix.py configs\transfer_config2.json
set RC=%errorlevel%
echo.
if "%RC%"=="0" (
    echo [OK] done. Now rebuild the map from the receiver folder as usual.
) else (
    echo [WARN] some values need manual attention - see list above.
)
pause
exit /b %RC%
