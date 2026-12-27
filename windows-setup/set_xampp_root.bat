@echo off
setlocal

set "XAMPP=C:\xampp"
set "ROOT=C:\iris_xampp_root_shortcut"
set "TARGET=%CD%"

if not exist "%XAMPP%\apache\conf\httpd.conf" (
    echo ERROR: XAMPP installation not found at %XAMPP%
    pause
    exit /b 1
)

if not exist "%XAMPP%\php\php.exe" (
    echo ERROR: PHP installation not found.
    pause
    exit /b 1
)

echo Current directory: %TARGET%
echo Apache root: %ROOT%
echo XAMPP directory: %XAMPP%
echo.

if not exist "%ROOT%\." (
    echo Creating directory junction...

    mklink /J "%ROOT%" "%TARGET%"

    if errorlevel 1 (
        echo Failed to create directory junction!
        pause
        exit /b 1
    )
) else (
    echo Root directory already exists.
)

echo.
echo Configuring Apache and PHP extensions...
echo.

powershell.exe -NoProfile -ExecutionPolicy Bypass -Command ^
    "$ErrorActionPreference = 'Stop';" ^
    "$xampp = $env:XAMPP;" ^
    "$config = Join-Path $xampp 'apache\conf\httpd.conf';" ^
    "$phpIni = Join-Path $xampp 'php\php.ini';" ^
    "$php = Join-Path $xampp 'php\php.exe';" ^
    "$apache = Join-Path $xampp 'apache\bin\httpd.exe';" ^
    "$extDir = Join-Path $xampp 'php\ext';" ^
    "$root = $env:ROOT.Replace('\', '/');" ^
    "$encoding = New-Object System.Text.UTF8Encoding($false);" ^
    "if (!(Test-Path $root -PathType Container)) { throw 'Invalid document root' };" ^
    "if (!(Test-Path $phpIni)) { throw 'php.ini not found' };" ^
    "$original = [System.IO.File]::ReadAllBytes($config);" ^
    "$originalPhp = [System.IO.File]::ReadAllBytes($phpIni);" ^
    "if (!(Test-Path ($config + '.bak'))) { Copy-Item $config ($config + '.bak') };" ^
    "if (!(Test-Path ($phpIni + '.bak'))) { Copy-Item $phpIni ($phpIni + '.bak') };" ^
    "try {" ^
    "    Write-Host 'PHP version:';" ^
    "    & $php -v;" ^
    "    Write-Host 'Configuring Apache document root...';" ^
    "    $content = Get-Content $config -Raw;" ^
    "    $content = $content -replace '(?im)^DocumentRoot\s+\x22[^\x22]+\x22', ('DocumentRoot ' + [char]34 + $root + [char]34);" ^
    "    $content = $content -replace '(?im)^<Directory\s+\x22(?:C:/xampp/htdocs|C:/Dev/XAMPP/htdocs|C:/iris_xampp_root_shortcut)\x22>', ('<Directory ' + [char]34 + $root + [char]34 + '>');" ^
    "    [System.IO.File]::WriteAllText($config, $content, $encoding);" ^
    "    $ini = Get-Content $phpIni -Raw;" ^
    "    Write-Host 'Checking PHP GD extension...';" ^
    "    if (Test-Path (Join-Path $extDir 'php_gd.dll')) {" ^
    "        $gdExtension = 'extension=gd';" ^
    "    } elseif (Test-Path (Join-Path $extDir 'php_gd2.dll')) {" ^
    "        $gdExtension = 'extension=php_gd2.dll';" ^
    "    } else {" ^
    "        throw 'GD DLL not found in PHP extensions directory';" ^
    "    };" ^
    "    $gdPattern = '(?im)^[ \t]*;?[ \t]*extension[ \t]*=[ \t]*(?:gd2?|php_gd2?\.dll)[ \t]*(?:;[^\r\n]*)?\r?$';" ^
    "    $ini = [regex]::Replace($ini, $gdPattern, '');" ^
    "    $ini += [Environment]::NewLine + $gdExtension + [Environment]::NewLine;" ^
    "    Write-Host 'Checking PHP IMAP extension...';" ^
    "    if (!(Test-Path (Join-Path $extDir 'php_imap.dll'))) {" ^
    "        throw 'php_imap.dll not found. Install a compatible PHP IMAP extension first.';" ^
    "    };" ^
    "    $imapPattern = '(?im)^[ \t]*;?[ \t]*extension[ \t]*=[ \t]*(?:imap|php_imap\.dll)[ \t]*(?:;[^\r\n]*)?\r?$';" ^
    "    $ini = [regex]::Replace($ini, $imapPattern, '');" ^
    "    $ini += [Environment]::NewLine + 'extension=imap' + [Environment]::NewLine;" ^
    "    [System.IO.File]::WriteAllText($phpIni, $ini, $encoding);" ^
    "    Write-Host 'Testing PHP GD...';" ^
    "    & $php -c $phpIni --ri gd;" ^
    "    if ($LASTEXITCODE -ne 0) { throw 'PHP GD configuration test failed' };" ^
    "    Write-Host 'Testing PHP IMAP...';" ^
    "    & $php -c $phpIni --ri imap;" ^
    "    if ($LASTEXITCODE -ne 0) { throw 'PHP IMAP configuration test failed' };" ^
    "    Write-Host 'Testing IMAP functions...';" ^
    "    & $php -c $phpIni -r 'exit(function_exists(''imap_open'') ? 0 : 1);';" ^
    "    if ($LASTEXITCODE -ne 0) { throw 'PHP imap_open function unavailable' };" ^
    "    Write-Host 'Testing Apache configuration...';" ^
    "    & $apache -t;" ^
    "    if ($LASTEXITCODE -ne 0) { throw 'Apache configuration test failed' };" ^
    "    Write-Host 'PHP GD enabled successfully.' -ForegroundColor Green;" ^
    "    Write-Host 'PHP IMAP enabled successfully.' -ForegroundColor Green;" ^
    "} catch {" ^
    "    [System.IO.File]::WriteAllBytes($config, $original);" ^
    "    [System.IO.File]::WriteAllBytes($phpIni, $originalPhp);" ^
    "    Write-Host 'Original configurations restored.' -ForegroundColor Yellow;" ^
    "    Write-Host $_ -ForegroundColor Red;" ^
    "    exit 1;" ^
    "};" ^
    "exit 0;"

echo.

if errorlevel 1 (
    echo XAMPP configuration failed!
) else (
    echo ========================================
    echo XAMPP root configured successfully!
    echo PHP GD enabled successfully!
    echo PHP IMAP enabled successfully!
    echo ========================================
    echo.
    echo Restart Apache to apply changes.
    echo http://localhost/
)

pause