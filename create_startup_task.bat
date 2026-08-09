@echo off
REM CANONICAL auto-start setup for the Subtitle API.
REM Registers ONE scheduled task that runs monitor_subtitle_api.ps1 at logon;
REM the monitor starts subtitle_api.py and restarts it if it dies.
REM
REM Before running this, make sure the legacy mechanisms are removed:
REM   schtasks /delete /tn "StashSubtitleAPIMonitor" /f
REM   schtasks /delete /tn "Stash Subtitle API AutoStart" /f
REM   del "%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\Stash Subtitle API.lnk"

set SCRIPT_PATH=%~dp0monitor_subtitle_api.ps1
set TASK_NAME=StashSubtitleAPIMonitor

echo Creating Windows Task Scheduler task for Subtitle API monitor...

schtasks /create ^
    /tn "%TASK_NAME%" ^
    /tr "powershell.exe -ExecutionPolicy Bypass -WindowStyle Hidden -File \"%SCRIPT_PATH%\"" ^
    /sc onlogon ^
    /f

if %ERRORLEVEL% EQU 0 (
    echo.
    echo SUCCESS: Auto-start configured
    echo Task Name: %TASK_NAME%
    echo.
    echo The subtitle API monitor will start automatically when you log in.
    echo To disable: schtasks /delete /tn "%TASK_NAME%" /f
) else (
    echo.
    echo ERROR: Failed to create scheduled task.
    echo Please run this script as Administrator.
)

pause
