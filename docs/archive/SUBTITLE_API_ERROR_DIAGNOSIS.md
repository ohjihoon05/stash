# Subtitle API Error Diagnosis Report

**Date**: 2025-10-20
**Issue**: Network error when fetching subtitle generation progress from API
**Status**: Critical - Feature Broken

---

## Executive Summary

The subtitle generation progress polling feature is failing with an **OpaqueResponseBlocking** error. This is caused by **CORS-opaque response blocking**, a security mechanism preventing cross-origin resources that don't explicitly allow access.

**Root Cause**: `fetch()` requests to `http://localhost:5000` are being blocked because the API response lacks proper CORS headers for cross-origin requests.

---

## Error Analysis

### Console Errors Observed

```
A resource is blocked by OpaqueResponseBlocking, please check browser console for details.

[Progress Poll] Error: TypeError: NetworkError when attempting to fetch resource.
    pollProgress http://localhost:9999/javascript:103
    progressInterval http://localhost:9999/javascript:179
    setInterval handler*generateSubtitles http://localhost:9999/javascript:178
```

### Error Context

**Location**: `custom.js:103` - Inside `pollProgress()` function
**Trigger**: Automatic polling every 2 seconds via `setInterval`
**API Endpoint**: `http://localhost:5000/queue/status?t={timestamp}`

---

## Technical Deep Dive

### What is OpaqueResponseBlocking?

**OpaqueResponseBlocking** is a modern browser security mechanism (introduced in Chrome 91+) that prevents cross-origin requests from being used when:

1. **CORS is not properly configured** on the API server
2. **Response doesn't include proper CORS headers**
3. **fetch() mode is 'cors'** (default) but server doesn't allow it

**Impact**: The browser blocks the response entirely, treating it as a network error.

---

## Root Cause Analysis

### 1. **CORS Configuration Issue** 🔴 CRITICAL

**Problem**: While `subtitle_api.py` has CORS configuration, it's **NOT being applied correctly**:

```python
# subtitle_api.py:25-32
CORS(app, resources={r"/*": {"origins": "*", "methods": ["GET", "POST", "OPTIONS"]}})

@app.after_request
def after_request(response):
    response.headers.add('Access-Control-Allow-Origin', '*')
    response.headers.add('Access-Control-Allow-Headers', 'Content-Type,Authorization')
    response.headers.add('Access-Control-Allow-Methods', 'GET,POST,OPTIONS')
    return response
```

**Why it fails**:
- Configuration looks correct BUT responses are still being blocked
- Likely Flask server is not running, crashed, or not responding properly
- Headers may not be reaching the browser due to server issues

### 2. **Cross-Origin Request Detection** 🟡 IMPORTANT

**Context**:
- Stash UI: `http://localhost:9999` (origin)
- Subtitle API: `http://localhost:5000` (different port = different origin)
- Even on localhost, **different ports = cross-origin** (CORS required)

**Browser Behavior**:
```
Origin: http://localhost:9999
Request: http://localhost:5000/queue/status
Result: CORS check required → No proper headers → BLOCKED
```

### 3. **Fetch Mode Mismatch** 🟢 SECONDARY

**Current Implementation** (`custom.js:103`):
```javascript
const response = await fetch(`${API_URL}/queue/status?t=${Date.now()}`);
```

**Default fetch() mode**: `cors` (requires CORS headers)
**Without CORS headers**: Request fails with NetworkError

---

## Why This Happens

### Sequence of Events

```
1. User clicks 🔊 Generate Subtitles button
2. Image request triggers API: /scene/{id} ✅ (no CORS needed for <img>)
3. Progress polling starts via setInterval
4. fetch() requests /queue/status every 2 seconds
5. Browser checks CORS headers
6. ❌ No CORS headers OR server not responding
7. Browser blocks response (OpaqueResponseBlocking)
8. fetch() throws NetworkError
9. Progress bar never updates
```

### Additional Evidence

**Working Components**:
- ✅ Button creation (`custom.js:50` - "Button added for scene 29")
- ✅ Image request trigger (`custom.js:159` - bypasses CORS)
- ✅ Progress bar creation (`custom.js:88`)

