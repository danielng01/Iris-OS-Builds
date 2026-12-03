
@echo off
setlocal
title Node.js Installer

set "NODE_PATH=%ProgramFiles%\nodejs"
set "NPM_PATH=%APPDATA%\npm"
set "INSTALLER=%TEMP%\nodejs-installer.msi"
set "SCRIPT_PATH=%~f0"

if /i "%~1"=="--install" goto install

:main

echo [INFO] Checking Node.js...

if exist "%NODE_PATH%\node.exe" (
    if exist "%NODE_PATH%\npm.cmd" goto update_path
)

echo [INFO] Requesting administrator permissions...

powershell.exe -NoProfile -Command ^
    "$ErrorActionPreference = 'Stop';" ^
    "$p = Start-Process -FilePath $env:SCRIPT_PATH -ArgumentList '--install' -Verb RunAs -Wait -PassThru;" ^
    "exit $p.ExitCode"

if errorlevel 1 goto failed

:update_path

echo [INFO] Updating permanent PATH...

if not exist "%NPM_PATH%" mkdir "%NPM_PATH%"

powershell.exe -NoProfile -ExecutionPolicy Bypass -Command ^
    "$ErrorActionPreference = 'Stop';" ^
    "$paths = @($env:NODE_PATH, $env:NPM_PATH);" ^
    "$current = [Environment]::GetEnvironmentVariable('Path', 'User');" ^
    "$items = @($current -split ';' | Where-Object { $_ });" ^
    "foreach ($p in $paths) { if ($items -notcontains $p) { $items += $p } };" ^
    "[Environment]::SetEnvironmentVariable('Path', ($items -join ';'), 'User');"

if errorlevel 1 goto failed

endlocal & set "PATH=%NODE_PATH%;%NPM_PATH%;%PATH%"

echo.
echo [INFO] Checking versions...

node --version
if errorlevel 1 goto failed

call npm.cmd --version
if errorlevel 1 goto failed

echo.
echo [OK] Node.js and npm are installed.
echo [OK] Permanent PATH configured.

pause
exit /b 0

:install

echo [INFO] Downloading latest Node.js LTS...

powershell.exe -NoProfile -ExecutionPolicy Bypass -Command ^
    "$ErrorActionPreference = 'Stop';" ^
    "$releases = Invoke-RestMethod 'https://nodejs.org/dist/index.json';" ^
    "$release = $releases | Where-Object { $_.lts } | Select-Object -First 1;" ^
    "$cpu = if ($env:PROCESSOR_ARCHITEW6432) { $env:PROCESSOR_ARCHITEW6432 } else { $env:PROCESSOR_ARCHITECTURE };" ^
    "$arch = switch ($cpu) { 'ARM64' { 'arm64' } 'x86' { 'x86' } default { 'x64' } };" ^
    "$version = $release.version;" ^
    "$url = 'https://nodejs.org/dist/' + $version + '/node-' + $version + '-' + $arch + '.msi';" ^
    "Write-Host ('[INFO] Version: ' + $version);" ^
    "Invoke-WebRequest -Uri $url -OutFile $env:INSTALLER -UseBasicParsing;"

if errorlevel 1 exit /b 1

echo [INFO] Installing Node.js...

start "" /wait msiexec.exe /i "%INSTALLER%" /qn /norestart

set "RESULT=%ERRORLEVEL%"

del /q "%INSTALLER%" >nul 2>&1

if "%RESULT%"=="0" exit /b 0
if "%RESULT%"=="3010" exit /b 0

exit /b 1

:failed

echo [ERROR] Node.js setup failed.
pause
exit /b 1
