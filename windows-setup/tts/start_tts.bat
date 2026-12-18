@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Bulgarian Neural TTS

python -m pip show edge-tts >nul 2>&1

if errorlevel 1 (
    python -m pip install edge-tts
    if errorlevel 1 goto error
)

start "" pythonw.exe "%~dp0bulgarian_tts.py"

exit

:error
echo Application failed.
pause
exit /b 1