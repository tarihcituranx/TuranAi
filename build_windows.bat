@echo off
REM TuranX Code v2 - Windows tek dosya EXE derleme (Python 3.10+ 64-bit kurulu olmalı)
python -m pip install -r requirements.txt || goto :err
python main.py --selftest || goto :err
python -m PyInstaller --noconfirm --clean --onefile --windowed ^
  --name "TuranXCode" --icon assets\favicon.ico ^
  --add-data "assets;assets" ^
  --add-data "ui;ui" ^
  --add-data "payload;payload" --add-data "VERSION;." ^
  --hidden-import keyring.backends.Windows ^
  --hidden-import pystray._win32 ^
  --collect-all webview ^
  main.py || goto :err
echo.
echo Hazir: dist\TuranXCode.exe
exit /b 0
:err
echo HATA: derleme basarisiz.
exit /b 1
