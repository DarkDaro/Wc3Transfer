@echo off
setlocal
cd /d "%~dp0"

rem Otpravka rezultatov progona na GitHub (simmetriya k Obnovit_utilitu.bat):
rem 1) tochechno dobavlyaem konfigy + lichnyj nabor + docs;
rem 2) commit (esli izmenenij net - eto ne oshibka);
rem 3) pull --rebase --autostash (chuzhie obnovleniya vstanut pod nash kommit);
rem 4) push.
rem Rabochie katalogi (*_work), zhurnaly i .bak v kommit ne popadayut.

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

rem Avtor kommitov - DarkDaro (esli git identichnost ne nastroyena)
git config user.email >nul 2>nul
if errorlevel 1 (
  git config user.name "DarkDaro"
  git config user.email "legendofworldswarcraft@gmail.com"
)

rem 23.12: vse *config*.json v korne (vklyuchaya fw_config.json i novye), -f dlya transfer_config_set.json
git add transfer_set.py docs
for %%f in (*config*.json configs\*config*.json) do git add -f "%%f"

echo === Budet otpravleno: ===
git diff --cached --stat
echo =========================

set "MSG="
set /p MSG=Koment k otpravke (Enter = progon: konfigy i resultaty): 
if not defined MSG set "MSG=progon: konfigy i resultaty"

git commit -m "%MSG%"
if errorlevel 1 (
  echo Izmenenij net - prosto zahvatyvayu obnovleniya s GitHub.
)

git pull --rebase --autostash
if errorlevel 1 (
  echo pull ne proshel - SKOPIRUY TEKST VYSHE i napishi DarkDaro.
  echo Nichego ne poteryano: tvoy kommit ostalsya lokalno.
  pause
  exit /b 1
)

git push
if errorlevel 1 (
  echo push ne proshel - zapusti batnik eshyo raz.
  echo Ne pomoglo - SKOPIRUY TEKST VYSHE i napishi DarkDaro.
  pause
  exit /b 1
)

echo Gotovo - rezultaty otpravleny na GitHub.
pause
