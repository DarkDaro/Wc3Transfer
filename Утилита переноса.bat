@echo off
setlocal
cd /d "%~dp0"

rem === Запуск GUI с проверкой свежести (SG-LAUNCH-1108F) ===
rem Перед запуском сверяем локальную копию с GitHub (HEAD против origin/main):
rem есть новее - подтягиваем обновление (конфиги бэкапим и возвращаем) и
rem стартуем. Старую версию не запускаем: если обновление не прошло,
rem запуск "как есть" возможен только вручную (Y).
rem Нет git или сети - предупреждаем и запускаем локальную копию.

set "CMD="
set "VER="

pyw -3.14 --version >nul 2>nul
if not errorlevel 1 set "CMD=pyw" & set "VER=-3.14"
if defined CMD goto gitcheck

py -3.14 --version >nul 2>nul
if not errorlevel 1 set "CMD=py" & set "VER=-3.14"
if defined CMD goto gitcheck

pyw --version >nul 2>nul
if not errorlevel 1 set "CMD=pyw" & set "VER="
if defined CMD goto gitcheck

py --version >nul 2>nul
if not errorlevel 1 set "CMD=py" & set "VER="
if defined CMD goto gitcheck

where python >nul 2>nul
if not errorlevel 1 set "CMD=python" & set "VER="
if defined CMD goto gitcheck

echo Python ne najden. Ustanovi Python 3.12+ s galochkoj "Add to PATH",
echo zatem: pip install customtkinter==6.0.0
pause
exit /b 1

:gitcheck
where git >nul 2>nul
if errorlevel 1 goto no_git
if not exist .git goto no_git

echo Proverka obnovlenij...
git -c http.lowSpeedLimit=1000 -c http.lowSpeedTime=30 fetch origin --quiet
if errorlevel 1 goto chk_fail

set "LOCAL="
set "REMOTE="
for /f "delims=" %%i in ('git rev-parse HEAD 2^>nul') do set "LOCAL=%%i"
for /f "delims=" %%i in ('git rev-parse origin/main 2^>nul') do set "REMOTE=%%i"
if not defined LOCAL goto chk_fail
if not defined REMOTE goto chk_fail
if /I "%LOCAL%"=="%REMOTE%" goto fresh

echo Na GitHub est bolee novaya versiya - obnovlyayu...
copy /y transfer_config.json transfer_config.json.local.bak >nul 2>nul
copy /y transfer_config2.json transfer_config2.json.local.bak >nul 2>nul
copy /y ufs_config.json ufs_config.json.local.bak >nul 2>nul
copy /y transfer_config_set.json transfer_config_set.json.local.bak >nul 2>nul
copy /y transfer_set.py transfer_set.py.local.bak >nul 2>nul
copy /y dictionaries\defaults.local.yaml dictionaries\defaults.local.yaml.bak >nul 2>nul
copy /y dictionaries\texts.local.yaml dictionaries\texts.local.yaml.bak >nul 2>nul
copy /y dictionaries\theme.local.yaml dictionaries\theme.local.yaml.bak >nul 2>nul
copy /y dictionaries\profiles.local.yaml dictionaries\profiles.local.yaml.bak >nul 2>nul

git checkout -- .
git -c http.lowSpeedLimit=1000 -c http.lowSpeedTime=30 pull --ff-only --quiet
if errorlevel 1 goto upd_fail

copy /y transfer_config.json.local.bak transfer_config.json >nul 2>nul
copy /y transfer_config2.json.local.bak transfer_config2.json >nul 2>nul
copy /y ufs_config.json.local.bak ufs_config.json >nul 2>nul
copy /y transfer_config_set.json.local.bak transfer_config_set.json >nul 2>nul
copy /y transfer_set.py.local.bak transfer_set.py >nul 2>nul
copy /y dictionaries\defaults.local.yaml.bak dictionaries\defaults.local.yaml >nul 2>nul
copy /y dictionaries\texts.local.yaml.bak dictionaries\texts.local.yaml >nul 2>nul
copy /y dictionaries\theme.local.yaml.bak dictionaries\theme.local.yaml >nul 2>nul
copy /y dictionaries\profiles.local.yaml.bak dictionaries\profiles.local.yaml >nul 2>nul

set "LOCAL="
for /f "delims=" %%i in ('git rev-parse HEAD 2^>nul') do set "LOCAL=%%i"
if /I not "%LOCAL%"=="%REMOTE%" goto upd_fail
goto fresh

:upd_fail
echo.
echo Obnovlenie NE proshlo - staryu versiyu po umolchaniyu NE zapuskayu.
echo Konfigy ostalis v *.local.bak, nichego ne poteryano.
echo Chto delat:
echo   1) zapusti "Obnovit_utilitu.bat" i smotri soobshchenie;
echo   2) esli delal "Otpravit_progon" - zapusti ego snachala;
echo   3) ne pomoglo - napishi DarkDaro tekst oshibki.
set "ANS="
set /p ANS=Vsyo ravno zapustit kak est? (Y = da / Enter = net): 
if /I "%ANS%"=="Y" goto run
echo Zapusk otmenen.
pause
exit /b 1

:chk_fail
echo.
echo Ne udalos proverit obnovleniya (net seti / GitHub nedostupen).
echo Zapuskayu lokalnuyu versiyu - ona mozhet byt ne samaya svezhaya.
echo Esli DarkDaro govoril chto obnovil utilitu - zapusti "Obnovit_utilitu.bat".
pause
goto run

:no_git
echo.
echo Git ne najden (ili eto ne repositoriy) - proverit obnovleniya nelzya.
echo Zapuskayu kak est. Dlya avto-obnovleniya nuzhen Git for Windows.
pause
goto run

:fresh
set "APPV="
for /f "tokens=2 delims='" %%a in ('findstr /B /C:"APP_VERSION" transfer_gui_ctk.py 2^>nul') do set "APPV=%%a"
if defined APPV echo Wc3Transfer v%APPV% - zapusk...
if not defined APPV echo Zapusk...
goto run

:run
start "" %CMD% %VER% transfer_gui_ctk.py
exit /b 0
