@echo off
setlocal
set "MACHINE_INFO_SCRIPT=%~f0"
powershell.exe -NoLogo -NoProfile -Command "$body = [IO.File]::ReadAllText($env:MACHINE_INFO_SCRIPT) -split '(?m)^:POWERSHELL\r?$', 2; & ([scriptblock]::Create($body[1]))"
set "MACHINE_INFO_STATUS=%errorlevel%"
echo(
pause
exit /b %MACHINE_INFO_STATUS%

:POWERSHELL
$ErrorActionPreference = 'Stop'
$wmic = Get-Command wmic.exe -CommandType Application -ErrorAction SilentlyContinue

function Show-Hardware($Title, $Class, $Fields, $Filter) {
    ''
    "=== $Title ==="
    if ($wmic) {
        try {
            $arguments = @('path', $Class)
            if ($Filter) { $arguments += @('where', $Filter) }
            $arguments += @('get', ($Fields -join ','), '/format:list')
            $lines = & $wmic.Source @arguments 2>$null
            if ($LASTEXITCODE -eq 0 -and ($lines -match '^[A-Za-z][A-Za-z0-9]*=')) {
                $lines | ForEach-Object { $_.TrimEnd() }
                return
            }
        } catch {
            # Retry this section through CIM.
        }
    }
    try {
        $query = @{ ClassName = $Class }
        if ($Filter) { $query.Filter = $Filter }
        $items = @(Get-CimInstance @query)
        if ($items.Count) {
            $items | Format-List -Property $Fields | Out-String -Width 240
        } else {
            'No matching devices.'
        }
    } catch {
        "Unavailable: $($_.Exception.Message)"
    }
}

function Get-MachineReport {
    "Machine report - $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"
    'Raw WMI capacities are in bytes unless stated otherwise.'
    Show-Hardware 'Computer' Win32_ComputerSystem @('Name','Manufacturer','Model','SystemType','TotalPhysicalMemory')
    Show-Hardware 'Windows' Win32_OperatingSystem @('Caption','Version','BuildNumber','OSArchitecture','LastBootUpTime')
    Show-Hardware 'CPU' Win32_Processor @('Name','NumberOfCores','NumberOfLogicalProcessors','MaxClockSpeed','SocketDesignation')
    Show-Hardware 'Motherboard' Win32_BaseBoard @('Manufacturer','Product','Version')
    Show-Hardware 'BIOS' Win32_BIOS @('Manufacturer','SMBIOSBIOSVersion','ReleaseDate')
    Show-Hardware 'RAM modules' Win32_PhysicalMemory @('DeviceLocator','Manufacturer','PartNumber','Capacity','Speed','ConfiguredClockSpeed','SMBIOSMemoryType')
    Show-Hardware 'RAM slots' Win32_PhysicalMemoryArray @('MemoryDevices','MaxCapacityEx')
    Show-Hardware 'Graphics' Win32_VideoController @('Name','DriverVersion','VideoProcessor','CurrentHorizontalResolution','CurrentVerticalResolution','CurrentRefreshRate')
    Show-Hardware 'Physical disks' Win32_DiskDrive @('Index','Model','FirmwareRevision','InterfaceType','Size','Partitions')
    Show-Hardware 'Local volumes' Win32_LogicalDisk @('DeviceID','VolumeName','FileSystem','Size','FreeSpace') 'DriveType=3'
    Show-Hardware 'Active network adapters' Win32_NetworkAdapterConfiguration @('Description','DHCPEnabled','IPAddress','DefaultIPGateway','DNSServerSearchOrder') 'IPEnabled=TRUE'
    Show-Hardware 'Sound devices' Win32_SoundDevice @('Name','Manufacturer','Status')
    Show-Hardware 'Battery' Win32_Battery @('Name','BatteryStatus','EstimatedChargeRemaining')
    ''
    '=== NVIDIA GPU / VRAM ==='
    $smi = Get-Command nvidia-smi.exe -CommandType Application -ErrorAction SilentlyContinue
    if ($smi) {
        try {
            $lines = & $smi.Source '--query-gpu=index,name,driver_version,memory.total,memory.used,temperature.gpu,utilization.gpu' '--format=csv' 2>$null
            if ($LASTEXITCODE -eq 0) { $lines }
            else { "nvidia-smi failed (exit code $LASTEXITCODE)." }
        } catch {
            "Unavailable: $($_.Exception.Message)"
        }
    } else {
        'nvidia-smi.exe was not found on PATH.'
    }
}

$filename = "machine-info-$(Get-Date -Format 'yyyyMMdd-HHmmss-fff').txt"
$report = Join-Path (Split-Path -LiteralPath $env:MACHINE_INFO_SCRIPT) $filename
try {
    New-Item -ItemType File -Path $report | Out-Null
} catch {
    $report = Join-Path $env:TEMP $filename
}
Get-MachineReport | ForEach-Object {
    $_
    Add-Content -LiteralPath $report -Value $_ -Encoding UTF8
}
''
"Report saved to $report"
