@echo off
setlocal
title Install Node.js LTS

REM Request administrator privileges
fltmc >nul 2>&1
if errorlevel 1 (
    powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit /b
)

echo Installing Node.js LTS...

winget install --id OpenJS.NodeJS.LTS --exact --silent --accept-package-agreements --accept-source-agreements

if errorlevel 1 (
    echo Installation failed!
    pause
    exit /b 1
)

REM Permanently update system PATH without duplicates
powershell -NoProfile -Command ^
    "$dir = Join-Path $env:ProgramFiles 'nodejs';" ^
    "$path = [Environment]::GetEnvironmentVariable('Path', 'Machine');" ^
    "if (($path -split ';') -notcontains $dir) {" ^
    "    [Environment]::SetEnvironmentVariable('Path', ($path.TrimEnd(';') + ';' + $dir), 'Machine');" ^
    "    Write-Host 'System PATH updated successfully';" ^
    "} else {" ^
    "    Write-Host 'Node.js already in system PATH';" ^
    "}"

REM Update PATH for the current session
set "PATH=%PATH%;%ProgramFiles%\nodejs"

echo.
echo Installation completed successfully!
echo.

node --version
call npm --version
call npx --version

echo.
pause