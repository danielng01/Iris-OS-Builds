@echo off
title Install Bulgarian Windows 11 Voice

echo Updating policies...
gpupdate /target:computer /force

echo Starting required services...
net start BITS
net start wuauserv
net start TrustedInstaller

echo Installing Bulgarian language...
DISM /Online /Add-Capability /CapabilityName:Language.Basic~~~bg-BG~0.0.1.0

echo Installing Bulgarian text-to-speech...
DISM /Online /Add-Capability /CapabilityName:Language.TextToSpeech~~~bg-BG~0.0.1.0

echo Installation status...
DISM /Online /Get-CapabilityInfo /CapabilityName:Language.TextToSpeech~~~bg-BG~0.0.1.0

echo Restoring previous automatic update policy...
reg add "HKLM\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU" /v NoAutoUpdate /t REG_DWORD /d 1 /f

gpupdate /target:computer /force

echo Opening speech settings...
start "" ms-settings:speech

pause