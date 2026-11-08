@echo off
setlocal
cd /d "%~dp0"

rem === Yarlyk "Wc3Transfer GUI" na rabochiy stol (SG-LAUNCH-1108F) ===
rem Yarlyk ukazyvaet na "Утилита переноса.bat": on pered kazhdim zapuskom
rem sam proveryaet obnovleniya na GitHub i ne zapustit staruyu versiyu.
rem Ikonka - pythonw/python (esli nayden), zapusk GUI ostayotsya tikhim.

set "PYW="
for /f "delims=" %%i in ('pyw -3.14 -c "import sys;print(sys.executable)" 2^>nul') do set "PYW=%%i"
if not defined PYW for /f "delims=" %%i in ('pyw -c "import sys;print(sys.executable)" 2^>nul') do set "PYW=%%i"
if not defined PYW for /f "delims=" %%i in ('py -3.14 -c "import sys;print(sys.executable)" 2^>nul') do set "PYW=%%i"
if not defined PYW for /f "delims=" %%i in ('py -c "import sys;print(sys.executable)" 2^>nul') do set "PYW=%%i"
if not defined PYW for /f "delims=" %%i in ('where pythonw 2^>nul') do set "PYW=%%i"

powershell -NoProfile -ExecutionPolicy Bypass -Command "$ws = New-Object -ComObject WScript.Shell; $p = [Environment]::GetFolderPath('Desktop') + '\Wc3Transfer GUI.lnk'; $s = $ws.CreateShortcut($p); $s.TargetPath = '%~dp0Утилита переноса.bat'; $s.WorkingDirectory = '%~dp0'; $s.Description = 'Wc3Transfer GUI (zapusk s proverkoj obnovlenij)'; if ($env:PYW) { $s.IconLocation = $env:PYW + ',0' }; $s.Save(); Write-Host ('OK: ' + $p)"

if errorlevel 1 (
  echo PowerShell ne smog sozdat yarlyk - peredaj tekst oshibki DarkDaro.
  pause
  exit /b 1
)
echo Yarlyk vedet v "Утилита переноса.bat": pered zapuskom proverka obnovlenij.
echo Esli na stole ostalis STARYE yarlyki Wc3Transfer - udali ih vruchnuyu.
pause
