
@echo off
cd /d "%TEMP%"

del ControlVault2.exe 2>nul

powershell -NoProfile -Command ^
"$ErrorActionPreference='Stop'; ^
Invoke-WebRequest ^
-Uri 'https://dl.dell.com/FOLDER06059997M/4/Dell-ControlVault2-Driver-and-Firmware_N23KC_WIN64_4.12.5.8_A21_03.EXE' ^
-UserAgent 'Mozilla/5.0' ^
-OutFile 'ControlVault2.exe'; ^
$f=Get-Item 'ControlVault2.exe'; ^
Write-Host 'Downloaded bytes:' $f.Length; ^
$b=[IO.File]::ReadAllBytes($f.FullName); ^
if($f.Length -lt 100000 -or $b[0] -ne 77 -or $b[1] -ne 90){throw 'Invalid EXE file'}"

if errorlevel 1 (
    echo Download failed.
    pause
    exit /b 1
)

start /wait ControlVault2.exe
pause
