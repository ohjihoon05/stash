# Subtitle API Fix Implementation Plan

**Date**: 2025-10-20
**Target**: Fix OpaqueResponseBlocking error in subtitle generation progress polling
**Estimated Time**: 2-3 hours
**Status**: Ready for Implementation

---

## Plan Overview

This plan addresses the **NetworkError/OpaqueResponseBlocking** issue preventing subtitle generation progress updates. The fix involves both immediate server verification and long-term code improvements for robustness.

### Goals

1. ✅ Restore subtitle generation progress polling functionality
2. ✅ Implement robust error handling with retry logic
3. ✅ Add proactive health checks to prevent silent failures
4. ✅ Improve user feedback on API connectivity issues
5. ✅ Create automated server monitoring for reliability

---

## Phase 1: Immediate Diagnostics & Quick Fix (30 min)

### Priority: 🔴 CRITICAL

**Goal**: Verify API server status and restore basic functionality

### Step 1.1: Check API Server Status

**Action**: Verify if `subtitle_api.py` is running

```bash
# Check if Python process is running
tasklist | findstr python

# Check if port 5000 is listening
netstat -ano | findstr :5000
```

**Expected Output**:
```
python.exe                   12345 Console                 1    150,000 K
  TCP    0.0.0.0:5000           0.0.0.0:0              LISTENING       12345
```

**If NOT running**: Proceed to Step 1.2
**If running**: Proceed to Step 1.3 (server is up but may have issues)

---

### Step 1.2: Start API Server

**Action**: Start the subtitle API server

**Method 1: Direct Python** (Recommended for debugging)
```bash
cd C:\Users\ohjh\stash
python subtitle_api.py
```

**Method 2: Batch File**
```bash
cd C:\Users\ohjh\stash
start_subtitle_api.bat
```

**Expected Console Output**:
```
[2025-10-20 XX:XX:XX] INFO: Subtitle Generation API Server starting...
[2025-10-20 XX:XX:XX] INFO: Loading Whisper model cache...
 * Running on http://0.0.0.0:5000
 * Running on http://127.0.0.1:5000
```

**Verification**:
```bash
curl http://localhost:5000/health
```

**Expected Response**:
```json
{
  "status": "ok",
  "service": "Subtitle Generation API",
  "version": "1.0.0"
}
```

---

### Step 1.3: Test CORS Headers

**Action**: Verify CORS headers are being sent correctly

**PowerShell Command**:
```powershell
curl.exe -H "Origin: http://localhost:9999" -v http://localhost:5000/queue/status
```

**Look for these headers in response**:
```
Access-Control-Allow-Origin: *
Access-Control-Allow-Methods: GET, POST, OPTIONS
Access-Control-Allow-Headers: Content-Type, Authorization
Content-Type: application/json
```

**Browser Console Test**:
1. Open Stash UI: `http://localhost:9999`
2. Open DevTools → Console
3. Run:
```javascript
fetch('http://localhost:5000/queue/status')
  .then(r => {
    console.log('Status:', r.status);
    console.log('Headers:', [...r.headers.entries()]);
    return r.json();
  })
  .then(data => console.log('Data:', data))
  .catch(err => console.error('Error:', err));
```

**Expected**: JSON response with queue status
**If NetworkError**: Server is not responding or CORS not configured

---

### Step 1.4: Quick Validation

**Action**: Test full subtitle generation workflow

1. Navigate to any scene: `http://localhost:9999/scenes/29`
2. Open DevTools → Console
3. Click 🔊 Generate Subtitles button
4. Watch console for errors
5. Check Network tab for `/queue/status` requests

**Success Criteria**:
- ✅ Progress bar appears
- ✅ No NetworkError in console
- ✅ `/queue/status` requests appear in Network tab
- ✅ Progress updates every 2 seconds

**If successful**: Phase 1 complete, move to Phase 2
**If failed**: Check Flask logs for errors, verify CORS configuration

---

## Phase 2: Robust Error Handling Implementation (1 hour)

### Priority: 🟡 HIGH

**Goal**: Implement retry logic and health checks to prevent silent failures

