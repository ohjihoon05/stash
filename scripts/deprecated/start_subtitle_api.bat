@echo off
REM Start Subtitle Generation API Server
REM This script starts the Flask API server in the background

cd /d C:\Users\ohjh\stash
start /B pythonw subtitle_api.py

echo Subtitle API Server started
timeout /t 3 /nobreak > nul
