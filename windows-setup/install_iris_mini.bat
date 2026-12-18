@echo off
setlocal
title Install Iris Mini

set "URL=https://github.com/danielng01/product-builds/raw/master/iris-mini/windows/iris-mini-0.4.1-installer.exe"
set "INSTALLER=%TEMP%\iris-mini-installer.exe"

echo Downloading Iris Mini...

curl.exe -f -L --retry 3 "%URL%" -o "%INSTALLER%"

if errorlevel 1 (
    echo Download failed.
    pause
    exit /b 1
)

echo Installing Iris Mini...

start /wait "" "%INSTALLER%" /S

if errorlevel 1 (
    echo Installation failed.
    pause
    exit /b 1
)

del /q "%INSTALLER%"

echo Iris Mini installed successfully.
exit /b 0