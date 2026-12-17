@echo off
powershell -NoProfile -Command "$p=[Environment]::GetEnvironmentVariable('Path','User'); if (($p -split ';') -notcontains 'C:\msys64\ucrt64\bin') {[Environment]::SetEnvironmentVariable('Path','C:\msys64\ucrt64\bin;'+$p,'User')}"

set "PATH=C:\msys64\ucrt64\bin;%PATH%"
gcc --version
pause