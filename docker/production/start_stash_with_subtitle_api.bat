@echo off
REM Start Stash with Subtitle API
REM This script starts both Docker Compose (Stash) and the Subtitle Generation API

echo Starting Stash services...
echo.

REM Navigate to docker-compose directory
cd /d "%~dp0"

REM Start Docker Compose in detached mode
echo [1/3] Starting Docker Compose (Stash container)...
docker compose up -d

REM Wait for Stash to initialize
echo [2/3] Waiting for Stash to initialize (5 seconds)...
timeout /t 5 /nobreak > nul

REM Start Subtitle API on Windows host
echo [3/3] Starting Subtitle Generation API on Windows host...
cd /d C:\Users\ohjh\stash
start /B pythonw subtitle_api.py

echo.
echo ========================================
echo All services started successfully!
echo ========================================
echo.
echo Stash: http://localhost:9999
echo Subtitle API: http://localhost:5000
echo.
echo Press any key to exit...
pause > nul
