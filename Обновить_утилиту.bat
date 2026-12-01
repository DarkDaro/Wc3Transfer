@echo off
setlocal
cd /d "%~dp0"

rem === Обновление утилиты с GitHub без потери конфигов (SG-LAUNCH-1108F) ===
rem 1) конфиги -> *.local.bak; 2) все локальные правки откатываются;
rem 3) git pull; 4) конфиги возвращаются поверх свежих.
rem После успешного pull пересоздаём ярлык на рабочем столе, чтобы он
rem точно указывал на свежий launcher (старые ярлыки перенацеливаются).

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

copy /y transfer_config.json transfer_config.json.local.bak >nul 2>nul
copy /y transfer_config2.json transfer_config2.json.local.bak >nul 2>nul
copy /y ufs_config.json ufs_config.json.local.bak >nul 2>nul
copy /y transfer_config_set.json transfer_config_set.json.local.bak >nul 2>nul
copy /y transfer_set.py transfer_set.py.local.bak >nul 2>nul
copy /y dictionaries\defaults.local.yaml dictionaries\defaults.local.yaml.bak >nul 2>nul
copy /y dictionaries\presets.local.yaml dictionaries\presets.local.yaml.bak >nul 2>nul
copy /y dictionaries\profiles.local.yaml dictionaries\profiles.local.yaml.bak >nul 2>nul
echo Konfigy sohraneny v *.local.bak

git checkout -- .
git -c http.lowSpeedLimit=1000 -c http.lowSpeedTime=30 pull --ff-only
if errorlevel 1 (
  echo git pull ne proshel - smotri soobshhenie vyshe.
  echo Konfigy ostalis v *.local.bak, nikto nichego ne poteryal.
  echo Esli delal "Otpravit_progon" - zapusti ego snachala.
  pause
  exit /b 1
)

copy /y transfer_config.json.local.bak transfer_config.json >nul 2>nul
copy /y transfer_config2.json.local.bak transfer_config2.json >nul 2>nul
copy /y ufs_config.json.local.bak ufs_config.json >nul 2>nul
copy /y transfer_config_set.json.local.bak transfer_config_set.json >nul 2>nul
copy /y transfer_set.py.local.bak transfer_set.py >nul 2>nul
copy /y dictionaries\defaults.local.yaml.bak dictionaries\defaults.local.yaml >nul 2>nul
copy /y dictionaries\presets.local.yaml.bak dictionaries\presets.local.yaml >nul 2>nul
copy /y dictionaries\profiles.local.yaml.bak dictionaries\profiles.local.yaml >nul 2>nul
echo Konfigy vozvrashheny poverh svezhih versij.

rem === Slovari prilozheniya: dokachka posle obnovleniya (v6.12.1) ===
rem dictionaries/*.yaml priehali s pull, no bityy/poteryannyj
rem fayl chinyaetsya zdes zhe; *.local.yaml ne trogayutsya.
set "PYP="
for /f "delims=" %%i in ('py -3 -c "import sys;print(sys.executable)" 2^>nul') do set "PYP=%%i"
if not defined PYP for /f "delims=" %%i in ('python -c "import sys;print(sys.executable)" 2^>nul') do set "PYP=%%i"
if defined PYP (
  "%PYP%" appdicts.py --repair
) else (
  echo Python ne najden - slovari proverri: "Dokachat_slovari.bat" ili Nastrojki -> "Slovari: dokachat".
)

rem === Yarlyk: peresozdayom, chto by on ukazyval na "Утилита переноса.bat" ===
set "PYW="
for /f "delims=" %%i in ('pyw -c "import sys;print(sys.executable)" 2^>nul') do set "PYW=%%i"
if not defined PYW for /f "delims=" %%i in ('py -c "import sys;print(sys.executable)" 2^>nul') do set "PYW=%%i"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ws = New-Object -ComObject WScript.Shell; $p = [Environment]::GetFolderPath('Desktop') + '\Wc3Transfer GUI.lnk'; $s = $ws.CreateShortcut($p); $s.TargetPath = '%~dp0Утилита переноса.bat'; $s.WorkingDirectory = '%~dp0'; $s.Description = 'Wc3Transfer GUI (zapusk s proverkoj obnovlenij)'; if ($env:PYW) { $s.IconLocation = $env:PYW + ',0' }; $s.Save(); Write-Host ('Yarlyk obnovlen: ' + $p)" >nul 2>nul
if errorlevel 1 (
  echo Yarlyk obnovit ne udalos - zapusti "Создать_ярлык.bat" v ruku.
) else (
  echo Yarlyk na rabochem stole perenatselen na launcher s proverkoj obnovlenij.
)

echo Gotovo - zapuskaj "Утилита переноса.bat"
pause
