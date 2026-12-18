@echo off
title Disable Windows Updates

:: Disable automatic updates via Group Policy
reg add "HKLM\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU" /v NoAutoUpdate /t REG_DWORD /d 1 /f

:: Stop and disable Windows Update
net stop wuauserv
sc config wuauserv start= disabled

:: Stop and disable Update Orchestrator
net stop UsoSvc
sc config UsoSvc start= disabled

:: Stop and disable Windows Update Medic
net stop WaaSMedicSvc
sc config WaaSMedicSvc start= disabled

:: Apply policies
gpupdate /force

echo.
echo Windows Update configuration completed.
pause