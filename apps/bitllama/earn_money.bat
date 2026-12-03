
@echo off
title Bitllama GPU Node
cd /d "%~dp0"

set "BITLLAMA_WALLET=0x292904ef5827bcbc89b073c0774467a7572a5827"
set "BITLLAMA_PRICE=0.01"
set "PORT=11436"
set "BITLLAMA_URL=http://localhost:%PORT%"
set "OLLAMA_URL=http://127.0.0.1:11434"

where node >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Node.js is not installed.
    echo Download it from https://nodejs.org/
    pause
    exit /b 1
)

if not exist "node_modules\" goto install
if not exist "node_modules\express\package.json" goto install

goto check_ollama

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

:check_ollama
echo [INFO] Checking Ollama...

curl.exe -fsS --max-time 3 "%OLLAMA_URL%/api/tags" >nul 2>&1
if not errorlevel 1 goto ollama_ready

where ollama >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Ollama is not installed or is missing from PATH.
    echo Download it from https://ollama.com/download
    pause
    exit /b 1
)

echo [INFO] Starting Ollama server...

set "OLLAMA_HOST=127.0.0.1:11434"
start "Ollama Server" /min ollama serve

set /a ATTEMPTS=0

:wait_ollama
timeout /t 1 /nobreak >nul

curl.exe -fsS --max-time 2 "%OLLAMA_URL%/api/tags" >nul 2>&1
if not errorlevel 1 goto ollama_ready

set /a ATTEMPTS+=1

if %ATTEMPTS% GEQ 60 (
    echo [ERROR] Ollama failed to start.
    pause
    exit /b 1
)

echo [INFO] Waiting for Ollama... %ATTEMPTS%/60
goto wait_ollama

:ollama_ready
echo [OK] Ollama is running.
echo.

:start
echo ============================================================
echo                    BITLLAMA GPU NODE
echo ============================================================
echo.
echo Website:    https://bitllama.app/
echo Network:    Arbitrum One
echo Wallet:     %BITLLAMA_WALLET%
echo Price:      %BITLLAMA_PRICE% USDC per request
echo Ollama:     %OLLAMA_URL%
echo Pricing:    %BITLLAMA_URL%/api/pricing
echo Port:       %PORT%
echo.
echo ============================================================
echo AVAILABLE MODELS
echo ============================================================
echo.

ollama list

echo.
echo ============================================================
echo SEND A PROMPT
echo ============================================================
echo.
echo Open another terminal in this directory:
echo.
echo set_private_key_for_payments.bat
echo.
echo node bitllama.mjs client "%BITLLAMA_URL%" "smollm2:360m" "Hello"
echo.
echo Or use the interactive client:
echo.
echo pay_for_gpu.bat
echo.
echo ============================================================
echo MAKE YOUR GPU AVAILABLE WORLDWIDE
echo ============================================================
echo.
echo winget install Cloudflare.cloudflared
echo cloudflared tunnel --url %BITLLAMA_URL%
echo.
echo Send a remote prompt:
echo.
echo node bitllama.mjs client "https://YOUR-TUNNEL.trycloudflare.com" "smollm2:360m" "Hello"
echo.
echo ============================================================
echo Starting Bitllama GPU Node...
echo ============================================================
echo.
echo Website:    https://bitllama.app/
echo Network:    Arbitrum One
echo Wallet:     %BITLLAMA_WALLET%
echo Price:      %BITLLAMA_PRICE% USDC per request
echo Ollama:     %OLLAMA_URL%
echo Bitllama:   %BITLLAMA_URL%
echo.

node bitllama.mjs server

pause