**Failing Component**:
- ❌ Progress polling fetch (`custom.js:103`)

---

## Diagnostics Checklist

### Server-Side Checks

1. **Is subtitle_api.py running?**
   ```bash
   # Check if process is running
   tasklist | findstr python

   # Check if port 5000 is listening
   netstat -ano | findstr :5000
   ```

2. **Test API directly** (browser or PowerShell):
   ```bash
   # PowerShell
   curl http://localhost:5000/health
   curl http://localhost:5000/queue/status
   ```

3. **Check Flask logs**:
   ```
   Look for:
   - Server startup messages
   - CORS configuration logs
   - Request logs showing /queue/status calls
   - Any error messages or crashes
   ```

### Browser-Side Checks

1. **Network Tab Analysis**:
   - Open DevTools → Network tab
   - Filter: `localhost:5000`
   - Check if requests appear at all
   - Check response headers (should include `Access-Control-Allow-Origin: *`)

2. **Response Headers Expected**:
   ```
   Access-Control-Allow-Origin: *
   Access-Control-Allow-Methods: GET, POST, OPTIONS
   Access-Control-Allow-Headers: Content-Type, Authorization
   Content-Type: application/json
   ```

---

## Solutions

### Solution 1: Verify API Server is Running 🔴 CRITICAL

**Problem**: If API server crashed or stopped, no CORS headers will be sent

**Fix**:
```bash
# Check if running
tasklist | findstr python

# If not running, start it
cd C:\Users\ohjh\stash
python subtitle_api.py

# Or use the batch file
start_subtitle_api.bat
```

### Solution 2: Test CORS Headers Directly 🟡 DIAGNOSTIC

**Test in browser console**:
```javascript
fetch('http://localhost:5000/queue/status')
  .then(r => {
    console.log('Headers:', [...r.headers.entries()]);
    return r.json();
  })
  .then(data => console.log('Data:', data))
  .catch(err => console.error('Error:', err));
```

**Expected Output**:
```
Headers: [
  ["access-control-allow-origin", "*"],
  ["content-type", "application/json"],
  ...
]
Data: {is_processing: false, progress: 0, ...}
```

**If you get NetworkError**: API server not running or not responding

### Solution 3: Add Error Handling & Retry Logic 🟢 ENHANCEMENT

**Current code issue**: Silent failure, no user feedback

**Enhanced `pollProgress()` function**:
```javascript
async function pollProgress(sceneId, button, iconSpan) {
    const MAX_RETRIES = 3;
    let retryCount = 0;

    try {
        const overlay = document.getElementById('subtitle-progress-overlay');
        if (!overlay) return false;

        const progressBar = document.getElementById('progress-bar');
        const progressPercent = document.getElementById('progress-percent');
        const progressMessage = document.getElementById('progress-message');

        while (retryCount < MAX_RETRIES) {
            try {
                const response = await fetch(`${API_URL}/queue/status?t=${Date.now()}`, {
                    method: 'GET',
                    mode: 'cors',
                    headers: {
                        'Accept': 'application/json'
                    }
                });

                if (!response.ok) {
                    throw new Error(`HTTP ${response.status}`);
                }

                const data = await response.json();

                // Update progress UI
                if (data.is_processing && data.current_job?.scene_id === sceneId) {
                    const progress = data.progress || 0;
                    progressBar.style.width = progress + '%';
                    progressPercent.textContent = progress + '%';
                    progressMessage.textContent = data.status_message || 'Processing...';
                    return true; // Continue polling
                } else if (!data.is_processing && progressBar.style.width !== '0%') {
                    // Completed
                    progressBar.style.width = '100%';
                    progressPercent.textContent = '100%';
                    progressMessage.textContent = '✅ 완료! 페이지를 새로고침하세요.';
                    setTimeout(() => {
                        overlay.remove();
                        button.disabled = false;
                        iconSpan.textContent = '🔊';
                    }, 3000);
                    return false; // Stop polling
                }

                return true; // Continue polling
            } catch (fetchError) {
                retryCount++;
                console.warn(`[Progress Poll] Retry ${retryCount}/${MAX_RETRIES}:`, fetchError);

                if (retryCount >= MAX_RETRIES) {
                    throw fetchError;
                }

                // Wait 1 second before retry
                await new Promise(resolve => setTimeout(resolve, 1000));
            }
        }

    } catch (error) {
        console.error('[Progress Poll] Fatal Error:', error);

        // Show user-friendly error
        const progressMessage = document.getElementById('progress-message');
        if (progressMessage) {
            progressMessage.innerHTML = '⚠️ API 연결 실패. 서버 상태를 확인하세요.';
            progressMessage.style.color = '#ff6b6b';
        }

        return false; // Stop polling on fatal error
    }
}
```

