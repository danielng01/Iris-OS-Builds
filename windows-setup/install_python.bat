@echo off
title Python Installation

winget install --id Python.Python.3.12 --exact --silent --accept-package-agreements --accept-source-agreements

echo.
echo Installation completed.
echo Restart CMD or PowerShell.
pause

pip install pyscard