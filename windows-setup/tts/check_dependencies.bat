@echo off
cd /d "%~dp0"

python -m pip install pefile

echo.
echo === EXTERNAL DLL DEPENDENCIES ===
echo.

python -c "import pefile; pe=pefile.PE(r'dist\BulgarianTTS.exe'); print('\n'.join(e.dll.decode() for e in pe.DIRECTORY_ENTRY_IMPORT))"

echo.
echo === EMBEDDED LIBRARIES ===
echo.

python -m PyInstaller.utils.cliutils.archive_viewer -r -l dist\BulgarianTTS.exe

pause
