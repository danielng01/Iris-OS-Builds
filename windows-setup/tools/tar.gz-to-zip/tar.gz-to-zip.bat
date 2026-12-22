
@echo off
chcp 65001 >nul
setlocal EnableExtensions DisableDelayedExpansion
title TAR.GZ to ZIP Converter

set "FILE=%~1"
if defined FILE goto convert

:input
set "FILE="
echo.
echo Drag and drop a TAR.GZ file here and press ENTER:
set /p "FILE=> "

if not defined FILE goto input

:convert
set "FILE=%FILE:"=%"

if not exist "%FILE%" (
    echo File not found.
    goto input
)

for %%F in ("%FILE%") do (
    set "OUTPUT=%%~dpnF.zip"
    set "EXT=%%~xF"
)

if /i "%EXT%"==".gz" (
    for %%F in ("%FILE%") do (
        for %%G in ("%%~dpnF") do set "OUTPUT=%%~dpnG.zip"
    )
) else if /i not "%EXT%"==".tgz" (
    echo Unsupported file format.
    goto input
)

set "WORKDIR=%TEMP%\tar-to-zip-%RANDOM%-%RANDOM%"

mkdir "%WORKDIR%"
if errorlevel 1 (
    echo Failed to create temporary directory.
    goto input
)

echo.
echo Extracting archive...

tar -xzf "%FILE%" -C "%WORKDIR%"

if errorlevel 1 (
    echo Extraction failed.
    rd /s /q "%WORKDIR%"
    goto input
)

echo Creating ZIP archive...

powershell -NoProfile -Command ^
    "$ErrorActionPreference = 'Stop';" ^
    "Add-Type -AssemblyName System.IO.Compression.FileSystem;" ^
    "if (Test-Path -LiteralPath $env:OUTPUT) { throw 'Output file already exists.' };" ^
    "[System.IO.Compression.ZipFile]::CreateFromDirectory($env:WORKDIR, $env:OUTPUT)"

if errorlevel 1 (
    echo Conversion failed.
) else (
    echo.
    echo Conversion successful!
    echo Saved to: "%OUTPUT%"
)

rd /s /q "%WORKDIR%"

goto input
