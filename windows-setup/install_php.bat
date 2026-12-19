@echo off
title Install PHP
echo Installing PHP...

winget install --id Microsoft.VCRedist.2015+.x64 --exact --silent --accept-package-agreements --accept-source-agreements

winget install --id PHP.PHP.8.4 --exact --silent --accept-package-agreements --accept-source-agreements

if errorlevel 1 (
    echo PHP installation failed.
    pause
    exit /b 1
)

echo PHP installed successfully.
echo Restart CMD to refresh PATH.
pause