@echo off
powershell -NoProfile -ExecutionPolicy Bypass -Command "$list = Get-WinUserLanguageList; $bg = $list | Where-Object LanguageTag -eq 'bg-BG'; if (-not $bg) { $list.Add('bg-BG'); $bg = $list | Where-Object LanguageTag -eq 'bg-BG' }; $bg.InputMethodTips.Clear(); $bg.InputMethodTips.Add('0402:00040402'); Set-WinUserLanguageList $list -Force"
echo Bulgarian Phonetic installed.
pause