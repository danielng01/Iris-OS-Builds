@echo off
if not "%~1"=="resized" (
    wt.exe -w new --size 60,10 new-tab cmd.exe /c ""%~f0" resized"
    exit /b
)
title GPU Monitor
setlocal DisableDelayedExpansion
set "GPU_MONITOR_SOURCE=%~f0"
powershell.exe -NoLogo -NoProfile -Command "$source = [IO.File]::ReadAllText($env:GPU_MONITOR_SOURCE); $marker = '# --- GPU MONITOR POWERSHELL ---'; $start = $source.LastIndexOf($marker, [StringComparison]::Ordinal); & ([scriptblock]::Create($source.Substring($start + $marker.Length)))"
set "GPU_MONITOR_EXIT=%errorlevel%"
if not "%GPU_MONITOR_EXIT%"=="0" pause
exit /b %GPU_MONITOR_EXIT%

# --- GPU MONITOR POWERSHELL ---
function New-Bar([double]$Percent) {
    $percent = [math]::Min(100, [math]::Max(0, $Percent))
    $filled = [int][math]::Round(24 * $percent / 100)
    ('#' * $filled) + ('.' * (24 - $filled))
}

$nvidiaSmi = Get-Command nvidia-smi.exe -CommandType Application -ErrorAction SilentlyContinue
if (-not $nvidiaSmi) {
    Write-Warning 'nvidia-smi.exe was not found. Check your NVIDIA driver and PATH.'
    exit 1
}

$culture = [Globalization.CultureInfo]::InvariantCulture
$peakLoad = 0
$peakTemp = $null
$peakPower = 0.0

while ($true) {
    $raw = & $nvidiaSmi.Source -i 0 '--query-gpu=name,utilization.gpu,memory.used,memory.free,memory.total,temperature.gpu,power.draw' '--format=csv,noheader,nounits'
    if ($LASTEXITCODE -ne 0 -or -not $raw) {
        Write-Warning 'Unable to read GPU metrics.'
        exit 1
    }

    $sample = $raw | ConvertFrom-Csv -Header Name, Load, Used, Free, Total, Temp, Power

    $load = 0
    $loadText = 'N/A'
    if ([int]::TryParse($sample.Load, [ref]$load)) {
        $peakLoad = [math]::Max($peakLoad, $load)
        $loadText = '[{0}] {1,3}%   | peak {2}%' -f (New-Bar $load), $load, $peakLoad
    }

    $used = 0
    $free = 0
    $total = 0
    $vramText = 'N/A'
    $freeText = 'N/A'
    if ([int]::TryParse($sample.Used, [ref]$used) -and
        [int]::TryParse($sample.Total, [ref]$total) -and $total -gt 0) {
        $vramPercent = 100 * $used / $total
        $vramText = '[{0}] {1:F2} / {2:F2} GiB' -f (New-Bar $vramPercent), ($used / 1024), ($total / 1024)
    }
    if ([int]::TryParse($sample.Free, [ref]$free)) {
        $freeText = '{0:F2} GiB' -f ($free / 1024)
    }

    $temp = 0
    $tempText = 'N/A'
    if ([int]::TryParse($sample.Temp, [ref]$temp)) {
        if ($null -eq $peakTemp -or $temp -gt $peakTemp) {
            $peakTemp = $temp
        }
        $tempText = '{0} C now | {1} C peak' -f $temp, $peakTemp
    }

    $power = 0.0
    $powerText = 'N/A'
    if ([double]::TryParse(
        $sample.Power, [Globalization.NumberStyles]::Float, $culture, [ref]$power
    )) {
        $peakPower = [math]::Max($peakPower, $power)
        $powerText = '{0:F1} W now | {1:F1} W peak' -f $power, $peakPower
    }

    Clear-Host
    Write-Host ('  {0}  |  {1:HH:mm:ss}' -f $sample.Name.Trim(), (Get-Date)) -ForegroundColor Cyan
    Write-Host ''
    Write-Host ('  GPU    {0}' -f $loadText) -ForegroundColor Green
    Write-Host ('  VRAM   {0}' -f $vramText) -ForegroundColor Magenta
    Write-Host ('  FREE   {0}' -f $freeText)
    Write-Host ('  TEMP   {0}' -f $tempText) -ForegroundColor Yellow
    Write-Host ('  POWER  {0}' -f $powerText) -ForegroundColor Yellow
    Write-Host ''
    Write-Host '  Refresh: 5 s  |  Ctrl+C to stop' -ForegroundColor DarkGray

    Start-Sleep -Seconds 5
}
