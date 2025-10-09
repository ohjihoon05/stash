@echo off
REM Stop Stash and Subtitle API
REM This script stops both Docker Compose and the Subtitle Generation API

echo Stopping Stash services...
echo.

REM Navigate to docker-compose directory
cd /d "%~dp0"

REM Stop Docker Compose
echo [1/2] Stopping Docker Compose (Stash container)...
docker compose down

REM Stop Subtitle API process
echo [2/2] Stopping Subtitle Generation API...
taskkill /F /IM pythonw.exe /FI "WINDOWTITLE eq subtitle_api.py" 2>nul
if errorlevel 1 (
    echo No Subtitle API process found or already stopped
) else (
    echo Subtitle API stopped successfully
)

echo.
echo ========================================
echo All services stopped successfully!
echo ========================================
echo.
pause
