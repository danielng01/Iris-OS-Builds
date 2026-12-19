@echo off
chcp 65001 >nul
title Install Jekyll

echo Installing Ruby with DevKit...
winget install --id RubyInstallerTeam.RubyWithDevKit.3.3 -e --silent --accept-package-agreements --accept-source-agreements

echo Refreshing PATH...
for /f "delims=" %%i in ('powershell -NoProfile -Command "[Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User')"') do set "PATH=%%i;%PATH%"

where ruby >nul 2>&1
if errorlevel 1 (
    echo Ruby not found. Restart CMD and run again.
    pause
    exit /b 1
)

echo Installing MSYS2 and development tools...
call ridk install 1 2 3
if errorlevel 1 goto failed

echo Installing Jekyll and Bundler...
call gem install jekyll bundler --no-document
if errorlevel 1 goto failed

echo.
echo Installation complete!
ruby -v
call jekyll -v
call bundle -v

pause
exit /b 0

:failed
echo Installation failed.
pause
exit /b 1