@echo off
title Install FileZilla

echo Downloading FileZilla...

curl.exe -L --fail --retry 3 "https://download.filezilla-project.org/client/FileZilla_3.72.1_win64_sponsored2-setup.exe" -o "%TEMP%\FileZillaSetup.exe"

if errorlevel 1 (
    echo Download failed.
    pause
    exit /b 1
)

echo Starting installer...
start /wait "" "%TEMP%\FileZillaSetup.exe"

pause