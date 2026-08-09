@echo off
echo Stopping Subtitle API Monitor (and the API server it manages)...

REM Get-CimInstance works on PS5 and PS7; wmic is removed on recent Windows 11.
powershell -NoProfile -Command ^
    "Get-CimInstance Win32_Process -Filter \"Name = 'powershell.exe' OR Name = 'pwsh.exe'\" | Where-Object { $_.CommandLine -like '*monitor_subtitle_api.ps1*' } | ForEach-Object { Write-Host ('Stopping monitor PID ' + $_.ProcessId); Stop-Process -Id $_.ProcessId -Force }; Get-CimInstance Win32_Process -Filter \"Name = 'python.exe' OR Name = 'pythonw.exe'\" | Where-Object { $_.CommandLine -like '*subtitle_api.py*' } | ForEach-Object { Write-Host ('Stopping API PID ' + $_.ProcessId); Stop-Process -Id $_.ProcessId -Force }"

echo Monitor and API stopped
pause
