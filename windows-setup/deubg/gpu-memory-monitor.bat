@echo off
setlocal
set "GPU_MONITOR_FILE=%~f0"
powershell.exe -NoProfile -Command "$code = (Get-Content -LiteralPath $env:GPU_MONITOR_FILE | Select-Object -Skip 6) -join [Environment]::NewLine; & ([scriptblock]::Create($code))"
if errorlevel 1 pause
exit /b

while ($true) {
    $rows = Get-CimInstance Win32_PerfFormattedData_GPUPerformanceCounters_GPUProcessMemory |
        Group-Object { ($_.Name -split '_')[1] } |
        ForEach-Object {
            $vram = ($_.Group | Measure-Object DedicatedUsage -Sum).Sum
            $shared = ($_.Group | Measure-Object SharedUsage -Sum).Sum

            if ($vram -gt 0 -or $shared -gt 0) {
                $process = Get-Process -Id ([int]$_.Name) -ErrorAction SilentlyContinue

                if ($process) {
                    [pscustomobject]@{
                        PID        = $process.Id
                        Process    = $process.ProcessName
                        VRAM_GiB   = [math]::Round($vram / 1GB, 2)
                        Shared_GiB = [math]::Round($shared / 1GB, 2)
                        RAM_GiB    = [math]::Round($process.WorkingSet64 / 1GB, 2)
                    }
                }
            }
        }

    Clear-Host
    Write-Host "Updated: $(Get-Date -Format 'HH:mm:ss')"
    $rows | Sort-Object VRAM_GiB -Descending | Format-Table -AutoSize
    Start-Sleep -Seconds 5
}