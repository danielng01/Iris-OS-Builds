
@echo off
setlocal
title Node.js Uninstaller

set "SCRIPT_PATH=%~f0"
set "NODE_PATH=%ProgramFiles%\nodejs"
set "NPM_PATH=%APPDATA%\npm"

if /i "%~1"=="--uninstall" goto uninstall

:main

echo [INFO] Requesting administrator permissions...

powershell.exe -NoProfile -Command ^
    "$ErrorActionPreference = 'Stop';" ^
    "$p = Start-Process -FilePath $env:SCRIPT_PATH -ArgumentList '--uninstall' -Verb RunAs -Wait -PassThru;" ^
    "exit $p.ExitCode"

if errorlevel 1 goto failed

echo [INFO] Removing user npm files...

if exist "%APPDATA%\npm" rmdir /s /q "%APPDATA%\npm"
if exist "%APPDATA%\npm-cache" rmdir /s /q "%APPDATA%\npm-cache"
if exist "%LOCALAPPDATA%\npm-cache" rmdir /s /q "%LOCALAPPDATA%\npm-cache"

echo [INFO] Cleaning user PATH...

powershell.exe -NoProfile -Command ^
    "$ErrorActionPreference = 'Stop';" ^
    "$remove = @($env:NODE_PATH, $env:NPM_PATH);" ^
    "$current = [Environment]::GetEnvironmentVariable('Path', 'User');" ^
    "$items = @($current -split ';' | Where-Object { $_ -and ($remove -notcontains [Environment]::ExpandEnvironmentVariables($_.Trim().TrimEnd('\'))) });" ^
    "[Environment]::SetEnvironmentVariable('Path', ($items -join ';'), 'User');"

if errorlevel 1 goto failed

echo [INFO] Refreshing current PATH...

for /f "delims=" %%P in ('powershell.exe -NoProfile -Command "[Environment]::ExpandEnvironmentVariables([Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User'))"') do set "PATH=%%P"

where node >nul 2>&1
if not errorlevel 1 goto remaining

where npm >nul 2>&1
if not errorlevel 1 goto remaining

echo.
echo [OK] Node.js uninstalled.
echo [OK] npm uninstalled.
echo [OK] npm cache removed.
echo [OK] Permanent PATH cleaned.
echo.

endlocal & set "PATH=%PATH%"

pause
exit /b 0

:uninstall

echo [INFO] Stopping Node.js processes...

taskkill /F /IM node.exe >nul 2>&1

echo [INFO] Uninstalling Node.js...

powershell.exe -NoProfile -Command ^
    "$ErrorActionPreference = 'Stop';" ^
    "$roots = @('HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*', 'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*');" ^
    "$apps = Get-ItemProperty $roots -ErrorAction SilentlyContinue | Where-Object { $_.DisplayName -eq 'Node.js' -and $_.WindowsInstaller -eq 1 };" ^
    "foreach ($app in $apps) {" ^
    "Write-Host ('[INFO] Removing Node.js ' + $app.DisplayVersion);" ^
    "$p = Start-Process msiexec.exe -ArgumentList @('/x', $app.PSChildName, '/qn', '/norestart') -Wait -PassThru;" ^
    "if ($p.ExitCode -notin @(0,1605,3010)) { throw ('Uninstall failed: ' + $p.ExitCode) }" ^
    "}"

if errorlevel 1 exit /b 1

echo [INFO] Removing remaining Node.js files...

if exist "%NODE_PATH%" rmdir /s /q "%NODE_PATH%"
if exist "%NODE_PATH%" exit /b 1

echo [INFO] Cleaning system PATH...

powershell.exe -NoProfile -Command ^
    "$ErrorActionPreference = 'Stop';" ^
    "$current = [Environment]::GetEnvironmentVariable('Path', 'Machine');" ^
    "$items = @($current -split ';' | Where-Object { $_ -and ([Environment]::ExpandEnvironmentVariables($_.Trim().TrimEnd('\')) -ne $env:NODE_PATH) });" ^
    "[Environment]::SetEnvironmentVariable('Path', ($items -join ';'), 'Machine');"

if errorlevel 1 exit /b 1

exit /b 0

:remaining

echo [WARNING] Another Node.js installation was found.
where node 2>nul
where npm 2>nul
pause
exit /b 1

:failed

echo [ERROR] Node.js uninstallation failed.
pause
exit /b 1