### Solution 4: Add Health Check Before Polling 🟢 PREVENTIVE

**Add initial health check**:
```javascript
async function checkAPIHealth() {
    try {
        const response = await fetch(`${API_URL}/health`, {
            method: 'GET',
            mode: 'cors',
            signal: AbortSignal.timeout(5000) // 5 second timeout
        });

        if (response.ok) {
            const data = await response.json();
            console.log('[API Health]', data);
            return true;
        }
        return false;
    } catch (error) {
        console.error('[API Health] Check failed:', error);
        return false;
    }
}

// Modified generateSubtitles function
async function generateSubtitles(sceneId, button, iconSpan) {
    // Check API health first
    const isHealthy = await checkAPIHealth();
    if (!isHealthy) {
        alert('⚠️ Subtitle API 서버가 응답하지 않습니다.\n\nsubtitle_api.py가 실행 중인지 확인하세요.');
        return;
    }

    // Continue with existing logic...
}
```

### Solution 5: Alternative - Use JSONP (DEPRECATED) 🟡 FALLBACK

**Note**: JSONP was previously used but switched to fetch() for CSP compliance

**If CORS cannot be fixed**, fallback to JSONP:
```javascript
function pollProgressJSONP(sceneId, button, iconSpan) {
    return new Promise((resolve, reject) => {
        const callbackName = `jsonp_${Date.now()}`;

        window[callbackName] = (data) => {
            delete window[callbackName];
            resolve(data);
        };

        const script = document.createElement('script');
        script.src = `${API_URL}/queue/status?callback=${callbackName}&t=${Date.now()}`;
        script.onerror = () => {
            delete window[callbackName];
            reject(new Error('JSONP request failed'));
        };

        document.head.appendChild(script);
        setTimeout(() => {
            if (script.parentNode) {
                script.parentNode.removeChild(script);
            }
        }, 500);
    });
}
```

**Note**: This requires CSP `script-src` permission and is less secure than fetch()

---

## Recommended Action Plan

### Immediate Actions (Priority Order)

1. **🔴 CRITICAL - Verify API Server Status**
   ```bash
   # Check if subtitle_api.py is running
   tasklist | findstr python
   netstat -ano | findstr :5000

   # If not running, start it
   cd C:\Users\ohjh\stash
   python subtitle_api.py
   ```

2. **🟡 DIAGNOSTIC - Test CORS Headers**
   - Open browser console on Stash UI (`http://localhost:9999`)
   - Run test fetch command (from Solution 2)
   - Verify CORS headers are present in response

3. **🟢 FIX - Implement Enhanced Error Handling**
   - Update `custom.js` with retry logic (Solution 3)
   - Add health check before polling (Solution 4)
   - Provide user feedback on API errors

### Long-Term Improvements

1. **Server Monitoring**
   - Add automatic API server restart on crash
   - Implement health check endpoint monitoring
   - Add logging for CORS-related errors

2. **User Experience**
   - Add visual indicator when API is unreachable
   - Show retry attempts in progress bar
   - Provide troubleshooting link on error

3. **Documentation**
   - Create troubleshooting guide
   - Document API server startup procedure
   - Add debugging section to README

---

## Testing Procedures

### Manual Test Steps

1. **Start subtitle_api.py**:
   ```bash
   python subtitle_api.py
   ```
   Expected: Server starts on port 5000

