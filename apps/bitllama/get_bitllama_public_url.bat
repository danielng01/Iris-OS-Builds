@echo off
chcp 65001 >nul
title Cloudflared Tunnel
color 0A

set "INSTALL_DIR=%LOCALAPPDATA%\Programs\Cloudflared"
set "EXE=%INSTALL_DIR%\cloudflared.exe"
set "PATH=%INSTALL_DIR%;%PATH%"

where cloudflared >nul 2>&1
if not errorlevel 1 goto update_path

echo [INFO] Cloudflared is not installed.
echo [INFO] Downloading Cloudflared...

if not exist "%INSTALL_DIR%" mkdir "%INSTALL_DIR%"

curl.exe -fL "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe" -o "%EXE%"

if errorlevel 1 (
    echo [ERROR] Download failed.
    pause
    exit /b 1
)

echo [OK] Cloudflared installed successfully.

:update_path
echo [INFO] Updating permanent PATH...

powershell -NoProfile -Command "$dir=$env:INSTALL_DIR; $p=[Environment]::GetEnvironmentVariable('Path','User'); if (($p -split ';') -notcontains $dir) { [Environment]::SetEnvironmentVariable('Path', (($p.TrimEnd(';') + ';' + $dir).TrimStart(';')), 'User') }"

cloudflared --version

echo.
echo ========================================
echo          CLOUDFLARED TUNNEL
echo ========================================
echo.
echo Local URL: http://localhost:11436
echo Press Ctrl+C to stop the tunnel.
echo.

cloudflared tunnel --url http://localhost:11436

pause