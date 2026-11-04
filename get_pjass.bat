@echo off
rem ============================================================
rem  get_pjass.bat - download the ORIGINAL pjass.exe (BSD-2)
rem  Source: https://github.com/lep/pjass (see third_party/pjass)
rem  pjass.exe is placed next to this script; check_triggers.bat
rem  uses it automatically if present.
rem ============================================================
setlocal
cd /d "%~dp0"

if exist pjass.exe (
    echo [SKIP] pjass.exe already exists next to this script.
    pause
    exit /b 0
)

set URL=https://github.com/lep/pjass/releases/download/release-2026-10-13/pjass.exe

echo Downloading original pjass.exe from lep/pjass releases ...
echo URL: %URL%
powershell -NoProfile -Command "[Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -Uri '%URL%' -OutFile 'pjass.exe'"
if errorlevel 1 (
    echo [ERROR] download failed. Check internet or download manually:
    echo   %URL%
    pause
    exit /b 1
)

if not exist pjass.exe (
    echo [ERROR] pjass.exe not found after download.
    pause
    exit /b 1
)

for %%A in (pjass.exe) do set PJSIZE=%%~zA
echo [OK] pjass.exe downloaded, %PJSIZE% bytes.
echo License: BSD-2 (third_party\pjass\LICENSE-pjass.txt in the repo).
echo check_triggers.bat will now run the reference syntax stage too.
echo.
echo Verify against the published sha256 if in doubt:
echo   45911ae998b23155c8d408597c616cf080a3fa16b4cf2e1bacb239757c704d5c
echo   (certutil -hashfile pjass.exe SHA256)
pause
exit /b 0
