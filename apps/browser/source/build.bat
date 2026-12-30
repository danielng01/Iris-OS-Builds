
@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0"

rem ============================================================
rem Configuration
rem ============================================================

set "ROOT=%CD%"
set "BUILD=%ROOT%\..\build"
set "VENDOR=%ROOT%\vendor"
set "SRC=%ROOT%\src"
set "EXE=%BUILD%\LiteBrowser.exe"

set "CORES=%NUMBER_OF_PROCESSORS%"
if not defined CORES set "CORES=4"

set "REBUILD=0"
set "PROFILE=0"
set "TEST=0"
set "MINGW=0"
set "COMPILED=0"
set "SKIPPED=0"
set "LINK_NEEDED=0"

set "TOTAL_START=%TIME%"

rem ============================================================
rem Arguments
rem ============================================================

:arguments

if "%~1"=="" goto initialize

if /i "%~1"=="clean" goto clean
if /i "%~1"=="rebuild" set "REBUILD=1"
if /i "%~1"=="profile" set "PROFILE=1"
if /i "%~1"=="test" set "TEST=1"
if /i "%~1"=="mingw" set "MINGW=1"

shift
goto arguments

rem ============================================================
rem Initialize
rem ============================================================

:initialize

if not exist "%BUILD%" mkdir "%BUILD%"
if not exist "%BUILD%\temp" mkdir "%BUILD%\temp"

set "TEMP=%BUILD%\temp"
set "TMP=%TEMP%"

set "REPORT=%BUILD%\profile.txt"

> "%REPORT%" echo LiteBrowser Build Profile
>>"%REPORT%" echo Date: %DATE% %TIME%
>>"%REPORT%" echo CPU threads: %CORES%

echo.
echo ============================================
echo LiteBrowser Build
echo ============================================
echo CPU threads: %CORES%
echo Build: %BUILD%
echo Rebuild: %REBUILD%
echo Profile: %PROFILE%
echo ============================================

set "STAGE_START=%TIME%"

if "%MINGW%"=="1" goto mingw_init

rem ============================================================
rem Visual Studio
rem ============================================================

if /i "%VSCMD_ARG_TGT_ARCH%"=="x64" (
    where cl.exe >nul 2>nul
    if not errorlevel 1 goto msvc_init
)

set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
set "VS="

