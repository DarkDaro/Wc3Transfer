@echo off
rem ============================================================
rem  Dokachat_slovari.bat - repair app dictionaries (30.11, v6.9.0)
rem  dictionaries/*.yaml are the live data of the GUI (default
rem  config, stage texts, presets, theme, profiles). If a file is
rem  missing or corrupted, tool_integrity --repair downloads the
rem  reference copy from GitHub (raw, main) and writes it locally.
rem  Your local overrides (*.local.yaml) are NOT touched.
rem ============================================================
setlocal
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] python not found in PATH. Install Python 3 and retry.
    pause
    exit /b 2
)

python tool_integrity.py --repair
set RC=%errorlevel%
echo.
if "%RC%"=="0" (
    echo [OK] integrity check passed after repair.
) else (
    echo [FAIL] repair did not finish - see messages above.
    echo   No network? Take files by hand from:
    echo   https://github.com/DarkDaro/Wc3Transfer/tree/main/dictionaries
)
pause
exit /b %RC%
