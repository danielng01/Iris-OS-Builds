@echo off
setlocal
cd /d "%~dp0"
set "ARCHIVE=%~1"
if not defined ARCHIVE (
  set /p "ARCHIVE=Enter extracted ChatGPT export folder (blank = this folder): "
)
if not defined ARCHIVE set "ARCHIVE=%~dp0."
set "ARCHIVE=%ARCHIVE:"=%"
where py >nul 2>nul
if errorlevel 1 (
  python "%~dp0server.py" "%ARCHIVE%"
) else (
  py -3 "%~dp0server.py" "%ARCHIVE%"
)
if errorlevel 1 pause
