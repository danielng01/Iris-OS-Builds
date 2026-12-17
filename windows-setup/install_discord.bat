@echo off
title Discord Installer

echo Installing Discord...

winget install --id Discord.Discord --exact --silent --accept-package-agreements --accept-source-agreements

if errorlevel 1 (
    echo Installation failed.
) else (
    echo Discord installed successfully.
)

pause