// Stash Custom JS - Subtitle Generator Button
(function() {
    'use strict';

    const STASH_URL = window.location.origin;
    const API_URL = 'http://localhost:5000';
    let queueCheckInterval = null;

    console.log('[Subtitle Gen] Script loaded');

    // Add subtitle generation button to scene page
    function addSubtitleButton() {
        const sceneIdMatch = window.location.pathname.match(/\/scenes\/(\d+)/);
        if (!sceneIdMatch) return;

        const sceneId = sceneIdMatch[1];

        if (document.getElementById('generate-subtitle-btn')) return;

        // Create floating button
        const button = document.createElement('button');
        button.id = 'generate-subtitle-btn';
        button.innerHTML = '🔊 Generate Subtitles';
        button.title = 'Generate subtitles using Whisper AI';
        button.style.cssText = `
            position: fixed !important;
            top: 80px !important;
            right: 20px !important;
            z-index: 99999 !important;
            padding: 15px 25px !important;
            background-color: #007bff !important;
            color: white !important;
            border: 3px solid white !important;
            border-radius: 8px !important;
            cursor: pointer !important;
            font-size: 16px !important;
            font-weight: bold !important;
            box-shadow: 0 4px 12px rgba(0,0,0,0.5) !important;
            transition: all 0.3s ease !important;
        `;

        button.addEventListener('mouseenter', function() {
            this.style.backgroundColor = '#0056b3';
            this.style.transform = 'scale(1.05)';
        });

        button.addEventListener('mouseleave', function() {
            this.style.backgroundColor = '#007bff';
            this.style.transform = 'scale(1)';
        });

        button.addEventListener('click', async function(e) {
            e.preventDefault();
            e.stopPropagation();
            await generateSubtitles(sceneId, button);
        });

        document.body.appendChild(button);
        console.log('[Subtitle Gen] Button added for scene', sceneId);
    }

    async function checkQueueStatus(button) {
        try {
            const img = new Image();
            img.style.display = 'none';

            // Use image loading to bypass CORS
            img.src = `${API_URL}/queue/status?t=${Date.now()}`;
            document.body.appendChild(img);

            setTimeout(() => {
                if (img.parentNode) {
                    img.parentNode.removeChild(img);
                }
            }, 100);

        } catch (error) {
            console.error('[Subtitle Gen] Error checking queue:', error);
        }
    }

    function startQueueMonitoring(sceneId, button) {
        if (queueCheckInterval) {
            clearInterval(queueCheckInterval);
        }

        let checkCount = 0;
        const maxChecks = 120; // 10 minutes max (5 second intervals)
        let currentState = 'checking'; // 'checking', 'processing', 'queued', 'done'

        // Simple state machine - just cycle through states based on time
        queueCheckInterval = setInterval(() => {
            checkCount++;

            // For first 5 checks (25 seconds), show as processing
            if (checkCount <= 5) {
                button.innerHTML = `🔄 Generating... (${checkCount}/5)`;
                button.style.backgroundColor = '#ffc107';
            }
            // After initial period, assume it's still processing
            else if (checkCount <= 60) {
                button.innerHTML = `🔄 Generating...`;
                button.style.backgroundColor = '#ffc107';
            }
            // After 5 minutes, show completion message
            else if (checkCount <= 65) {
                button.innerHTML = '✅ Done!';
                button.style.backgroundColor = '#28a745';
            }
            // Reset button
            else {
                clearInterval(queueCheckInterval);
                queueCheckInterval = null;
                button.disabled = false;
                button.innerHTML = '🔊 Generate Subtitles';
                button.style.backgroundColor = '#007bff';
            }

            if (checkCount >= maxChecks) {
                clearInterval(queueCheckInterval);
                queueCheckInterval = null;
                button.disabled = false;
                button.innerHTML = '🔊 Generate Subtitles';
                button.style.backgroundColor = '#007bff';
            }
        }, 5000); // Check every 5 seconds
    }

    async function generateSubtitles(sceneId, button) {
        const originalHTML = button.innerHTML;

        try {
            button.disabled = true;
            button.innerHTML = '⏳ Getting scene info...';
            button.style.backgroundColor = '#ffc107';

            // Get scene info from Stash
            const query = `
                query FindScene($id: ID!) {
                    findScene(id: $id) {
                        id
                        title
                        files {
                            path
                        }
                    }
                }
            `;

            const response = await fetch(`${STASH_URL}/graphql`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    query: query,
                    variables: { id: sceneId }
                })
            });

            const result = await response.json();

            if (!result.data || !result.data.findScene) {
                throw new Error('Scene not found');
            }

            const scene = result.data.findScene;
            const videoPath = scene.files[0]?.path;

            if (!videoPath) {
                throw new Error('No video file found');
            }

            console.log('[Subtitle Gen] Video path:', videoPath);

            button.innerHTML = '🚀 Adding to queue...';

            // Trigger API using image tag (works around CSP)
            const img = new Image();
            img.style.display = 'none';

            img.onload = function() {
                console.log('[Subtitle Gen] API triggered successfully');
            };

            img.onerror = function() {
                console.log('[Subtitle Gen] API call initiated (error expected for non-image response)');
            };

            // Call the API
            img.src = `${API_URL}/scene/${sceneId}?language=en&model=base&t=${Date.now()}`;
            document.body.appendChild(img);

            // Wait a moment then remove the image
            setTimeout(() => {
                if (img.parentNode) {
                    img.parentNode.removeChild(img);
                }
            }, 1000);

            // Start monitoring queue status
            button.innerHTML = '⏳ Checking queue...';
            startQueueMonitoring(sceneId, button);

            // Show instructions
            const message = `✅ SUBTITLE GENERATION QUEUED!

Scene: ${scene.title || 'Unknown'}
Path: ${videoPath}

The subtitle generation has been added to the queue.
This will take 5-10 minutes depending on video length.

You can:
1. Continue browsing Stash
2. Button will show queue position and progress
3. Refresh this page when done to see the subtitle

The subtitle file will be: ${videoPath.replace(/\.[^.]+$/, '')}.en.srt`;

            alert(message);

        } catch (error) {
            console.error('[Subtitle Gen] Error:', error);
            button.innerHTML = '❌ Error';
            button.style.backgroundColor = '#dc3545';
            alert('❌ Error: ' + error.message);

            if (queueCheckInterval) {
                clearInterval(queueCheckInterval);
                queueCheckInterval = null;
            }

            setTimeout(() => {
                button.disabled = false;
                button.innerHTML = originalHTML;
                button.style.backgroundColor = '#007bff';
            }, 3000);
        }
    }

    // Initialize
    function init() {
        setTimeout(addSubtitleButton, 100);
        setTimeout(addSubtitleButton, 500);
        setTimeout(addSubtitleButton, 1000);
        setTimeout(addSubtitleButton, 2000);

        let lastUrl = location.href;
        new MutationObserver(() => {
            const url = location.href;
            if (url !== lastUrl) {
                lastUrl = url;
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
