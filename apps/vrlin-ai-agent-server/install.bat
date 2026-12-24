@echo off
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Creating virtual environment...
    py -3 -m venv .venv
    if errorlevel 1 goto fail
)

set "PYTHON=.venv\Scripts\python.exe"

echo Updating pip...
"%PYTHON%" -m pip install --upgrade pip setuptools wheel
if errorlevel 1 goto fail

echo Installing and updating libraries...
"%PYTHON%" -m pip install --upgrade -r requirements.txt
if errorlevel 1 goto fail

echo Checking dependencies...
"%PYTHON%" -m pip check
if errorlevel 1 goto fail

echo Testing 3D libraries...
"%PYTHON%" -c "import trimesh, numpy, scipy, networkx, rtree, shapely; m = trimesh.creation.box(); m.fix_normals(); print('Trimesh:', trimesh.__version__); print('Watertight:', m.is_watertight)"
if errorlevel 1 goto fail

echo.
echo Installation complete.
pause
exit /b 0

:fail
echo.
echo Installation failed. Check Python and pip errors above.
pause
exit /b 1