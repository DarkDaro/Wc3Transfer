@echo off
setlocal
cd /d "%~dp0"

rem ============================================================
rem  Ustanovshchik Wc3Transfer "vse razom" (01.12)
rem  Stavit vsyo odnim zapuskom:
rem   [1/5] Python (py launcher / python);
rem   [2/5] repozitoriy: est .git -> git pull, net -> fetch+checkout
rem         s GitHub (rabotaet dazhe esli v papke tolko etot batnik);
rem   [3/5] zavisimosti: pip install -r requirements.txt
rem         (CustomTkinter, PyYAML);
rem   [4/5] slovari prilozheniya dictionaries/*.yaml: dokachka etalona
rem         s GitHub (python appdicts.py --repair) - bitye/poteryannye
rem         vosstanavlivayutsya, overlei *.local.yaml ne trogayutsya;
rem   [5/5] yarlyk "Wc3Transfer GUI" na rabochiy stol + predlozhit
rem         zapusk. Konfigy i *.local.yaml pered git-shagami bakapyatsya
rem         v *.local.bak i vozvrashchayutsya sverkhu (kak v
rem         Obnovit_utility.bat - nichego ne poteryano).
rem  Esli shag upal - soobshchenie i pauza: peredaj tekst oshibki DarkDaro.
rem ============================================================

echo [1/5] Proverka Python...
set "PY="
py -3.14 --version >nul 2>nul
if not errorlevel 1 set "PY=py -3.14"
if defined PY goto gitstep
py -3 --version >nul 2>nul
if not errorlevel 1 set "PY=py -3"
if defined PY goto gitstep
py --version >nul 2>nul
if not errorlevel 1 set "PY=py"
if defined PY goto gitstep
where python >nul 2>nul
if not errorlevel 1 set "PY=python"
if defined PY goto gitstep
echo [ERROR] Python ne najden. Ustanovi Python 3: https://www.python.org/downloads/
echo (galochka "Add python.exe to PATH" pri ustanovke).
pause
exit /b 2

:gitstep
where git >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Git ne najden. Ustanovi Git for Windows: https://git-scm.com/download/win
  pause
  exit /b 1
)

rem --- konfigy i overlei slovariev -> *.local.bak (nichego ne poteryano)
copy /y transfer_config.json transfer_config.json.local.bak >nul 2>nul
copy /y transfer_config2.json transfer_config2.json.local.bak >nul 2>nul
copy /y ufs_config.json ufs_config.json.local.bak >nul 2>nul
copy /y transfer_config_set.json transfer_config_set.json.local.bak >nul 2>nul
copy /y transfer_set.py transfer_set.py.local.bak >nul 2>nul
copy /y dictionaries\defaults.local.yaml dictionaries\defaults.local.yaml.bak >nul 2>nul
copy /y dictionaries\presets.local.yaml dictionaries\presets.local.yaml.bak >nul 2>nul
copy /y dictionaries\profiles.local.yaml dictionaries\profiles.local.yaml.bak >nul 2>nul

echo [2/5] Repozitoriy...
if exist .git (
  git pull --ff-only origin main
  if errorlevel 1 (
    echo [ERROR] git pull ne proshel - peredaj tekst oshibki DarkDaro.
    pause
    exit /b 1
  )
) else (
  rem Klon "na meste": rabotaet dazhe esli v papke tolko etot batnik.
  git init -b main >nul 2>nul
  git remote add origin https://github.com/DarkDaro/Wc3Transfer.git >nul 2>nul
  git fetch origin main
  if errorlevel 1 (
    echo [ERROR] git fetch ne proshel - prover set i tekst oshibki vyshe.
    pause
    exit /b 1
  )
  git reset --hard origin/main
  if errorlevel 1 (
    echo [ERROR] git reset ne proshel - peredaj tekst oshibki DarkDaro.
    pause
    exit /b 1
  )
)

rem --- konfigy vozvrashchayutsya sverkhu svezhey versii
copy /y transfer_config.json.local.bak transfer_config.json >nul 2>nul
copy /y transfer_config2.json.local.bak transfer_config2.json >nul 2>nul
copy /y ufs_config.json.local.bak ufs_config.json >nul 2>nul
copy /y transfer_config_set.json.local.bak transfer_config_set.json >nul 2>nul
copy /y transfer_set.py.local.bak transfer_set.py >nul 2>nul
copy /y dictionaries\defaults.local.yaml.bak dictionaries\defaults.local.yaml >nul 2>nul
copy /y dictionaries\presets.local.yaml.bak dictionaries\presets.local.yaml >nul 2>nul
copy /y dictionaries\profiles.local.yaml.bak dictionaries\profiles.local.yaml >nul 2>nul

echo [3/5] Zavisimosti (CustomTkinter, PyYAML)...
%PY% -m pip install -r requirements.txt
if errorlevel 1 (
  echo [ERROR] pip ne proshel - prover set; tekst oshibki vyshe.
  pause
  exit /b 1
)

echo [4/5] Slovari prilozheniya (dokachka etalona s GitHub)...
%PY% appdicts.py --repair
if errorlevel 1 (
  echo [VNIMANIE] Dokachka slovariej ne do konca: etalony na GitHub,
  rem GUI vsyo ravno startuet na strahovochnoy kopii (appdicts.py).
)

echo [5/5] Yarlyk na rabochiy stol...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ws = New-Object -ComObject WScript.Shell; $p = [Environment]::GetFolderPath('Desktop') + '\Wc3Transfer GUI.lnk'; $s = $ws.CreateShortcut($p); $s.TargetPath = '%~dp0Утилита переноса.bat'; $s.WorkingDirectory = '%~dp0'; $s.Description = 'Wc3Transfer GUI (zapusk s proverkoj obnovlenij)'; $s.Save(); Write-Host ('OK: ' + $p)"
if errorlevel 1 (
  echo [VNIMANIE] PowerShell ne smog sozdat yarlyk - sozdaj ego vrychnuyu
  echo cherez sozdaniya yarlyka: ukazhi "Утилита переноса.bat".
)

echo.
echo ============================================================
echo  USTANOVKA ZAVERSHENA: kod GUI + slovari yaml + zavisimosti
echo  + yarlyk na stole. Zapusk - po yarlyku ili cherez
echo  "Утилита переноса.bat" (pered zapuskom proveryaet obnovleniya).
echo ============================================================
set "ANSW="
set /p "ANSW=Zapustit sejchas? (Y/N): "
if /i "%ANSW%"=="Y" call "%~dp0Утилита переноса.bat"
endlocal
