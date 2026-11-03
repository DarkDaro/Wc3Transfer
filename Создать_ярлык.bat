@echo off
setlocal
cd /d "%~dp0"

rem Восстановление ярлыка GUI на рабочем столе.
rem Цель: pythonw (без чёрного окна), как прежний ярлык с python;
rem если pythonw не найден - сам батник запуска.

set "PYW="
for /f "delims=" %%i in ('pyw -3.14 -c "import sys;print(sys.executable)" 2^>nul') do set "PYW=%%i"
if not defined PYW for /f "delims=" %%i in ('pyw -c "import sys;print(sys.executable)" 2^>nul') do set "PYW=%%i"
if not defined PYW for /f "delims=" %%i in ('where pythonw 2^>nul') do set "PYW=%%i"

powershell -NoProfile -ExecutionPolicy Bypass -Command "$ws = New-Object -ComObject WScript.Shell; $p = [Environment]::GetFolderPath('Desktop') + '\Wc3Transfer GUI.lnk'; $s = $ws.CreateShortcut($p); if ($env:PYW) { $s.TargetPath = $env:PYW; $s.Arguments = 'transfer_gui_ctk.py' } else { $s.TargetPath = '%~dp0Утилита переноса.bat' }; $s.WorkingDirectory = '%~dp0'; $s.Save(); Write-Host ('OK: ' + $p)"

if errorlevel 1 (
  echo PowerShell ne smog sozdat yarlyk - peredaj tekst oshibki DarkDaro.
  pause
  exit /b 1
)
if defined PYW (echo Yarlyk -^> pythonw bez konsoli) else (echo Yarlyk -^> cherez batnik)
echo Na rabochem stole: "Wc3Transfer GUI.lnk"
pause