### Step 2.1: Add Health Check Function

**File**: `docker/production/config/custom.js`
**Location**: After line 89 (after `createProgressBar` function)

**Implementation**:
```javascript
    async function checkAPIHealth() {
        try {
            const controller = new AbortController();
            const timeoutId = setTimeout(() => controller.abort(), 5000); // 5 second timeout

            const response = await fetch(`${API_URL}/health`, {
                method: 'GET',
                mode: 'cors',
                signal: controller.signal
            });

            clearTimeout(timeoutId);

            if (response.ok) {
                const data = await response.json();
                console.log('[API Health] ✅', data);
                return true;
            }

            console.warn('[API Health] Server responded but not OK:', response.status);
            return false;
        } catch (error) {
            if (error.name === 'AbortError') {
                console.error('[API Health] ⏱️ Timeout - Server not responding within 5 seconds');
            } else {
                console.error('[API Health] ❌ Check failed:', error.message);
            }
            return false;
        }
    }
```

**Why**: Proactively detect API server issues before attempting subtitle generation

---

### Step 2.2: Enhanced pollProgress with Retry Logic

**File**: `docker/production/config/custom.js`
**Location**: Replace existing `pollProgress` function (lines 91-147)

**Implementation**:
```javascript
    async function pollProgress(sceneId, button, iconSpan) {
        const MAX_RETRIES = 3;
        const RETRY_DELAY = 1000; // 1 second
        let retryCount = 0;

        try {
            const overlay = document.getElementById('subtitle-progress-overlay');
            if (!overlay) {
                console.warn('[Progress Poll] Overlay removed, stopping poll');
                return false;
            }

            const progressBar = document.getElementById('progress-bar');
            const progressPercent = document.getElementById('progress-percent');
            const progressMessage = document.getElementById('progress-message');

            // Retry loop for transient network errors
            while (retryCount < MAX_RETRIES) {
                try {
                    const controller = new AbortController();
                    const timeoutId = setTimeout(() => controller.abort(), 8000); // 8 second timeout

                    const response = await fetch(`${API_URL}/queue/status?t=${Date.now()}`, {
                        method: 'GET',
                        mode: 'cors',
                        headers: {
                            'Accept': 'application/json'
                        },
                        signal: controller.signal
                    });

                    clearTimeout(timeoutId);

                    if (!response.ok) {
                        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
                    }

                    const data = await response.json();

                    // Successfully fetched data - reset retry counter
                    retryCount = 0;

                    // Update progress UI
                    if (data.is_processing && data.current_job && data.current_job.scene_id === sceneId) {
                        const progress = data.progress || 0;
                        progressBar.style.width = progress + '%';
                        progressPercent.textContent = progress + '%';
                        progressMessage.textContent = data.status_message || 'Processing...';
                        progressMessage.style.color = 'rgba(255,255,255,0.7)';
                        return true; // Continue polling
                    } else if (!data.is_processing && data.progress === 0) {
                        // Check if we completed
                        if (progressBar.style.width !== '0%') {
                            // Completed
                            progressBar.style.width = '100%';
                            progressPercent.textContent = '100%';
                            progressMessage.textContent = '✅ 완료! 페이지를 새로고침하세요.';
                            progressMessage.style.color = '#4ade80';

                            setTimeout(() => {
                                overlay.remove();
                                button.disabled = false;
                                iconSpan.textContent = '🔊';
                                button.title = 'Generate subtitles using Whisper AI';
                            }, 3000);

                            return false; // Stop polling
                        } else {
                            return true; // Continue polling - not started yet
                        }
                    } else {
                        return true; // Continue polling
                    }

                } catch (fetchError) {
                    retryCount++;

                    if (fetchError.name === 'AbortError') {
                        console.warn(`[Progress Poll] ⏱️ Timeout (attempt ${retryCount}/${MAX_RETRIES})`);
                    } else {
                        console.warn(`[Progress Poll] 🔄 Retry ${retryCount}/${MAX_RETRIES}:`, fetchError.message);
                    }

                    // Show retry attempt to user
                    if (progressMessage) {
                        progressMessage.textContent = `⏳ 재시도 중... (${retryCount}/${MAX_RETRIES})`;
                        progressMessage.style.color = '#fbbf24';
                    }

                    if (retryCount >= MAX_RETRIES) {
                        throw fetchError; // Max retries exceeded
                    }

                    // Wait before retry
                    await new Promise(resolve => setTimeout(resolve, RETRY_DELAY));
                }
            }

        } catch (error) {
            console.error('[Progress Poll] ❌ Fatal Error:', error);

            // Show user-friendly error message
            const progressMessage = document.getElementById('progress-message');
            if (progressMessage) {
                progressMessage.innerHTML = '⚠️ API 연결 실패<br><small>subtitle_api.py 서버 상태를 확인하세요</small>';
                progressMessage.style.color = '#ff6b6b';
                progressMessage.style.fontSize = '11px';
            }

            // Change button to error state
            iconSpan.textContent = '❌';
            button.title = 'API connection failed - check server status';

            // Auto-clear error after 5 seconds
            setTimeout(() => {
                const overlay = document.getElementById('subtitle-progress-overlay');
                if (overlay) overlay.remove();
                button.disabled = false;
                iconSpan.textContent = '🔊';
                button.title = 'Generate subtitles using Whisper AI';
            }, 5000);

            return false; // Stop polling on fatal error
        }
    }
```

