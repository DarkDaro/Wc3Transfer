@echo off
setlocal
cd /d "%~dp0"

rem Обновление утилиты из GitHub без потери своих конфигов:
rem 1) конфиги -> *.local.bak; 2) сброс локальных правок трекаемых файлов;
rem 3) git pull; 4) конфиги возвращаются поверх свежих.
rem Локальные правки .py теряются - они всегда приходят из репозитория.

where git >nul 2>nul
if errorlevel 1 (
  echo Git ne najden. Ustanovi Git for Windows ili napishi DarkDaro.
  pause
  exit /b 1
)
if not exist .git (
  echo Batnik nado zapuskat iz kataloga repositorija Wc3Transfer.
  pause
  exit /b 1
)

copy /y transfer_config.json transfer_config.json.local.bak >nul
copy /y transfer_config2.json transfer_config2.json.local.bak >nul
copy /y ufs_config.json ufs_config.json.local.bak >nul
copy /y transfer_set.py transfer_set.py.local.bak >nul 2>nul
echo Konfigy sohraneny v *.local.bak

git checkout -- .
git pull --ff-only
if errorlevel 1 (
  echo git pull ne proshel - smotri soobshhenie vyshe.
  echo Konfigy ostalis v *.local.bak, nikto nichego ne poteryal.
  pause
  exit /b 1
)

copy /y transfer_config.json.local.bak transfer_config.json >nul
copy /y transfer_config2.json.local.bak transfer_config2.json >nul
copy /y ufs_config.json.local.bak ufs_config.json >nul
copy /y transfer_set.py.local.bak transfer_set.py >nul 2>nul
echo Konfigy vozvrashheny poverh svezhih versij.
echo Gotovo - zapuskaj "Утилита переноса.bat"
pause
