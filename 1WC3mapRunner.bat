@echo off
rem ============================================================
rem  1WC3mapRunner.bat - launch Warcraft III with a map.
rem  Fill WAR3_EXE (path to War3.exe) and MAP_W3X (path to
rem  the .w3x file or a relative path under the game folder).
rem  Original had F:\Warcraft III\War3.exe + Maps\BVO\...
rem ============================================================
setlocal

rem -- EDIT THESE TWO LINES to match your install:
set WAR3_EXE=F:\Warcraft III\War3.exe
set MAP_W3X=Maps\BVO\BvO_Another_v1_1c.w3x

if not exist "%WAR3_EXE%" (
    echo [ERROR] War3.exe not found: %WAR3_EXE%
    echo Edit this bat and set WAR3_EXE to your Warcraft III install.
    pause
    exit /b 2
)

"%WAR3_EXE%" -window -loadfile "%MAP_W3X%"
