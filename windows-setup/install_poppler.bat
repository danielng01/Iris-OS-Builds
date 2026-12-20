@echo off
title Install Poppler

echo Installing Poppler...

winget install --id oschwartz10612.Poppler -e --accept-package-agreements --accept-source-agreements

if errorlevel 1 (
    echo Installation failed.
    pause
    exit /b 1
)

echo Poppler installed successfully.
echo Restart CMD to refresh PATH.
pause