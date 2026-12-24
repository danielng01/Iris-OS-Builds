
@echo off
cd /d "%~dp0"
setlocal

set "PYTHON=.venv\Scripts\python.exe"
set "MODE=%~1"
set "BUILD_MODE=--onefile"
set "CLEAN_FLAG="

if /I "%MODE%"=="dev" (
    set "BUILD_MODE=--onedir"
)

if /I "%MODE%"=="clean" (
    set "CLEAN_FLAG=--clean"
    if exist ".venv\.requirements-installed.txt" (
        del ".venv\.requirements-installed.txt"
    )
)

if not exist "%PYTHON%" (
    echo Creating virtual environment...
    py -3 -m venv .venv
    if errorlevel 1 goto fail
)

if not exist ".venv\.requirements-installed.txt" goto install

fc /b requirements.txt ".venv\.requirements-installed.txt" >nul 2>&1
if errorlevel 1 goto install

"%PYTHON%" -m PyInstaller --version >nul 2>&1
if errorlevel 1 goto install

goto build

:install

echo Installing dependencies...

"%PYTHON%" -m pip install --upgrade pip
if errorlevel 1 goto fail

"%PYTHON%" -m pip install -r requirements.txt pyinstaller tzdata
if errorlevel 1 goto fail

copy /Y requirements.txt ".venv\.requirements-installed.txt" >nul
if errorlevel 1 goto fail

:build

echo.
echo Starting build...
echo Mode: %BUILD_MODE%
echo Started: %TIME%
echo.

"%PYTHON%" -m PyInstaller ^
    --noconfirm %CLEAN_FLAG% %BUILD_MODE% --console --noupx ^
    --name server ^
    --workpath "build\%BUILD_MODE:~2%" ^
    --distpath "dist\%BUILD_MODE:~2%" ^
    --collect-all PIL ^
    --collect-all cairosvg ^
    --collect-all cairocffi ^
    --collect-all matplotlib ^
    --collect-all trimesh ^
    --collect-all numpy ^
    --collect-all scipy ^
    --collect-all networkx ^
    --collect-all rtree ^
    --collect-all shapely ^
    --collect-all midiutil ^
    --collect-all edge_tts ^
    --collect-all pyttsx3 ^
    --collect-all moviepy ^
    --collect-all reportlab ^
    --collect-all openpyxl ^
    --collect-all docx ^
    --collect-all pptx ^
    --collect-all pandas ^
    --collect-all imageio ^
    --collect-all imageio_ffmpeg ^
    --collect-all pygltflib ^
    --collect-all tzdata ^
    --hidden-import pyttsx3.drivers.sapi5 ^
    --hidden-import win32com.client ^
    --hidden-import runpy ^
    server.py

if errorlevel 1 goto fail

if /I "%MODE%"=="dev" goto dev_success

copy /Y "dist\onefile\server.exe" "server.exe"
if errorlevel 1 goto fail

echo.
echo BUILD SUCCESSFUL
echo Output: %CD%\server.exe
echo Finished: %TIME%
pause
exit /b 0

:dev_success

echo.
echo DEVELOPMENT BUILD SUCCESSFUL
echo Output: %CD%\dist\onedir\server\server.exe
echo Finished: %TIME%
pause
exit /b 0

:fail

echo.
echo BUILD FAILED
pause
exit /b 1
