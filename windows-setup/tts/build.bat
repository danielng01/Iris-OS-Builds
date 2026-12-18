@echo off
cd /d "%~dp0"

echo Installing dependencies...
python -m pip install --upgrade pyinstaller edge-tts
if errorlevel 1 goto error

echo Compiling application...
python -m PyInstaller --noconfirm --clean --onefile --windowed --collect-all edge_tts --name BulgarianTTS bulgarian_tts.py
if errorlevel 1 goto error

echo.
echo BUILD SUCCESSFUL
echo EXE: dist\BulgarianTTS.exe

explorer.exe "%~dp0dist"

pause
exit /b 0

:error
echo.
echo BUILD FAILED
pause
exit /b 1