**Key Improvements**:
- ✅ Retry logic with configurable attempts
- ✅ Timeout handling (8 second timeout per request)
- ✅ User-friendly error messages
- ✅ Visual feedback during retries
- ✅ Auto-recovery after errors

---

### Step 2.3: Add Health Check to generateSubtitles

**File**: `docker/production/config/custom.js`
**Location**: Modify `generateSubtitles` function (lines 149-199)

**Changes**:
```javascript
    async function generateSubtitles(sceneId, button, iconSpan) {
        const originalIcon = iconSpan.textContent;

        try {
            // 🆕 ADD: Proactive health check before starting
            console.log('[Subtitle Gen] Checking API health...');
            const isHealthy = await checkAPIHealth();

            if (!isHealthy) {
                alert('⚠️ Subtitle API 서버가 응답하지 않습니다.\n\n' +
                      '해결 방법:\n' +
                      '1. subtitle_api.py가 실행 중인지 확인\n' +
                      '2. 포트 5000이 사용 가능한지 확인\n' +
                      '3. http://localhost:5000/health 접속 테스트');
                return;
            }

            console.log('[Subtitle Gen] API health check passed ✅');

            button.disabled = true;
            iconSpan.textContent = '⏳';

            // Trigger subtitle generation via image request (CORS-free method)
            const img = new Image();
            img.style.display = 'none';
            img.src = `${API_URL}/scene/${sceneId}?language=en&model=base&t=${Date.now()}`;
            document.body.appendChild(img);

            // Clean up image element
            setTimeout(() => {
                if (img.parentNode) img.parentNode.removeChild(img);
            }, 1000);

            iconSpan.textContent = '🔄';
            button.title = 'Generating...';

            // Create progress bar overlay
            const videoPlayer = document.getElementById('VideoJsPlayer');
            if (videoPlayer) {
                createProgressBar(videoPlayer);

                // Start polling progress
                if (progressInterval) clearInterval(progressInterval);

                progressInterval = setInterval(async () => {
                    const shouldContinue = await pollProgress(sceneId, button, iconSpan);
                    if (!shouldContinue) {
                        clearInterval(progressInterval);
                        progressInterval = null;
                    }
                }, 2000); // Poll every 2 seconds
            }

        } catch (error) {
            console.error('[Subtitle Gen] ❌ Error:', error);
            iconSpan.textContent = '❌';

            const overlay = document.getElementById('subtitle-progress-overlay');
            if (overlay) overlay.remove();

            setTimeout(() => {
                button.disabled = false;
                iconSpan.textContent = originalIcon;
            }, 3000);
        }
    }
```

**Why**: Prevent starting subtitle generation if API is unreachable

---

### Step 2.4: Test Enhanced Implementation

