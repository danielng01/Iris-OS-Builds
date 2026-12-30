
@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0"

set "ROOT=%CD%"
set "BUILD=%ROOT%\..\litebrowser-build"
set "VENDOR=%ROOT%\vendor"
set "SRC=%ROOT%\src"

if /i "%~1"=="mingw" goto mingw

set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
set "VS="

if exist "%VSWHERE%" for /f "usebackq tokens=*" %%i in (`"%VSWHERE%" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VS=%%i"

if not defined VS goto mingw

call "%VS%\VC\Auxiliary\Build\vcvars64.bat" >nul
if errorlevel 1 goto failed

if not exist "%BUILD%\msvc" mkdir "%BUILD%\msvc"
if not exist "%BUILD%\temp" mkdir "%BUILD%\temp"

set "TEMP=%BUILD%\temp"
set "TMP=%TEMP%"

pushd "%BUILD%\msvc" || goto failed

set "BASE=/nologo /c /MP4 /utf-8 /O1 /Os /Gy /Gw /MT /DNDEBUG /D_CRT_SECURE_NO_WARNINGS /D_CRT_NONSTDC_NO_DEPRECATE /D_WIN32_WINNT=0x0A00"

set INC=/I"%VENDOR%\litehtml\include" /I"%VENDOR%\litehtml\include\litehtml" /I"%VENDOR%\litehtml\src\gumbo\include" /I"%VENDOR%\quickjs"

echo Compiling Gumbo...

cl %BASE% /TC /std:c11 %INC% /I"%VENDOR%\litehtml\src\gumbo\include\gumbo" /I"%VENDOR%\litehtml\src\gumbo\visualc\include" "%VENDOR%\litehtml\src\gumbo\*.c"

if errorlevel 1 goto failed

echo Compiling QuickJS-NG...

cl %BASE% /TC /std:c11 /DWIN32_LEAN_AND_MEAN /experimental:c11atomics /bigobj "%VENDOR%\quickjs\*.c"

if errorlevel 1 goto failed

echo Compiling LiteBrowser and litehtml...

cl %BASE% /TP /std:c++17 /permissive- /EHsc /bigobj /DNOMINMAX %INC% "%VENDOR%\litehtml\src\*.cpp" "%SRC%\*.cpp"

if errorlevel 1 goto failed

echo Linking...

link /nologo /subsystem:windows /stack:8388608 /incremental:no /opt:ref /opt:icf /out:"%BUILD%\LiteBrowser.exe" *.obj kernel32.lib user32.lib gdi32.lib gdiplus.lib winhttp.lib psapi.lib comdlg32.lib shell32.lib shlwapi.lib ole32.lib uuid.lib advapi32.lib bcrypt.lib

if errorlevel 1 goto failed

popd
goto ok

:mingw

where g++ >nul 2>nul || goto missing

if not exist "%BUILD%\mingw" mkdir "%BUILD%\mingw"
if not exist "%BUILD%\temp" mkdir "%BUILD%\temp"

set "TEMP=%BUILD%\temp"
set "TMP=%TEMP%"

pushd "%BUILD%\mingw" || goto failed

set F=-Os -ffunction-sections -fdata-sections -DNDEBUG -D_WIN32_WINNT=0x0A00 -I"%VENDOR%\litehtml\include" -I"%VENDOR%\litehtml\include\litehtml" -I"%VENDOR%\litehtml\src\gumbo\include" -I"%VENDOR%\quickjs"

(for %%F in ("%VENDOR%\litehtml\src\gumbo\*.c") do @echo "%%~fF") >cfiles.rsp
(for %%F in ("%VENDOR%\quickjs\*.c") do @echo "%%~fF") >>cfiles.rsp
(for %%F in ("%VENDOR%\litehtml\src\*.cpp") do @echo "%%~fF") >cppfiles.rsp
(for %%F in ("%SRC%\*.cpp") do @echo "%%~fF") >>cppfiles.rsp

echo Compiling C sources...

gcc %F% -std=gnu11 -I"%VENDOR%\litehtml\src\gumbo\include\gumbo" -c @cfiles.rsp

if errorlevel 1 goto failed

echo Compiling C++ sources...

g++ %F% -std=c++17 -c @cppfiles.rsp

if errorlevel 1 goto failed

(for %%F in (*.o) do @echo "%%F") >objects.rsp

echo Linking...

g++ -static -municode -mwindows -s -Wl,--gc-sections,--stack,8388608 -o "%BUILD%\LiteBrowser.exe" @objects.rsp -lgdiplus -lshlwapi -lwinhttp -lpsapi -lcomdlg32 -lole32 -lshell32 -lgdi32 -luser32 -luuid -lbcrypt

if errorlevel 1 goto failed

popd

:ok

echo.
for %%F in ("%BUILD%\LiteBrowser.exe") do echo Built %%~fF [%%~zF bytes]

if /i "%~1"=="test" call "%ROOT%\test.bat"

exit /b %errorlevel%

:missing
echo Install Visual Studio 2022 Desktop development with C++ or MinGW-w64 x64 POSIX.

:failed
echo Build failed. See the first error above.
exit /b 1
