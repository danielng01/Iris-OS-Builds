@echo off
reg add "HKCU\Control Panel\Keyboard" /v PrintScreenKeyForSnippingEnabled /t REG_DWORD /d 0 /f

echo Snipping Tool Print Screen shortcut disabled.
echo Restart Windows to apply changes.
pause
