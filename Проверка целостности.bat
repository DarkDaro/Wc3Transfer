@echo off
setlocal
cd /d "%~dp0"

rem === Proverka tselostnosti prilozheniya (21.11, v6.6.0) ===
rem Tot zhe validator, chto i knopka "Celostnost prilozheniya..."
rem na vkladke "Nastrojki": tool_integrity.py. Tolko chtenie:
rem nichego ne zapuskaet i ne menyaet. Kod 0 - tselostno,
rem kod 1 - est provaly (stroki FAIL vyshe), kod 2 - net pythona.

set "PY="
py -3.14 -c "import sys" >nul 2>nul
if not errorlevel 1 set "PY=py -3.14"
if not defined PY (
  py -c "import sys" >nul 2>nul
  if not errorlevel 1 set "PY=py"
)
if not defined PY (
  where python >nul 2>nul
  if not errorlevel 1 set "PY=python"
)
if not defined PY (
  echo Python ne najden. Ustanovi Python 3.12+ s galochkoj "Add to PATH".
  pause
  exit /b 1
)

%PY% -u tool_integrity.py
set "RC=%errorlevel%"
echo.
if "%RC%"=="0" (echo ITOG: tselostno) else (echo ITOG: est PROVALY - smotri stroki FAIL vyshe)
echo Kod vyhoda: %RC%
pause
exit /b %RC%
