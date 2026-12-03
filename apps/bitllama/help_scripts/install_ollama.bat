@echo off
title Ollama Installer

where ollama >nul 2>&1
if not errorlevel 1 goto installed

if exist "%LOCALAPPDATA%\Programs\Ollama\ollama.exe" goto update_path

echo [INFO] Ollama is not installed.
echo [INFO] Installing Ollama...

powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://ollama.com/install.ps1 | iex"

if errorlevel 1 (
    echo [ERROR] Ollama installation failed.
    pause
    exit /b 1
)

:update_path

echo [INFO] Updating PATH...

set "OLLAMA_DIR=%LOCALAPPDATA%\Programs\Ollama"

set "PATH=%OLLAMA_DIR%;%PATH%"

powershell -NoProfile -Command "$dir = Join-Path $env:LOCALAPPDATA 'Programs\Ollama'; $p = [Environment]::GetEnvironmentVariable('Path', 'User'); if (($p -split ';') -notcontains $dir) { [Environment]::SetEnvironmentVariable('Path', ($p.TrimEnd(';') + ';' + $dir).TrimStart(';'), 'User') }"

echo [OK] PATH updated.

where ollama >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Ollama executable not found.
    pause
    exit /b 1
)

:installed

echo [INFO] Starting Ollama server...

start "" /MIN ollama serve
timeout /t 5 /nobreak >nul

echo [OK] Ollama is installed.
ollama --version

pause