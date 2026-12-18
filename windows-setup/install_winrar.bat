@echo off
title WinRAR Installer

echo Installing WinRAR...

winget install --id RARLab.WinRAR --exact --silent --accept-package-agreements --accept-source-agreements

if %errorlevel% neq 0 (
    echo Installation failed.
) else (
    echo WinRAR installed successfully.
)

pause