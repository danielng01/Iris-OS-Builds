@echo off
setlocal
title Bitllama Wallet Setup

echo ========================================
echo        BITLLAMA WALLET SETUP
echo ========================================
echo.

set "BITLLAMA_PRIVATE_KEY="

set /p "BITLLAMA_PRIVATE_KEY=Enter your private key: "

if not defined BITLLAMA_PRIVATE_KEY (
    echo [ERROR] Private key cannot be empty.
    pause
    exit /b 1
)

if /i not "%BITLLAMA_PRIVATE_KEY:~0,2%"=="0x" (
    set "BITLLAMA_PRIVATE_KEY=0x%BITLLAMA_PRIVATE_KEY%"
    echo [OK] Added 0x prefix.
) else (
    echo [OK] Prefix 0x already exists.
)

node -e "if (!/^0x[0-9a-fA-F]{64}$/.test(process.env.BITLLAMA_PRIVATE_KEY || '')) process.exit(1)"

if errorlevel 1 (
    echo [ERROR] Invalid private key format.
    echo [INFO] Expected 64 hexadecimal characters.
    pause
    exit /b 1
)

echo [OK] Private key format is valid.

setx BITLLAMA_PRIVATE_KEY "%BITLLAMA_PRIVATE_KEY%" >nul

if errorlevel 1 (
    echo [ERROR] Failed to save private key.
    pause
    exit /b 1
)

cls

echo ========================================
echo        BITLLAMA WALLET SETUP
echo ========================================
echo.
echo [OK] Private key saved successfully.
echo [OK] Environment variable configured.
echo [OK] Private key is ready for immediate use.
echo.

endlocal & set "BITLLAMA_PRIVATE_KEY=%BITLLAMA_PRIVATE_KEY%"
exit /b 0