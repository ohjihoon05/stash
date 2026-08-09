@echo off
REM Setup Subtitle API to auto-start on Windows boot

set SCRIPT_PATH=%~dp0monitor_subtitle_api.ps1
set TASK_NAME=StashSubtitleAPIMonitor

echo Creating Windows Task Scheduler entry...

schtasks /create /tn "%TASK_NAME%" /tr "powershell.exe -ExecutionPolicy Bypass -WindowStyle Hidden -File \"%SCRIPT_PATH%\"" /sc onlogon /rl highest /f

if %ERRORLEVEL% EQU 0 (
    echo SUCCESS: Auto-start configured
    echo Task Name: %TASK_NAME%
    echo.
    echo The subtitle API monitor will now start automatically when you log in.
    echo.
    echo To disable: schtasks /delete /tn "%TASK_NAME%" /f
) else (
    echo ERROR: Failed to create scheduled task
    echo Please run this script as Administrator
)

pause
