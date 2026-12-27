@echo off
setlocal
cd /d "%~dp0"
where gcc >nul 2>nul
if errorlevel 1 goto msvc
gcc -std=c11 -Wall -Wextra test_json.c -o test_json.exe
if errorlevel 1 exit /b 1
goto run
:msvc
cl /nologo /std:c11 /D_CRT_SECURE_NO_WARNINGS test_json.c /Fe:test_json.exe
if errorlevel 1 exit /b 1
:run
test_json.exe
exit /b %errorlevel%
