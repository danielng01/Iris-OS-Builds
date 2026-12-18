@echo off
title NordVPN Installer

echo Installing NordVPN...

winget install --id NordSecurity.NordVPN --exact --silent --accept-package-agreements --accept-source-agreements

if %errorlevel% neq 0 (
    echo Installation failed.
    pause
    exit /b 1
)

echo NordVPN installed successfully.
pause