@echo off
title Ollama Uninstaller

echo [INFO] Stopping Ollama processes...

taskkill /F /IM "ollama.exe" >nul 2>&1
taskkill /F /IM "ollama app.exe" >nul 2>&1

echo [INFO] Uninstalling Ollama...

if exist "%LOCALAPPDATA%\Programs\Ollama\unins000.exe" (
    start /wait "" "%LOCALAPPDATA%\Programs\Ollama\unins000.exe" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART
) else (
    winget uninstall --id Ollama.Ollama --exact --silent
)

echo [INFO] Removing remaining installation files...

if exist "%LOCALAPPDATA%\Programs\Ollama" (
    rmdir /S /Q "%LOCALAPPDATA%\Programs\Ollama"
)

echo [INFO] Removing Ollama from PATH...

powershell -NoProfile -Command "$d=$env:LOCALAPPDATA+'\Programs\Ollama'; $p=[Environment]::GetEnvironmentVariable('Path','User'); $p=($p -split ';' | Where-Object { $_.TrimEnd('\') -ne $d -and $_ -ne '' }) -join ';'; [Environment]::SetEnvironmentVariable('Path',$p,'User')"

set "PATH=%PATH%"
set "PATH=%PATH:;\Programs\Ollama=%"

where ollama >nul 2>&1
if not errorlevel 1 (
    echo [WARNING] Ollama is still available.
    pause
    exit /b 1
)

echo [OK] Ollama has been removed.
echo [OK] Downloaded models have been preserved.

pause