if exist "%VSWHERE%" for /f "usebackq tokens=*" %%i in (`"%VSWHERE%" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VS=%%i"

if not defined VS goto mingw_init

call "%VS%\VC\Auxiliary\Build\vcvars64.bat" >nul

if errorlevel 1 goto failed

:msvc_init

set "COMPILER=MSVC"
set "OBJ=%BUILD%\msvc"
set "EXT=obj"

call :timing "Compiler initialization" "%STAGE_START%"

set "BASE=/nologo /c /MP%CORES% /utf-8 /O1 /Os /Gy /Gw /MT /DNDEBUG /D_CRT_SECURE_NO_WARNINGS /D_CRT_NONSTDC_NO_DEPRECATE /D_WIN32_WINNT=0x0A00"

set INC=/I"%VENDOR%\litehtml\include" /I"%VENDOR%\litehtml\include\litehtml" /I"%VENDOR%\litehtml\src\gumbo\include" /I"%VENDOR%\quickjs"

set "CFLAGS=/TC /std:c11"

set "CPPFLAGS=/TP /std:c++17 /permissive- /EHsc /bigobj /DNOMINMAX"

set GUMBOFLAGS=/I"%VENDOR%\litehtml\src\gumbo\include\gumbo" /I"%VENDOR%\litehtml\src\gumbo\visualc\include"

set "QUICKJSFLAGS=/DWIN32_LEAN_AND_MEAN /experimental:c11atomics /bigobj"

set "PROFILEFLAGS="

if "%PROFILE%"=="1" set "PROFILEFLAGS=/Bt+"

goto prepare

rem ============================================================
rem MinGW
rem ============================================================

:mingw_init

where gcc.exe >nul 2>nul || goto missing
where g++.exe >nul 2>nul || goto missing

set "COMPILER=MinGW"
set "OBJ=%BUILD%\mingw"
set "EXT=o"

call :timing "Compiler initialization" "%STAGE_START%"

set "BASE=-Os -ffunction-sections -fdata-sections -DNDEBUG -D_WIN32_WINNT=0x0A00"

set INC=-I"%VENDOR%\litehtml\include" -I"%VENDOR%\litehtml\include\litehtml" -I"%VENDOR%\litehtml\src\gumbo\include" -I"%VENDOR%\quickjs"

set "CFLAGS=-std=gnu11"
set "CPPFLAGS=-std=c++17"

set GUMBOFLAGS=-I"%VENDOR%\litehtml\src\gumbo\include\gumbo"

set "QUICKJSFLAGS="
set "PROFILEFLAGS="

if "%PROFILE%"=="1" set "PROFILEFLAGS=-ftime-report"

rem ============================================================
rem Prepare directories
rem ============================================================

:prepare

echo Compiler: %COMPILER%

>>"%REPORT%" echo Compiler: %COMPILER%

if "%REBUILD%"=="1" (
    if exist "%OBJ%" rmdir /s /q "%OBJ%"
)

if not exist "%OBJ%" mkdir "%OBJ%"
if not exist "%OBJ%\gumbo" mkdir "%OBJ%\gumbo"
if not exist "%OBJ%\quickjs" mkdir "%OBJ%\quickjs"
if not exist "%OBJ%\litehtml" mkdir "%OBJ%\litehtml"
if not exist "%OBJ%\browser" mkdir "%OBJ%\browser"

set "OBJECTS=%OBJ%\objects.rsp"
set "PREVIOUS=%OBJ%\objects.linked.rsp"

rem ============================================================
rem Build configuration
rem ============================================================

set "CONFIG=%OBJ%\config.txt"
set "NEWCONFIG=%OBJ%\config.new.txt"

(
    echo %COMPILER%
    echo %BASE%
    echo %INC%
    echo %CFLAGS%
    echo %CPPFLAGS%
    echo %GUMBOFLAGS%
    echo %QUICKJSFLAGS%
) >"%NEWCONFIG%"

if not exist "%CONFIG%" (
    set "REBUILD=1"
) else (
    fc /b "%CONFIG%" "%NEWCONFIG%" >nul
    if errorlevel 1 set "REBUILD=1"
)

if "%REBUILD%"=="1" (
    del /q "%OBJ%\gumbo\*.%EXT%" >nul 2>nul
    del /q "%OBJ%\quickjs\*.%EXT%" >nul 2>nul
    del /q "%OBJ%\litehtml\*.%EXT%" >nul 2>nul
    del /q "%OBJ%\browser\*.%EXT%" >nul 2>nul
)

move /y "%NEWCONFIG%" "%CONFIG%" >nul

rem ============================================================
rem Scan all dependencies in one PowerShell process
rem ============================================================

echo.
echo Scanning source files and dependencies...

set "STAGE_START=%TIME%"

powershell.exe -NoProfile -Command ^
    "$ErrorActionPreference='Stop';" ^
    "$groups=@(" ^
    "  @{Name='gumbo';Path=(Join-Path $env:VENDOR 'litehtml\src\gumbo');Filter='*.c'}," ^
    "  @{Name='quickjs';Path=(Join-Path $env:VENDOR 'quickjs');Filter='*.c'}," ^
    "  @{Name='litehtml';Path=(Join-Path $env:VENDOR 'litehtml\src');Filter='*.cpp'}," ^
    "  @{Name='browser';Path=$env:SRC;Filter='*.cpp'}" ^
    ");" ^
    "$headers=@(Get-ChildItem -LiteralPath $env:VENDOR,$env:SRC -Recurse -File | Where-Object {$_.Extension -in '.h','.hpp','.inl','.inc'});" ^
    "$latest=[datetime]::MinValue;" ^
    "foreach($h in $headers){if($h.LastWriteTimeUtc -gt $latest){$latest=$h.LastWriteTimeUtc}};" ^
    "$scriptTime=(Get-Item -LiteralPath (Join-Path $env:ROOT 'build.bat')).LastWriteTimeUtc;" ^
    "if($scriptTime -gt $latest){$latest=$scriptTime};" ^
    "$objects=New-Object 'System.Collections.Generic.List[string]';" ^
    "$q=[char]34;" ^
    "foreach($g in $groups){" ^
    "  $dir=Join-Path $env:OBJ $g.Name;" ^
    "  $dirty=New-Object 'System.Collections.Generic.List[string]';" ^
    "  $response=New-Object 'System.Collections.Generic.List[string]';" ^
    "  $files=@(Get-ChildItem -LiteralPath $g.Path -Filter $g.Filter -File | Sort-Object Name);" ^
    "  foreach($f in $files){" ^
    "    $o=Join-Path $dir ($f.BaseName+'.'+$env:EXT);" ^
    "    $objects.Add($q+$o+$q);" ^
    "    $needs=$env:REBUILD -eq '1' -or (-not (Test-Path -LiteralPath $o));" ^
    "    if(-not $needs){" ^
    "      $t=(Get-Item -LiteralPath $o).LastWriteTimeUtc;" ^
    "      $needs=$f.LastWriteTimeUtc -gt $t -or $latest -gt $t;" ^
    "    };" ^
    "    if($needs){" ^
    "      $dirty.Add($f.FullName);" ^
    "      $response.Add($q+$f.FullName+$q);" ^
    "    };" ^
    "  };" ^
    "  [IO.File]::WriteAllLines((Join-Path $dir 'compile.rsp'),$response.ToArray(),[Text.Encoding]::Default);" ^
    "  [IO.File]::WriteAllLines((Join-Path $dir 'dirty.txt'),$dirty.ToArray(),[Text.Encoding]::UTF8);" ^
    "  [IO.File]::WriteAllText((Join-Path $dir 'count.txt'),[string]$files.Count);" ^
    "  [IO.File]::WriteAllText((Join-Path $dir 'dirty_count.txt'),[string]$dirty.Count);" ^
    "};" ^
    "[IO.File]::WriteAllLines($env:OBJECTS,$objects.ToArray(),[Text.Encoding]::Default);"

if errorlevel 1 goto failed

call :timing "Dependency scanning" "%STAGE_START%"

rem ============================================================
rem Gumbo
rem ============================================================

set "STAGE_START=%TIME%"

echo.
echo [1/5] Gumbo

set "GROUP=gumbo"
set "LANG=c"
set "EXTRA=%GUMBOFLAGS%"

call :compile_group
if errorlevel 1 goto failed

call :timing "Gumbo" "%STAGE_START%"

rem ============================================================
rem QuickJS
rem ============================================================

set "STAGE_START=%TIME%"

echo.
echo [2/5] QuickJS-NG

set "GROUP=quickjs"
set "LANG=c"
set "EXTRA=%QUICKJSFLAGS%"

call :compile_group
if errorlevel 1 goto failed

call :timing "QuickJS-NG" "%STAGE_START%"

rem ============================================================
rem litehtml
rem ============================================================

set "STAGE_START=%TIME%"

echo.
echo [3/5] litehtml

set "GROUP=litehtml"
set "LANG=cpp"
set "EXTRA="

call :compile_group
if errorlevel 1 goto failed

call :timing "litehtml" "%STAGE_START%"

rem ============================================================
rem LiteBrowser
rem ============================================================

set "STAGE_START=%TIME%"

echo.
echo [4/5] LiteBrowser

set "GROUP=browser"
set "LANG=cpp"
set "EXTRA="

call :compile_group
if errorlevel 1 goto failed

call :timing "LiteBrowser" "%STAGE_START%"

rem ============================================================
rem Determine whether linking is necessary
rem ============================================================

set "STAGE_START=%TIME%"

echo.
echo [5/5] Linking

if not exist "%EXE%" set "LINK_NEEDED=1"
if not exist "%PREVIOUS%" set "LINK_NEEDED=1"
if not exist "%BUILD%\compiler.txt" set "LINK_NEEDED=1"

if exist "%BUILD%\compiler.txt" (
    findstr /i /x /c:"%COMPILER%" "%BUILD%\compiler.txt" >nul
    if errorlevel 1 set "LINK_NEEDED=1"
)

if exist "%PREVIOUS%" (
    fc /b "%OBJECTS%" "%PREVIOUS%" >nul
    if errorlevel 1 set "LINK_NEEDED=1"
)

if not "%COMPILED%"=="0" set "LINK_NEEDED=1"

if "%LINK_NEEDED%"=="0" (
    powershell.exe -NoProfile -Command ^
        "$ErrorActionPreference='Stop';" ^
        "$exe=(Get-Item -LiteralPath $env:EXE).LastWriteTimeUtc;" ^
        "foreach($line in Get-Content -LiteralPath $env:OBJECTS){" ^
        "  $p=$line.Trim([char]34);" ^
        "  if((Get-Item -LiteralPath $p).LastWriteTimeUtc -gt $exe){exit 1}" ^
        "};exit 0"

    if errorlevel 1 set "LINK_NEEDED=1"
)

if "%LINK_NEEDED%"=="0" (
    echo Up to date.
    goto link_done
)

rem ============================================================
rem MSVC linking
rem ============================================================

if "%COMPILER%"=="MinGW" goto link_mingw

set "LINKPROFILE="

if "%PROFILE%"=="1" set "LINKPROFILE=/TIME"

link /nologo ^
    /subsystem:windows ^
    /stack:8388608 ^
    /incremental:no ^
    /opt:ref ^
    /opt:icf ^
    %LINKPROFILE% ^
    /out:"%EXE%" ^
    @"%OBJECTS%" ^
    kernel32.lib ^
    user32.lib ^
    gdi32.lib ^
    gdiplus.lib ^
    winhttp.lib ^
    psapi.lib ^
    comdlg32.lib ^
    shell32.lib ^
    shlwapi.lib ^
    ole32.lib ^
    uuid.lib ^
    advapi32.lib ^
    bcrypt.lib

if errorlevel 1 goto link_failed

goto link_success

rem ============================================================
rem MinGW linking
rem ============================================================

:link_mingw

set "LINKPROFILE="

if "%PROFILE%"=="1" set "LINKPROFILE=-Wl,--stats"

g++ -static -municode -mwindows -s ^
    -Wl,--gc-sections,--stack,8388608 ^
    %LINKPROFILE% ^
    -o "%EXE%" ^
    @"%OBJECTS%" ^
    -lgdiplus ^
    -lshlwapi ^
    -lwinhttp ^
    -lpsapi ^
    -lcomdlg32 ^
    -lole32 ^
    -lshell32 ^
    -lgdi32 ^
    -luser32 ^
    -luuid ^
    -ladvapi32 ^
    -lbcrypt

if errorlevel 1 goto link_failed

goto link_success

:link_failed

if exist "%PREVIOUS%" del /q "%PREVIOUS%"

goto failed

:link_success

>"%BUILD%\compiler.txt" echo %COMPILER%

copy /y "%OBJECTS%" "%PREVIOUS%" >nul

:link_done

call :timing "Linking" "%STAGE_START%"

rem ============================================================
rem Summary
rem ============================================================

echo.
echo ============================================
echo BUILD COMPLETE
echo ============================================
echo.

>>"%REPORT%" echo.
>>"%REPORT%" echo Compiled files: %COMPILED%
>>"%REPORT%" echo Skipped files: %SKIPPED%

call :timing "TOTAL BUILD" "%TOTAL_START%"

for %%F in ("%EXE%") do (
    >>"%REPORT%" echo Executable: %%~fF
    >>"%REPORT%" echo EXE size: %%~zF bytes
)

pause

echo.
type "%REPORT%"
echo.
echo Profile: %REPORT%
echo ============================================

if "%TEST%"=="1" goto run_test

exit /b 0

:run_test

call "%ROOT%\test.bat"

exit /b %errorlevel%

rem ============================================================
rem Compile group
rem ============================================================

:compile_group

set "GROUP_OBJ=%OBJ%\%GROUP%"
set "RESPONSE=%GROUP_OBJ%\compile.rsp"
set "DIRTY_LIST=%GROUP_OBJ%\dirty.txt"

set "DIRTY=0"
set "COUNT=0"

set /p COUNT=<"%GROUP_OBJ%\count.txt"
set /p DIRTY=<"%GROUP_OBJ%\dirty_count.txt"

set /a GROUP_SKIPPED=COUNT-DIRTY
set /a SKIPPED+=GROUP_SKIPPED

if "%DIRTY%"=="0" (
    echo Up to date. %COUNT% files skipped.
    exit /b 0
)

echo Compiling %DIRTY% of %COUNT% files...

if "%COMPILER%"=="MinGW" goto compile_mingw

rem ============================================================
rem MSVC parallel compilation
rem ============================================================

set "LANGFLAGS=%CFLAGS%"

if "%LANG%"=="cpp" set "LANGFLAGS=%CPPFLAGS%"

pushd "%GROUP_OBJ%" || exit /b 1

cl %BASE% ^
    %LANGFLAGS% ^
    %INC% ^
    %EXTRA% ^
    %PROFILEFLAGS% ^
    @"%RESPONSE%"

set "RESULT=%errorlevel%"

popd

if not "%RESULT%"=="0" (
    del /q "%GROUP_OBJ%\*.obj" >nul 2>nul
    exit /b 1
)

set /a COMPILED+=DIRTY

exit /b 0

rem ============================================================
rem MinGW parallel compilation
rem ============================================================

:compile_mingw

set "CC=gcc"
set "LANGFLAGS=%CFLAGS%"

if "%LANG%"=="cpp" (
    set "CC=g++"
    set "LANGFLAGS=%CPPFLAGS%"
)

powershell.exe -NoProfile -Command ^
    "$ErrorActionPreference='Stop';" ^
    "$files=@(Get-Content -LiteralPath $env:DIRTY_LIST);" ^
    "$jobs=New-Object System.Collections.ArrayList;" ^
    "$failed=$false;" ^
    "$limit=[Math]::Max(1,[int]$env:CORES);" ^
    "foreach($file in $files){" ^
    "  while($jobs.Count -ge $limit){" ^
    "    foreach($p in @($jobs)){" ^
    "      if($p.HasExited){" ^
    "        if($p.ExitCode -ne 0){$failed=$true};" ^
    "        $jobs.Remove($p);" ^
    "      };" ^
    "    };" ^
    "    if($jobs.Count -ge $limit){Start-Sleep -Milliseconds 25};" ^
    "  };" ^
    "  $name=[IO.Path]::GetFileNameWithoutExtension($file);" ^
    "  $out=Join-Path $env:GROUP_OBJ ($name+'.o');" ^
    "  $q=[char]34;" ^
    "  $args=$env:BASE+' '+$env:LANGFLAGS+' '+$env:INC+' '+$env:EXTRA+' '+$env:PROFILEFLAGS+' -c '+$q+$file+$q+' -o '+$q+$out+$q;" ^
    "  Write-Host ('Compiling '+$name);" ^
    "  $p=Start-Process -FilePath $env:CC -ArgumentList $args -WorkingDirectory $env:GROUP_OBJ -NoNewWindow -PassThru;" ^
    "  [void]$jobs.Add($p);" ^
    "};" ^
    "foreach($p in $jobs){" ^
    "  $p.WaitForExit();" ^
    "  if($p.ExitCode -ne 0){$failed=$true};" ^
    "};" ^
    "if($failed){exit 1};exit 0"

if errorlevel 1 (
    del /q "%GROUP_OBJ%\*.o" >nul 2>nul
    exit /b 1
)

set /a COMPILED+=DIRTY

exit /b 0

rem ============================================================
rem Stage timing
rem ============================================================

:timing

set "TNAME=%~1"
set "TSTART=%~2"
set "TEND=%TIME%"

call :milliseconds "%TSTART%" START_MS
call :milliseconds "%TEND%" END_MS

set /a ELAPSED=END_MS-START_MS

if %ELAPSED% LSS 0 set /a ELAPSED+=86400000

set /a SECONDS=ELAPSED/1000
set /a FRACTION=ELAPSED%%1000

set "FRACTION=00%FRACTION%"
set "FRACTION=%FRACTION:~-3%"

echo %TNAME%: %SECONDS%.%FRACTION% s
>>"%REPORT%" echo %TNAME%: %SECONDS%.%FRACTION% s

exit /b 0

rem ============================================================
rem Convert Windows TIME to milliseconds
rem ============================================================

:milliseconds

set "T=%~1"
set "T=%T: =0%"

set /a HH=1%T:~0,2%-100
set /a MM=1%T:~3,2%-100
set /a SS=1%T:~6,2%-100
set /a CS=1%T:~9,2%-100

set /a RESULT_MS=HH*3600000+MM*60000+SS*1000+CS*10

set "%~2=%RESULT_MS%"

exit /b 0

rem ============================================================
rem Clean
rem ============================================================

:clean

echo Cleaning LiteBrowser build files...

if exist "%BUILD%\msvc" rmdir /s /q "%BUILD%\msvc"
if exist "%BUILD%\mingw" rmdir /s /q "%BUILD%\mingw"
if exist "%BUILD%\temp" rmdir /s /q "%BUILD%\temp"

if exist "%EXE%" del /q "%EXE%"
if exist "%BUILD%\profile.txt" del /q "%BUILD%\profile.txt"
if exist "%BUILD%\compiler.txt" del /q "%BUILD%\compiler.txt"

echo Clean complete.

exit /b 0

rem ============================================================
rem Errors
rem ============================================================

:missing

echo.
echo No supported compiler found.
echo Install Visual Studio 2022 or MinGW-w64.

exit /b 1

:failed

echo.
echo ============================================
echo BUILD FAILED
echo ============================================

exit /b 1