2. **Test health endpoint**:
   ```bash
   curl http://localhost:5000/health
   ```
   Expected: `{"status": "ok", ...}`

3. **Test CORS headers**:
   ```bash
   curl -H "Origin: http://localhost:9999" -v http://localhost:5000/queue/status
   ```
   Expected headers:
   ```
   Access-Control-Allow-Origin: *
   Access-Control-Allow-Methods: GET, POST, OPTIONS
   ```

4. **Test in browser**:
   - Open Stash UI: `http://localhost:9999`
   - Navigate to any scene page
   - Open DevTools → Console
   - Run: `fetch('http://localhost:5000/queue/status').then(r => r.json()).then(console.log)`
   - Expected: JSON response with queue status

5. **Test full workflow**:
   - Click 🔊 Generate Subtitles button
   - Watch console for errors
   - Verify progress bar appears
   - Check Network tab for `/queue/status` requests
   - Verify progress updates every 2 seconds

---

## Common Pitfalls

### Pitfall 1: Flask Server Not Running
**Symptom**: NetworkError, no response in Network tab
**Check**: `tasklist | findstr python` and `netstat -ano | findstr :5000`
**Fix**: Start subtitle_api.py

### Pitfall 2: CORS Headers Not Sent
**Symptom**: 200 OK but OpaqueResponseBlocking error
**Check**: Network tab → Response Headers
**Fix**: Verify Flask-CORS is installed and configured

### Pitfall 3: CSP Blocking fetch()
**Symptom**: CSP violation in console
**Check**: Look for "Content-Security-Policy" errors
**Fix**: Verify `config.yml` has `connect-src: http://localhost:5000`

### Pitfall 4: Port Already in Use
**Symptom**: Flask fails to start with "Address already in use"
**Check**: `netstat -ano | findstr :5000`
**Fix**: Kill conflicting process or change port

---

## Environment Verification

### Current Configuration

**Stash Config** (`config.yml:48-57`):
```yaml
security:
  csp:
    connect-src:
      - 'self'
      - 'data:'
      - 'ws:'
      - 'wss:'
      - https://cc1234-stashtag.hf.space
      - http://localhost:5000      # ✅ API endpoint allowed
      - http://127.0.0.1:5000
```

**API Server** (`subtitle_api.py:24-32`):
```python
CORS(app, resources={r"/*": {"origins": "*"}})  # ✅ CORS enabled

@app.after_request
def after_request(response):
    response.headers.add('Access-Control-Allow-Origin', '*')
    # ✅ Proper CORS headers
```

**Custom JS** (`custom.js:6, 103`):
```javascript
const API_URL = 'http://localhost:5000';  // ✅ Correct endpoint

const response = await fetch(`${API_URL}/queue/status?t=${Date.now()}`);
// ✅ Using fetch() for CORS compliance
```

**Configuration Status**: ✅ All configurations are correct
**Likely Issue**: 🔴 API server not running or not responding

---

## Related Issues & References

- **CSP_FIX_RESOLUTION.md**: Previous CSP-related fixes (JSONP → fetch migration)
- **Browser Security**: OpaqueResponseBlocking introduced in Chrome 91+
- **CORS Specification**: https://developer.mozilla.org/en-US/docs/Web/HTTP/CORS
- **Fetch API**: https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API

---

## Conclusion

The subtitle generation progress polling is failing due to **OpaqueResponseBlocking**, which is triggered when:

1. **API server is not running** (most likely cause)
2. **CORS headers are missing from responses**
3. **Network connectivity issues between Stash and API**

**Immediate Fix**: Verify `subtitle_api.py` is running and accessible

**Long-Term Fix**: Implement enhanced error handling with retry logic and health checks

**Success Criteria**:
- ✅ API server running on port 5000
- ✅ CORS headers present in all responses
- ✅ Progress polling successful in browser console
- ✅ Progress bar updates every 2 seconds
- ✅ No NetworkError or OpaqueResponseBlocking errors

---

**Report Generated**: 2025-10-20
**Author**: Claude Code Analysis
**Status**: Ready for Implementation
