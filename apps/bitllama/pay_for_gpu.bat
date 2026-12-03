@echo off
title Bitllama Client
cd /d "%~dp0"

set "BITLLAMA_MAX_PAYMENT=0.01"
set "MODEL=smollm2:360m"
set "PEER=http://localhost:11436"

where node >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Node.js is not installed.
    echo Download it from https://nodejs.org/
    pause
    exit /b 1
)

if not exist "node_modules\" goto install
if not exist "node_modules\express\package.json" goto install

goto start

:install
echo [INFO] Installing dependencies...
echo.

call npm ci

if errorlevel 1 (
    echo [ERROR] Dependency installation failed.
    pause
    exit /b 1
)

echo.
echo [OK] Dependencies installed successfully.
echo.

:start
if not defined BITLLAMA_PRIVATE_KEY (
    echo [INFO] BITLLAMA_PRIVATE_KEY is not configured.
    echo [INFO] Starting private key configuration...
    echo.

    if not exist "set_private_key_for_payments.bat" (
        echo [ERROR] Configuration script not found.
        pause
        exit /b 1
    )

    call "%~dp0set_private_key_for_payments.bat"
)

if not defined BITLLAMA_PRIVATE_KEY (
    echo [ERROR] BITLLAMA_PRIVATE_KEY is still not configured.
    pause
    exit /b 1
)

echo Starting Bitllama Client...
echo Network: Arbitrum One
echo Peer: %PEER%
echo Model: %MODEL%
echo Maximum payment: %BITLLAMA_MAX_PAYMENT% USDC
echo Type exit to quit.
echo.

:chat
set "PROMPT="
set /p "PROMPT=Enter your prompt: "

if not defined PROMPT goto chat
if /i "%PROMPT%"=="exit" exit /b 0

node bitllama.mjs client "%PEER%" "%MODEL%" "%PROMPT%"

echo.
goto chat