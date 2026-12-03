@echo off
chcp 65001 >nul
title Uninstall Cloudflared
color 0C

:: Automatically request administrator privileges
fltmc >nul 2>&1
if errorlevel 1 (
    set "BAT_FILE=%~f0"
    powershell -NoProfile -Command "Start-Process -FilePath $env:BAT_FILE -Verb RunAs"
    exit /b
)

echo [INFO] Running as administrator.

:: Stop Cloudflared
sc stop cloudflared >nul 2>&1
sc delete cloudflared >nul 2>&1
taskkill /F /IM cloudflared.exe >nul 2>&1

:: Remove installation directories
echo [INFO] Removing Cloudflared...

if exist "%ProgramFiles(x86)%\cloudflared" rmdir /S /Q "%ProgramFiles(x86)%\cloudflared"
if exist "%ProgramFiles%\cloudflared" rmdir /S /Q "%ProgramFiles%\cloudflared"
if exist "%LOCALAPPDATA%\Programs\Cloudflared" rmdir /S /Q "%LOCALAPPDATA%\Programs\Cloudflared"

:: Remove permanent PATH entries
echo [INFO] Cleaning PATH...

powershell -NoProfile -Command "foreach ($scope in @('User','Machine')) { $p=[Environment]::GetEnvironmentVariable('Path',$scope); $p=($p -split ';' | Where-Object { $_.TrimEnd('\') -notmatch '(?i)\\cloudflared$' }) -join ';'; [Environment]::SetEnvironmentVariable('Path',$p,$scope) }"

:: Verify removal
where cloudflared.exe >nul 2>&1

if errorlevel 1 (
    echo [OK] Cloudflared successfully uninstalled.
) else (
    echo [ERROR] Cloudflared still exists:
    where cloudflared.exe
)

pause