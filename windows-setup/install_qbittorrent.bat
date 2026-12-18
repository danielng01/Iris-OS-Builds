@echo off
title Install qBittorrent

echo Installing qBittorrent...

winget install --id qBittorrent.qBittorrent -e --silent --accept-package-agreements --accept-source-agreements

if %errorlevel% equ 0 (
    echo qBittorrent installed successfully.
) else (
    echo Installation failed.
)

pause