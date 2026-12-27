@echo off
setlocal
cd /d "%~dp0"
echo Building Vrlin Desktop (native C / Win32)...
where gcc >nul 2>nul
if errorlevel 1 goto msvc
where windres >nul 2>nul
if errorlevel 1 goto msvc
windres vrlin.rc -O coff -o vrlin-res.o
if errorlevel 1 goto fail
gcc -std=c11 -O2 -Wall -Wextra -municode -mwindows vrlin.c vrlin-res.o -o Vrlin.exe -lwinhttp -lcomctl32 -lcomdlg32 -lshell32 -lgdi32 -luser32
if errorlevel 1 goto fail
del vrlin-res.o
goto done

:msvc
where cl >nul 2>nul
if errorlevel 1 goto no_compiler
cl /nologo /std:c11 /O2 /W3 /utf-8 /D_CRT_SECURE_NO_WARNINGS vrlin.c /Fe:Vrlin.exe /link /SUBSYSTEM:WINDOWS /MANIFEST:EMBED /MANIFESTINPUT:vrlin.manifest winhttp.lib comctl32.lib comdlg32.lib shell32.lib gdi32.lib user32.lib
if errorlevel 1 goto fail
if exist vrlin.obj del vrlin.obj
goto done

:no_compiler
echo No Windows C compiler detected.
echo Install MinGW-w64 or Visual Studio Build Tools with Desktop development with C++.
echo For Visual Studio, run this script from the x64 Native Tools Command Prompt.
echo For MSYS2 UCRT64, add C:\msys64\ucrt64\bin to PATH before running.
pause
exit /b 1

:fail
echo Build failed. Read the compiler output above.
pause
exit /b 1

:done
echo.
echo Build successful: "%~dp0Vrlin.exe"
echo Run Vrlin.exe to start the application.
pause
exit /b 0
