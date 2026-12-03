@echo off
title Bitllama Client
cd /d "%~dp0"

set "BITLLAMA_MAX_PAYMENT=0.01"
set "PEER=http://localhost:11436"
set "OLLAMA_URL=http://localhost:11434"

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

:models
cls
set "MODEL="

echo ========================================
echo            BITLLAMA CLIENT
echo ========================================
echo.
echo Available models:
echo.

for /f "usebackq delims=" %%M in (`powershell -NoProfile -Command "$ErrorActionPreference='Stop'; try { $models=@((Invoke-RestMethod '%OLLAMA_URL%/api/tags').models); if($models.Count -eq 0){throw 'No models installed'}; for($i=0;$i -lt $models.Count;$i++){[Console]::Error.WriteLine(('[{0}] {1}' -f ($i+1),$models[$i].name))}; do {[Console]::Error.Write('Select model: '); $n=0; $valid=[int]::TryParse([Console]::ReadLine(),[ref]$n)} until ($valid -and $n -ge 1 -and $n -le $models.Count); Write-Output $models[$n-1].name } catch {[Console]::Error.WriteLine($_.Exception.Message); exit 1}"`) do set "MODEL=%%M"

if not defined MODEL (
    echo.
    echo [ERROR] Cannot select an Ollama model.
    echo Make sure Ollama is running and has models.
    pause
    exit /b 1
)

cls

echo ========================================
echo            BITLLAMA CLIENT
echo ========================================
echo.
echo Network: Arbitrum One
echo Peer: %PEER%
echo Model: %MODEL%
echo Maximum payment: %BITLLAMA_MAX_PAYMENT% USDC
echo.
echo /models - Change model
echo /clear  - Clear terminal
echo exit    - Quit
echo.

:chat
set "PROMPT="
set /p "PROMPT=Enter your prompt: "

if not defined PROMPT goto chat
if /i "%PROMPT%"=="exit" exit /b 0
if /i "%PROMPT%"=="/models" goto models
if /i "%PROMPT%"=="/clear" (
    cls
    goto chat
)

node bitllama.mjs client "%PEER%" "%MODEL%" "%PROMPT%"

echo.
goto chat