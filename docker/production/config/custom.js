// Stash Custom JS - Video.js Integrated Subtitle Buttons
(function() {
    'use strict';

    const STASH_URL = window.location.origin;
    const API_URL = 'http://localhost:5000';

    console.log('[Subtitle Gen] Script loaded');

    function addSubtitleButtons() {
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

        // 🇰🇷 Korean Translation Button
        const krContainer = document.createElement('div');
        krContainer.id = 'vjs-korean-translate-button';
        krContainer.className = 'vjs-menu-button vjs-menu-button-popup vjs-control vjs-button';

        const krButton = document.createElement('button');
        krButton.className = 'vjs-menu-button vjs-menu-button-popup vjs-button';
        krButton.type = 'button';
        krButton.title = 'Translate subtitles to Korean';

        const krIcon = document.createElement('span');
        krIcon.className = 'vjs-icon-placeholder';
        krIcon.style.cssText = `font-family: VideoJS; font-size: 1.5em; line-height: 1.67;`;
        krIcon.textContent = '🇰🇷';

        krButton.appendChild(krIcon);
        krContainer.appendChild(krButton);
        genContainer.parentNode.insertBefore(krContainer, genContainer.nextSibling);

        krButton.addEventListener('click', async (e) => {
            e.preventDefault();
            e.stopPropagation();
            await translateToKorean(sceneId, krButton, krIcon);
        });

        console.log('[Subtitle Gen] Buttons added for scene', sceneId);
    }

    async function generateSubtitles(sceneId, button, iconSpan) {
        const originalIcon = iconSpan.textContent;

        try {
            button.disabled = true;
            iconSpan.textContent = '⏳';

            const img = new Image();
            img.style.display = 'none';
            img.src = `${API_URL}/scene/${sceneId}?language=en&model=base&t=${Date.now()}`;
            document.body.appendChild(img);

            setTimeout(() => {
                if (img.parentNode) img.parentNode.removeChild(img);
            }, 1000);

            iconSpan.textContent = '🔄';
            button.title = 'Generating...';

            alert('✅ 자막 생성 시작!\n\n5-10분 소요됩니다.\n완료 후 페이지를 새로고침하세요.');

            setTimeout(() => {
                button.disabled = false;
                iconSpan.textContent = originalIcon;
                button.title = 'Generate subtitles using Whisper AI';
            }, 3000);

        } catch (error) {
            console.error('[Subtitle Gen] Error:', error);
            iconSpan.textContent = '❌';
            alert('❌ Error: ' + error.message);

            setTimeout(() => {
                button.disabled = false;
                iconSpan.textContent = originalIcon;
            }, 3000);
        }
    }

    async function translateToKorean(sceneId, button, iconSpan) {
        const originalIcon = iconSpan.textContent;

        try {
            button.disabled = true;
            iconSpan.textContent = '⏳';

            const img = new Image();
            img.style.display = 'none';
            img.src = `${API_URL}/translate/${sceneId}?t=${Date.now()}`;
            document.body.appendChild(img);

            setTimeout(() => {
                if (img.parentNode) img.parentNode.removeChild(img);
            }, 1000);

            iconSpan.textContent = '🔄';
            button.title = 'Translating...';

            alert('✅ 한글 번역 대기열 추가!\n\nwatch_translations.py 스크립트를 실행하여 Claude Code로 번역하세요.');

            setTimeout(() => {
                button.disabled = false;
                iconSpan.textContent = originalIcon;
                button.title = 'Translate subtitles to Korean';
            }, 3000);

        } catch (error) {
            console.error('[Korean Translate] Error:', error);
            iconSpan.textContent = '❌';
            alert('❌ 번역 오류: ' + error.message);

            setTimeout(() => {
                button.disabled = false;
                iconSpan.textContent = originalIcon;
            }, 3000);
        }
    }

    function init() {
        setTimeout(addSubtitleButtons, 100);
        setTimeout(addSubtitleButtons, 500);
        setTimeout(addSubtitleButtons, 1000);
        setTimeout(addSubtitleButtons, 2000);

        let lastUrl = location.href;
        new MutationObserver(() => {
            const url = location.href;
            if (url !== lastUrl) {
                lastUrl = url;
                setTimeout(addSubtitleButtons, 500);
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
