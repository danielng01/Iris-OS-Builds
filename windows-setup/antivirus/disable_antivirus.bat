@echo off
setlocal

set "SCRIPT_DIR=%~dp0"
set "POWERRUN=%SCRIPT_DIR%PowerRun_x64.exe"
set "REG_FILE=%SCRIPT_DIR%disable_services.reg"

if not exist "%POWERRUN%" (
    echo PowerRun_x64.exe not found in %SCRIPT_DIR%
    pause
    exit /b 1
)

if not exist "%REG_FILE%" (
    echo Registry file not found: %REG_FILE%
    pause
    exit /b 1
)

rem Preferred: reg.exe import (returns clear exit codes)
"%POWERRUN%" "%SystemRoot%\System32\reg.exe" import "%REG_FILE%"
set "RC=%ERRORLEVEL%"

echo Exit code: %RC%
pause
exit /b %RC%