**Action**: Verify new error handling works correctly

**Test 1: Normal Operation** (API running)
```
1. Start subtitle_api.py
2. Navigate to scene page
3. Click 🔊 button
4. Verify health check passes
5. Verify progress updates
```

**Test 2: API Down** (API not running)
```
1. Stop subtitle_api.py
2. Navigate to scene page
3. Click 🔊 button
4. Verify alert shows: "API 서버가 응답하지 않습니다"
5. Verify no polling starts
```

**Test 3: Transient Network Issues** (Simulate with DevTools)
```
1. Start subtitle_api.py
2. Open DevTools → Network tab
3. Set throttling to "Offline" for 3 seconds
4. Click 🔊 button during offline period
5. Verify retry logic kicks in
6. Verify progress recovers when back online
```

---

## Phase 3: Automated Server Monitoring (1 hour)

### Priority: 🟢 MEDIUM

**Goal**: Ensure API server runs reliably with automatic restart on failure

### Step 3.1: Create Server Monitor Script

**File**: Create `C:\Users\ohjh\stash\monitor_subtitle_api.ps1`

**Implementation**:
```powershell
# Subtitle API Server Monitor Script
# Ensures subtitle_api.py is always running

$API_SCRIPT = "C:\Users\ohjh\stash\subtitle_api.py"
$PYTHON_EXE = "python"
$CHECK_INTERVAL = 30 # seconds
$LOG_FILE = "C:\Users\ohjh\stash\logs\subtitle_api_monitor.log"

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
        if ($response.StatusCode -eq 200) {
            return $true
        }
    } catch {
        return $false
    }
    return $false
}

function Start-SubtitleAPI {
    try {
        Write-Log "Starting subtitle_api.py..."
        $process = Start-Process -FilePath $PYTHON_EXE -ArgumentList $API_SCRIPT -WindowStyle Hidden -PassThru
        Write-Log "Started with PID: $($process.Id)"
        Start-Sleep -Seconds 5 # Give it time to start
        return $process
    } catch {
        Write-Log "ERROR: Failed to start subtitle_api.py - $_"
        return $null
    }
}

Write-Log "=== Subtitle API Monitor Started ==="
Write-Log "Monitoring interval: $CHECK_INTERVAL seconds"

while ($true) {
    $isHealthy = Test-APIHealth

    if (-not $isHealthy) {
        Write-Log "WARNING: API health check failed - attempting restart"

        # Kill any existing python processes running subtitle_api.py
        Get-Process -Name python -ErrorAction SilentlyContinue | Where-Object {
            $_.CommandLine -like "*subtitle_api.py*"
        } | Stop-Process -Force

        Start-Sleep -Seconds 2

        # Start new instance
        $process = Start-SubtitleAPI

        if ($process) {
            Start-Sleep -Seconds 3
            $recheckHealthy = Test-APIHealth
            if ($recheckHealthy) {
                Write-Log "SUCCESS: API server restarted and healthy"
            } else {
                Write-Log "ERROR: API server started but health check still failing"
            }
        }
    } else {
        Write-Log "✓ API health check passed"
    }

    Start-Sleep -Seconds $CHECK_INTERVAL
}
```

**Usage**:
```powershell
# Run in PowerShell
cd C:\Users\ohjh\stash
powershell -ExecutionPolicy Bypass -File monitor_subtitle_api.ps1
```

---

### Step 3.2: Create Auto-Start on Windows Boot

**File**: Create `C:\Users\ohjh\stash\setup_autostart.bat`

**Implementation**:
```batch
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
```

**Usage**:
```batch
# Run as Administrator
setup_autostart.bat
```

**Verify**:
```batch
# Check if task was created
schtasks /query /tn StashSubtitleAPIMonitor
```

---

### Step 3.3: Create Manual Control Scripts

**File**: Create `C:\Users\ohjh\stash\start_monitor.bat`

```batch
@echo off
echo Starting Subtitle API Monitor...
powershell -ExecutionPolicy Bypass -File "%~dp0monitor_subtitle_api.ps1"
```

**File**: Create `C:\Users\ohjh\stash\stop_monitor.bat`

