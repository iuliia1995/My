@echo off
setlocal

cd /d "%~dp0"

echo === Activating venv ===
call .venv\Scripts\activate.bat

echo === Building onefile exe ===
pyinstaller --noconfirm --clean --onefile --windowed ^
  --name "MagnetApp" ^
  --add-data "ui;ui" ^
  --add-binary "C:\Windows\System32\vcruntime140.dll;." ^
  --add-binary "C:\Windows\System32\vcruntime140_1.dll;." ^
  --add-binary "C:\Windows\System32\msvcp140.dll;." ^
  --hidden-import=webview ^
  --hidden-import=webview.platforms.edgechromium ^
  --hidden-import=webview.platforms.winforms ^
  app.py

if errorlevel 1 (
  echo.
  echo Build failed. See output above.
  exit /b 1
)

echo.
echo === Done: dist\MagnetApp.exe (one file) ===
endlocal