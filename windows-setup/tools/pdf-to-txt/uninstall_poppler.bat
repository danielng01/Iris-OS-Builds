@echo off
title Uninstall Poppler

winget uninstall --id oschwartz10612.Poppler -e

if errorlevel 1 (
    echo Uninstallation failed.
    pause
    exit /b 1
)

echo Poppler uninstalled successfully.
pause