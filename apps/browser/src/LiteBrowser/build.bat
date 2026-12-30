@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0"
if /i "%~1"=="mingw" goto mingw
set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
set "VS="
if exist "%VSWHERE%" for /f "usebackq tokens=*" %%i in (`"%VSWHERE%" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VS=%%i"
if not defined VS goto mingw
call "%VS%\VC\Auxiliary\Build\vcvars64.bat" >nul
if errorlevel 1 goto failed
if not exist build\msvc mkdir build\msvc
if not exist build\temp mkdir build\temp
set "TEMP=%CD%\build\temp"
set "TMP=%TEMP%"
pushd build\msvc || goto failed
set "BASE=/nologo /c /MP4 /utf-8 /O1 /Os /Gy /Gw /MT /DNDEBUG /D_CRT_SECURE_NO_WARNINGS /D_CRT_NONSTDC_NO_DEPRECATE /D_WIN32_WINNT=0x0A00"
set "INC=/I..\..\vendor\litehtml\include /I..\..\vendor\litehtml\include\litehtml /I..\..\vendor\litehtml\src\gumbo\include /I..\..\vendor\quickjs"
echo Compiling Gumbo...
cl %BASE% /TC /std:c11 %INC% /I..\..\vendor\litehtml\src\gumbo\include\gumbo /I..\..\vendor\litehtml\src\gumbo\visualc\include ..\..\vendor\litehtml\src\gumbo\*.c
if errorlevel 1 goto failed
echo Compiling QuickJS-NG...
cl %BASE% /TC /std:c11 /DWIN32_LEAN_AND_MEAN /experimental:c11atomics /bigobj ..\..\vendor\quickjs\*.c
if errorlevel 1 goto failed
echo Compiling LiteBrowser and litehtml...
cl %BASE% /TP /std:c++17 /permissive- /EHsc /bigobj /DNOMINMAX %INC% ..\..\vendor\litehtml\src\*.cpp ..\..\src\*.cpp
if errorlevel 1 goto failed
link /nologo /subsystem:windows /stack:8388608 /incremental:no /opt:ref /opt:icf /out:..\LiteBrowser.exe *.obj kernel32.lib user32.lib gdi32.lib gdiplus.lib winhttp.lib psapi.lib comdlg32.lib shell32.lib shlwapi.lib ole32.lib uuid.lib advapi32.lib bcrypt.lib
if errorlevel 1 goto failed
popd
goto ok
:mingw
where g++ >nul 2>nul || goto missing
if not exist build\mingw mkdir build\mingw
if not exist build\temp mkdir build\temp
set "TEMP=%CD%\build\temp"
set "TMP=%TEMP%"
pushd build\mingw || goto failed
set "F=-Os -ffunction-sections -fdata-sections -DNDEBUG -D_WIN32_WINNT=0x0A00 -I../../vendor/litehtml/include -I../../vendor/litehtml/include/litehtml -I../../vendor/litehtml/src/gumbo/include -I../../vendor/quickjs"
(for %%F in (..\..\vendor\litehtml\src\gumbo\*.c) do @echo ../../vendor/litehtml/src/gumbo/%%~nxF) >cfiles.rsp
(for %%F in (..\..\vendor\quickjs\*.c) do @echo ../../vendor/quickjs/%%~nxF) >>cfiles.rsp
(for %%F in (..\..\vendor\litehtml\src\*.cpp) do @echo ../../vendor/litehtml/src/%%~nxF) >cppfiles.rsp
(for %%F in (..\..\src\*.cpp) do @echo ../../src/%%~nxF) >>cppfiles.rsp
gcc %F% -std=gnu11 -I../../vendor/litehtml/src/gumbo/include/gumbo -c @cfiles.rsp
if errorlevel 1 goto failed
g++ %F% -std=c++17 -c @cppfiles.rsp
if errorlevel 1 goto failed
(for %%F in (*.o) do @echo %%F) >objects.rsp
g++ -static -municode -mwindows -s -Wl,--gc-sections,--stack,8388608 -o ../LiteBrowser.exe @objects.rsp -lgdiplus -lshlwapi -lwinhttp -lpsapi -lcomdlg32 -lole32 -lshell32 -lgdi32 -luser32 -luuid -lbcrypt
if errorlevel 1 goto failed
popd
:ok
for %%F in ("build\LiteBrowser.exe") do echo Built %%~fF  [%%~zF bytes]
if /i "%~1"=="test" call test.bat
exit /b %errorlevel%
:missing
echo Install Visual Studio 2022 Desktop development with C++ or MinGW-w64 x64 POSIX.
:failed
echo Build failed. See the first error above.
exit /b 1
