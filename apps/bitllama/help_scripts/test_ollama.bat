@echo off
chcp 65001 >nul
title Ollama Chat
color 0A

set "MODEL=smollm2:360m"
set "PATH=%LOCALAPPDATA%\Programs\Ollama;%PATH%"

where ollama >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Ollama is not installed.
    pause
    exit /b 1
)

ollama list >nul 2>&1
if errorlevel 1 (
    echo [INFO] Starting Ollama server...
    start "" /min ollama serve
    timeout /t 5 /nobreak >nul
)

cls

echo ========================================
echo              OLLAMA CHAT
echo ========================================
echo.
echo Model: %MODEL%
echo Type /bye to exit.
echo.

ollama run %MODEL%

pause