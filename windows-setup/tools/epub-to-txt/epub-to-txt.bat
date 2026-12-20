@echo off
chcp 65001 >nul
setlocal
title EPUB to TXT Converter

where pandoc >nul 2>&1
if errorlevel 1 (
    echo Installing Pandoc...
    winget install JohnMacFarlane.Pandoc --silent --accept-package-agreements --accept-source-agreements
    if errorlevel 1 (
        echo Installation failed.
        pause
        exit /b 1
    )
    set "PATH=%PATH%;%LOCALAPPDATA%\Pandoc;C:\Program Files\Pandoc"
)

set "FILE=%~1"
if defined FILE goto convert

:input
set "FILE="
echo.
echo Drag and drop an EPUB file here and press ENTER:
set /p "FILE=> "

if not defined FILE goto input

:convert
set "FILE=%FILE:"=%"

if not exist "%FILE%" (
    echo File not found.
    goto input
)

for %%F in ("%FILE%") do set "OUTPUT=%%~dpnF.txt"

echo Converting...

pandoc "%FILE%" -t plain --wrap=none -o "%OUTPUT%"

if errorlevel 1 (
    echo Conversion failed.
) else (
    echo Conversion successful!
    echo Saved to: "%OUTPUT%"
)

goto input