```batch
@echo off
echo Stopping Subtitle API Monitor...

REM Kill PowerShell processes running the monitor script
for /f "tokens=2" %%i in ('tasklist /fi "imagename eq powershell.exe" /fo list ^| findstr /i "PID:"') do (
    tasklist /fi "PID eq %%i" /v | findstr /i "monitor_subtitle_api.ps1" >nul
    if not errorlevel 1 (
        echo Stopping monitor process %%i
        taskkill /PID %%i /F
    )
)

REM Kill subtitle_api.py
taskkill /F /IM python.exe /FI "WINDOWTITLE eq subtitle_api.py*" 2>nul

echo Monitor stopped
pause
```

---

## Phase 4: Enhanced Logging & Debugging (30 min)

### Priority: 🟢 LOW

**Goal**: Add comprehensive logging for troubleshooting

### Step 4.1: Add Logging to subtitle_api.py

**File**: `subtitle_api.py`
**Location**: Enhance logging configuration (around line 34)

**Changes**:
```python
# Configure logging with file output
import logging
from logging.handlers import RotatingFileHandler
import os

# Create logs directory
os.makedirs('logs', exist_ok=True)

# Configure logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

# File handler with rotation
file_handler = RotatingFileHandler(
    'logs/subtitle_api.log',
    maxBytes=10*1024*1024,  # 10MB
    backupCount=5
)
file_handler.setLevel(logging.INFO)

# Console handler
console_handler = logging.StreamHandler()
console_handler.setLevel(logging.INFO)

# Formatter
formatter = logging.Formatter('[%(asctime)s] %(levelname)s: %(message)s')
file_handler.setFormatter(formatter)
console_handler.setFormatter(formatter)

# Add handlers
logger.addHandler(file_handler)
logger.addHandler(console_handler)
```

**Add CORS logging** (after line 32):
```python
@app.after_request
def after_request(response):
    origin = request.headers.get('Origin', 'Unknown')
    logger.debug(f"CORS response for {request.path} from origin: {origin}")

    response.headers.add('Access-Control-Allow-Origin', '*')
    response.headers.add('Access-Control-Allow-Headers', 'Content-Type,Authorization')
    response.headers.add('Access-Control-Allow-Methods', 'GET,POST,OPTIONS')
    return response
```

---

### Step 4.2: Add Request Logging

**File**: `subtitle_api.py`
**Location**: Add before route definitions (around line 180)

**Implementation**:
```python
@app.before_request
def log_request():
    logger.info(f"{request.method} {request.path} - Origin: {request.headers.get('Origin', 'N/A')}")

@app.after_request
def log_response(response):
    logger.info(f"Response {response.status_code} for {request.method} {request.path}")
    return response
```

---

## Phase 5: Testing & Validation (30 min)

### Priority: 🔴 CRITICAL

**Goal**: Comprehensive testing of all improvements

### Test Suite

#### Test 1: Basic Functionality
```
Precondition: API server running
Steps:
1. Navigate to scene page
2. Click 🔊 Generate Subtitles
3. Wait for completion

Expected:
✅ Health check passes
✅ Progress bar appears
✅ Progress updates every 2 seconds
✅ Completion message shows
✅ Button returns to normal state
```

#### Test 2: API Server Down
```
Precondition: API server NOT running
Steps:
1. Navigate to scene page
2. Click 🔊 Generate Subtitles

Expected:
✅ Health check fails
✅ Alert shows with helpful message
✅ No polling starts
✅ Button remains enabled
```

#### Test 3: Network Interruption Recovery
```
Precondition: API server running
Steps:
1. Start subtitle generation
2. Stop API server during processing
3. Restart API server

Expected:
✅ Retry logic activates
✅ "재시도 중..." message appears
✅ Progress recovers after server restart
✅ OR error message after max retries
```

#### Test 4: Monitor Script
```
Precondition: Monitor script running
Steps:
1. Start monitor script
2. Kill subtitle_api.py process
3. Wait 30 seconds

Expected:
✅ Monitor detects failure
✅ Monitor restarts API automatically
✅ Health check passes after restart
✅ Log file shows restart event
```

