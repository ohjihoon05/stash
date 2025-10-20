@echo off
REM Create Windows Task Scheduler task to run subtitle API at startup
REM Run this script as Administrator

echo Creating Windows Task Scheduler task for Subtitle API auto-start...

schtasks /create ^
    /tn "Stash Subtitle API AutoStart" ^
    /tr "C:\Users\ohjh\stash\auto_start_subtitle_api.bat" ^
    /sc onlogon ^
    /rl highest ^
    /f

if %ERRORLEVEL% EQU 0 (
    echo.
    echo ✓ Task created successfully!
    echo   Subtitle API will now start automatically when you log in.
    echo.
    echo To test, run: auto_start_subtitle_api.bat
) else (
    echo.
    echo ✗ Failed to create task. Please run this script as Administrator.
    echo   Right-click and select "Run as administrator"
)

pause
