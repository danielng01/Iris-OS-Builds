@echo off
cd /d "%~dp0"

gcc pdf-to-txt.c -o pdf-to-txt.exe -O2 -s -static -mwindows -lshell32 -lcomdlg32 -lgdi32 -luser32

if errorlevel 1 (
    echo Build failed.
    pause
    exit /b 1
)

echo Build successful.
start "" pdf-to-txt.exe
pause
