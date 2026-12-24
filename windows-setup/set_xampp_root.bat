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

powershell.exe -NoProfile -ExecutionPolicy Bypass -Command ^
    "$ErrorActionPreference = 'Stop';" ^
    "$config = '%XAMPP%\apache\conf\httpd.conf';" ^
    "$root = '%ROOT%'.Replace('\', '/');" ^
    "$apache = '%XAMPP%\apache\bin\httpd.exe';" ^
    "if (!(Test-Path $root -PathType Container)) { Write-Host 'Invalid document root'; exit 1 };" ^
    "$original = [System.IO.File]::ReadAllBytes($config);" ^
    "if (!(Test-Path ($config + '.bak'))) { Copy-Item $config ($config + '.bak') };" ^
    "$content = Get-Content $config -Raw;" ^
    "$content = $content -replace '(?im)^DocumentRoot\s+\x22[^\x22]+\x22', ('DocumentRoot ' + [char]34 + $root + [char]34);" ^
    "$content = $content -replace '(?im)^<Directory\s+\x22(?:C:/xampp/htdocs|C:/Dev/XAMPP/htdocs|C:/iris_xampp_root_shortcut)\x22>', ('<Directory ' + [char]34 + $root + [char]34 + '>');" ^
    "try {" ^
    "    [System.IO.File]::WriteAllText($config, $content, (New-Object System.Text.UTF8Encoding($false)));" ^
    "    & $apache -t;" ^
    "    if ($LASTEXITCODE -ne 0) { throw 'Apache configuration test failed' };" ^
    "} catch {" ^
    "    [System.IO.File]::WriteAllBytes($config, $original);" ^
    "    Write-Host 'Original configuration restored.';" ^
    "    Write-Host $_;" ^
    "    exit 1;" ^
    "};" ^
    "exit 0;"

echo.

if errorlevel 1 (
    echo Apache configuration failed!
) else (
    echo XAMPP root configured successfully!
    echo Restart Apache to apply changes.
    echo http://localhost/
)

pause