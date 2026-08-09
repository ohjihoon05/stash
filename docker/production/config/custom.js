// Stash Custom JS - Video.js Integrated Subtitle Button with Progress
(function() {
    'use strict';

    const STASH_URL = window.location.origin;
    const API_URL = 'http://localhost:5000';

    console.log('[Subtitle Gen] Script loaded');

    let progressInterval = null;

    function addSubtitleButton() {
        const sceneIdMatch = window.location.pathname.match(/\/scenes\/(\d+)/);
        if (!sceneIdMatch) return;

        const sceneId = sceneIdMatch[1];
        if (document.getElementById('vjs-subtitle-gen-button')) return;

        const videoPlayer = document.getElementById('VideoJsPlayer');
        if (!videoPlayer) return;

        const subsButton = videoPlayer.querySelector('.vjs-subs-caps-button');
        if (!subsButton) return;

        // 🔊 Generate Subtitles Button
        const genContainer = document.createElement('div');
        genContainer.id = 'vjs-subtitle-gen-button';
        genContainer.className = 'vjs-menu-button vjs-menu-button-popup vjs-control vjs-button';

        const genButton = document.createElement('button');
        genButton.className = 'vjs-menu-button vjs-menu-button-popup vjs-button';
        genButton.type = 'button';
        genButton.title = 'Generate subtitles using Whisper AI';

        const genIcon = document.createElement('span');
        genIcon.className = 'vjs-icon-placeholder';
        genIcon.style.cssText = `font-family: VideoJS; font-size: 1.5em; line-height: 1.67;`;
        genIcon.textContent = '🔊';

        genButton.appendChild(genIcon);
        genContainer.appendChild(genButton);
        subsButton.parentNode.insertBefore(genContainer, subsButton.nextSibling);

        genButton.addEventListener('click', async (e) => {
            e.preventDefault();
            e.stopPropagation();
            await generateSubtitles(sceneId, genButton, genIcon);
        });

        console.log('[Subtitle Gen] Button added for scene', sceneId);
    }

    function createProgressBar(videoPlayer) {
        // Remove existing progress bar if any
        const existing = document.getElementById('subtitle-progress-overlay');
        if (existing) existing.remove();

        const overlay = document.createElement('div');
        overlay.id = 'subtitle-progress-overlay';
        overlay.style.cssText = `
            position: absolute;
            bottom: 60px;
            left: 50%;
            transform: translateX(-50%);
            background: rgba(0, 0, 0, 0.85);
            backdrop-filter: blur(10px);
            border-radius: 8px;
            padding: 12px 16px;
            min-width: 300px;
            max-width: 400px;
            z-index: 10000;
            box-shadow: 0 4px 12px rgba(0,0,0,0.3);
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
        `;

        overlay.innerHTML = `
            <div style="color: #fff; font-size: 12px; font-weight: 600; margin-bottom: 8px; display: flex; justify-content: space-between; align-items: center;">
                <span>🎬 자막 생성 중...</span>
                <span id="progress-percent" style="color: #667eea; font-size: 14px; font-weight: 700;">0%</span>
            </div>
            <div style="background: rgba(255,255,255,0.1); border-radius: 6px; height: 6px; overflow: hidden;">
                <div id="progress-bar" style="background: linear-gradient(90deg, #667eea 0%, #764ba2 100%); height: 100%; width: 0%; transition: width 0.3s ease; border-radius: 6px;"></div>
            </div>
            <div id="progress-message" style="color: rgba(255,255,255,0.7); font-size: 11px; margin-top: 6px; line-height: 1.4;"></div>
        `;

        videoPlayer.appendChild(overlay);
        return overlay;
    }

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

    async function generateSubtitles(sceneId, button, iconSpan) {
        const originalIcon = iconSpan.textContent;

        try {
            // Proactive health check before starting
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

    function init() {
        // Try multiple times to catch dynamic content loading
        setTimeout(addSubtitleButton, 100);
        setTimeout(addSubtitleButton, 500);
        setTimeout(addSubtitleButton, 1000);
        setTimeout(addSubtitleButton, 2000);

        // Monitor URL changes for SPA navigation
        let lastUrl = location.href;
        new MutationObserver(() => {
            const url = location.href;
            if (url !== lastUrl) {
                lastUrl = url;

                // Clear progress polling when leaving scene
                if (progressInterval) {
                    clearInterval(progressInterval);
                    progressInterval = null;
                }

                setTimeout(addSubtitleButton, 500);
            }
        }).observe(document.body, {
            childList: true,
            subtree: true
        });
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }

})();
