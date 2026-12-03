@echo off
title Bitllama - Configure Mining Wallet
cd /d "%~dp0"

setlocal

echo ============================================================
echo                 BITLLAMA WALLET SETUP
echo ============================================================
echo.
echo Network: Arbitrum One
echo Payment: USDC
echo.

if not exist "earn_money.bat" (
    echo [ERROR] earn_money.bat not found.
    pause
    exit /b 1
)

:input
set "WALLET="
set /p "WALLET=Enter your Ethereum wallet address: "

powershell -NoProfile -Command "if ($env:WALLET -cmatch '^0x[0-9a-fA-F]{40}$') { exit 0 } else { exit 1 }"

if errorlevel 1 (
    echo.
    echo [ERROR] Invalid Ethereum wallet address.
    echo.
    goto input
)

powershell -NoProfile -Command "$ErrorActionPreference='Stop'; $p='earn_money.bat'; $s=[IO.File]::ReadAllText($p); $r='(?m)^set \x22BITLLAMA_WALLET=[^\r\n]*\x22'; if ($s -notmatch $r) { throw 'Wallet setting not found' }; $s=[regex]::Replace($s,$r,('set '+[char]34+'BITLLAMA_WALLET='+$env:WALLET+[char]34)); [IO.File]::WriteAllText($p,$s,[Text.UTF8Encoding]::new($false))"

if errorlevel 1 (
    echo [ERROR] Failed to update earn_money.bat.
    pause
    exit /b 1
)

echo.
echo ============================================================
echo [OK] Wallet configured successfully.
echo.
echo Wallet: %WALLET%
echo Network: Arbitrum One
echo File: earn_money.bat
echo.
echo You can now run earn_money.bat to earn USDC.
echo ============================================================
echo.

pause
endlocal