#### Test 5: Auto-Start on Boot
```
Precondition: Task scheduler configured
Steps:
1. Restart Windows
2. Log in
3. Wait 1 minute
4. Check API status

Expected:
✅ Monitor starts automatically
✅ API server starts automatically
✅ http://localhost:5000/health responds
```

---

## Success Criteria

### Must Have (Phase 1-2)
- ✅ API server running and responding
- ✅ CORS headers present in all responses
- ✅ Progress polling works without errors
- ✅ Health check prevents operations when API down
- ✅ Retry logic handles transient failures
- ✅ User-friendly error messages displayed

### Should Have (Phase 3)
- ✅ Monitor script detects and restarts failed server
- ✅ Auto-start on Windows boot configured
- ✅ Manual control scripts available

### Nice to Have (Phase 4)
- ✅ Comprehensive logging to files
- ✅ CORS request/response logging
- ✅ Log rotation configured

---

## Rollback Plan

If implementation causes issues:

### Rollback Step 1: Restore Original custom.js
```bash
cd C:\Users\ohjh\stash
git checkout docker/production/config/custom.js
docker restart stash
```

### Rollback Step 2: Stop Monitor
```bash
stop_monitor.bat
schtasks /delete /tn "StashSubtitleAPIMonitor" /f
```

### Rollback Step 3: Verify Basic Functionality
```bash
# Start API manually
python subtitle_api.py

# Test in browser
curl http://localhost:5000/health
```

---

## Post-Implementation Checklist

After completing all phases:

- [ ] API server runs on port 5000
- [ ] Health endpoint responds: `curl http://localhost:5000/health`
- [ ] CORS headers present in responses
- [ ] Progress polling works in browser
- [ ] Health check alert appears when API down
- [ ] Retry logic tested with network interruption
- [ ] Monitor script restarts failed server
- [ ] Auto-start configured in Task Scheduler
- [ ] Log files created in `logs/` directory
- [ ] All test cases passed
- [ ] Documentation updated

---

## Maintenance Notes

### Regular Checks
- **Weekly**: Check `logs/subtitle_api.log` for errors
- **Monthly**: Verify auto-start still configured
- **After Windows Update**: Test auto-start functionality

### Log File Management
```bash
# View recent API logs
tail -n 50 C:\Users\ohjh\stash\logs\subtitle_api.log

# View monitor logs
tail -n 50 C:\Users\ohjh\stash\logs\subtitle_api_monitor.log

# Clear old logs (keep last 5 backups)
# Automatic with RotatingFileHandler
```

### Troubleshooting Commands
```bash
# Check if API is running
tasklist | findstr python
netstat -ano | findstr :5000

# Check if monitor is running
tasklist /v | findstr monitor_subtitle_api

# Restart everything
stop_monitor.bat
start_monitor.bat
```

---

## Timeline Estimate

| Phase | Tasks | Time | Priority |
|-------|-------|------|----------|
| Phase 1 | Diagnostics & Quick Fix | 30 min | 🔴 CRITICAL |
| Phase 2 | Error Handling Implementation | 1 hour | 🟡 HIGH |
| Phase 3 | Automated Monitoring | 1 hour | 🟢 MEDIUM |
| Phase 4 | Enhanced Logging | 30 min | 🟢 LOW |
| Phase 5 | Testing & Validation | 30 min | 🔴 CRITICAL |
| **Total** | | **3.5 hours** | |

**Minimum Viable Fix**: Phases 1-2 (1.5 hours)
**Production Ready**: Phases 1-3 (2.5 hours)
**Fully Hardened**: All Phases (3.5 hours)

---

## Next Steps

1. **Immediate**: Execute Phase 1 to verify API server status
2. **Short-term**: Implement Phase 2 for robust error handling
3. **Long-term**: Deploy Phase 3 for reliability
4. **Optional**: Add Phase 4 for debugging capabilities

---

**Plan Created**: 2025-10-20
**Author**: Claude Code Implementation Planning
**Status**: Ready for Execution
**Approval**: Awaiting User Confirmation
