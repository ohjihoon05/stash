# Subtitle API Server Monitor Script
# Ensures subtitle_api.py is always running.
# This is the CANONICAL auto-start mechanism — register it with create_startup_task.bat.
# (Older setup_autostart.bat / add_to_startup.vbs / auto_start_subtitle_api.bat are deprecated;
#  see scripts/deprecated/ and docs/HANDOFF.md for how to unregister them.)

$SCRIPT_DIR = Split-Path -Parent $MyInvocation.MyCommand.Path
$API_SCRIPT = Join-Path $SCRIPT_DIR "subtitle_api.py"
$PYTHON_EXE = "python"
$CHECK_INTERVAL = 30 # seconds
$STARTUP_GRACE = 60  # seconds to wait after a (re)start before judging health (model load can be slow)
$LOG_FILE = Join-Path $SCRIPT_DIR "logs\subtitle_api_monitor.log"

# Create logs directory if it doesn't exist
$logsDir = Split-Path -Path $LOG_FILE -Parent
if (-not (Test-Path $logsDir)) {
    New-Item -ItemType Directory -Path $logsDir -Force | Out-Null
}

function Write-Log {
    param($Message)
    $timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $logMessage = "[$timestamp] $Message"
    Write-Host $logMessage
    Add-Content -Path $LOG_FILE -Value $logMessage
}

function Test-APIHealth {
    try {
        $response = Invoke-WebRequest -Uri "http://localhost:5000/health" -Method GET -TimeoutSec 5 -UseBasicParsing
        return ($response.StatusCode -eq 200)
    } catch {
        return $false
    }
}

function Test-APIProcessing {
    # Returns $true if a transcription job is currently running.
    # Uses a generous timeout: under heavy Whisper load the server can be slow to answer.
    try {
        $response = Invoke-WebRequest -Uri "http://localhost:5000/queue/status" -Method GET -TimeoutSec 20 -UseBasicParsing
        $status = $response.Content | ConvertFrom-Json
        return [bool]$status.is_processing
    } catch {
        return $false
    }
}

function Stop-SubtitleAPIProcesses {
    # Get-CimInstance works on both Windows PowerShell 5 and PowerShell 7
    # (Get-WmiObject does not exist in PS7, wmic is removed on recent Windows 11).
    Get-CimInstance Win32_Process -Filter "Name = 'python.exe' OR Name = 'pythonw.exe'" |
        Where-Object { $_.CommandLine -like "*subtitle_api.py*" } |
        ForEach-Object {
            Write-Log "Stopping process $($_.ProcessId)"
            Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
        }
}

function Start-SubtitleAPI {
    try {
        Write-Log "Starting subtitle_api.py..."
        $process = Start-Process -FilePath $PYTHON_EXE -ArgumentList "`"$API_SCRIPT`"" `
            -WorkingDirectory $SCRIPT_DIR -WindowStyle Hidden -PassThru
        Write-Log "Started with PID: $($process.Id)"
        return $process
    } catch {
        Write-Log "ERROR: Failed to start subtitle_api.py - $_"
        return $null
    }
}

Write-Log "=== Subtitle API Monitor Started ==="
Write-Log "Monitoring interval: $CHECK_INTERVAL seconds"

while ($true) {
    if (-not (Test-APIHealth)) {
        # Don't kill the server mid-transcription: the job queue is in-memory only,
        # so a forced restart loses every queued job.
        if (Test-APIProcessing) {
            Write-Log "WARNING: Health check failed but a transcription is in progress - skipping restart"
        } else {
            Write-Log "WARNING: API health check failed - attempting restart"
            Stop-SubtitleAPIProcesses
            Start-Sleep -Seconds 2

            $process = Start-SubtitleAPI
            if ($process) {
                Start-Sleep -Seconds $STARTUP_GRACE
                if (Test-APIHealth) {
                    Write-Log "SUCCESS: API server restarted and healthy"
                } else {
                    Write-Log "ERROR: API server started but health check still failing"
                }
            }
        }
    } else {
        Write-Log "OK: API health check passed"
    }

    Start-Sleep -Seconds $CHECK_INTERVAL
}
