@echo off
rem ============================================================
rem  1WC3mapRunner.bat - launch Warcraft III with a map.
rem  Fill WAR3_EXE (path to War3.exe) and MAP_W3X (path to
rem  the .w3x file or a relative path under the game folder).
rem  War3.exe is taken from WAR3_EXE env, the Warcraft III
rem  registry key, or a path passed as the first argument.
rem ============================================================
setlocal

rem -- WAR3_EXE: env var, first argument, or Warcraft III registry key
set MAP_W3X=Maps\BVO\BvO_Another_v1_1c.w3x
if not "%~1"=="" set "WAR3_EXE=%~1"
if defined WAR3_EXE goto :have_exe
for /f "tokens=2*" %%A in ('reg query "HKLM\SOFTWARE\WOW6432Node\Blizzard Entertainment\Warcraft III" /v InstallPath 2^>nul ^| findstr /i InstallPath') do set "WAR3_EXE=%%B\War3.exe"
:have_exe

if not exist "%WAR3_EXE%" (
    echo [ERROR] War3.exe not found: %WAR3_EXE%
    echo Set WAR3_EXE to your War3.exe or pass it as the first argument.
    pause
    exit /b 2
)

"%WAR3_EXE%" -window -loadfile "%MAP_W3X%"
