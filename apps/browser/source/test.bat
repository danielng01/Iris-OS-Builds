@echo off
setlocal
cd /d "%~dp0"
set "EXE=build\LiteBrowser.exe"
if exist "LiteBrowser.exe" set "EXE=LiteBrowser.exe"
if not exist "%EXE%" (echo Build LiteBrowser first. & exit /b 1)
if not exist build mkdir build
start "" /wait "%EXE%" --self-test >"build\self-test.txt" 2>&1
set "RESULT=%ERRORLEVEL%"
type "build\self-test.txt"
echo Self-test exit code %RESULT%
if not "%RESULT%"=="0" echo See README.md for details.
exit /b %RESULT%
