@echo off
setlocal
title XAMPP Installer

REM Request administrator privileges
fltmc >nul 2>&1
if errorlevel 1 (
    powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit /b
)

REM Check if XAMPP is already installed
if exist "C:\xampp\xampp-control.exe" (
    echo XAMPP is already installed.
    goto launch
)

REM Install XAMPP silently
echo Installing XAMPP...

winget install --id ApacheFriends.Xampp.8.2 --exact --silent --accept-package-agreements --accept-source-agreements

if errorlevel 1 (
    echo Installation failed.
    pause
    exit /b 1
)

echo XAMPP installed successfully.

:launch
if exist "C:\xampp\xampp-control.exe" (
    start "" "C:\xampp\xampp-control.exe"
)

pause