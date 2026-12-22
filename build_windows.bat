@echo off
chcp 65001 >nul
REM Локальная сборка установщика PhasePilot на Windows.
REM Требуется: Python 3.11-3.13 (https://python.org) и Inno Setup 6 (https://jrsoftware.org/isinfo.php)
setlocal
set VERSION=0.8.0

python -m venv .venv || goto :err
call .venv\Scripts\activate.bat || goto :err
python -m pip install --upgrade pip || goto :err
pip install -r requirements.txt pyinstaller pytest scipy || goto :err

python -m pytest tests -q || goto :err
pyinstaller --noconfirm --clean phasepilot_engine.spec || goto :err
pyinstaller --noconfirm --clean phasepilot.spec || goto :err
xcopy /E /I /Y /Q dist\PhasePilotEngine dist\PhasePilot\engine >nul || goto :err

set ISCC="%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist %ISCC% set ISCC="%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not exist %ISCC% (
  echo Inno Setup 6 не найден. Установите его и запустите скрипт снова.
  goto :err
)
%ISCC% /DAppVersion=%VERSION% installer\phasepilot.iss || goto :err

echo.
echo Готово: installer_output\PhasePilot-Setup-%VERSION%.exe
exit /b 0
:err
echo Сборка завершилась с ошибкой.
exit /b 1
