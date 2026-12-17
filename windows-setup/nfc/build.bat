@echo off
cd /d "%~dp0"

C:\msys64\ucrt64\bin\gcc.exe nfc.c -O2 -static -lwinscard -o nfc.exe

pause