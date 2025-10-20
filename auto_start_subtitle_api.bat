@echo off
REM Auto-start Subtitle Generation API when computer starts
REM This script checks if the API is already running before starting

cd /d C:\Users\ohjh\stash

REM Check if subtitle_api.py is already running
tasklist /FI "IMAGENAME eq pythonw.exe" 2>NUL | find /I "pythonw.exe" >NUL
if %ERRORLEVEL% EQU 0 (
    REM Check if it's specifically our subtitle_api.py
    wmic process where "name='pythonw.exe'" get commandline 2>NUL | find /I "subtitle_api.py" >NUL
    if %ERRORLEVEL% EQU 0 (
        echo Subtitle API is already running
        exit /b 0
    )
)

REM Start the subtitle API in background
start /B pythonw subtitle_api.py

echo Subtitle API started automatically
timeout /t 2 /nobreak > nul
