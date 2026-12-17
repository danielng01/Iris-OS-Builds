@echo off

winget install --id MSYS2.MSYS2 --exact --silent --accept-package-agreements --accept-source-agreements

C:\msys64\usr\bin\bash.exe -lc "pacman -S --needed --noconfirm mingw-w64-ucrt-x86_64-gcc"

pause