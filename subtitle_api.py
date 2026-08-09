#!/usr/bin/env python3
"""
Subtitle Generation API Server for Stash
Provides REST API to generate subtitles using Whisper
"""

import os
import sys

# When launched without a console (pythonw / scheduled task) stdout/stderr are None,
# which crashes whisper's tqdm progress bars ("'NoneType' object has no attribute 'write'").
if sys.stdout is None:
    sys.stdout = open(os.devnull, 'w')
if sys.stderr is None:
    sys.stderr = open(os.devnull, 'w')
os.environ.setdefault('TQDM_DISABLE', '1')

from flask import Flask, request, jsonify
from flask_cors import CORS
import whisper
import requests
from pathlib import Path
import logging
import re
import threading
from queue import Queue
from dataclasses import dataclass
from typing import Optional
import time

BASE_DIR = Path(__file__).resolve().parent

def load_dotenv(path):
    """Minimal .env loader (no external dependency). Existing env vars win."""
    try:
        for line in Path(path).read_text(encoding='utf-8').splitlines():
            line = line.strip()
            if not line or line.startswith('#') or '=' not in line:
                continue
            key, value = line.split('=', 1)
            os.environ.setdefault(key.strip(), value.strip())
    except FileNotFoundError:
        pass

load_dotenv(BASE_DIR / '.env')

STASH_URL = os.environ.get('STASH_URL', 'http://localhost:9090')
FFMPEG_PATH = os.environ.get('FFMPEG_PATH', r'C:\Users\ohjh\AppData\Local\Microsoft\WinGet\Links')
DATA_PATH_CONTAINER = os.environ.get('DATA_PATH_CONTAINER', '/data/')
DATA_PATH_HOST = os.environ.get('DATA_PATH_HOST', 'D:/Util/')
API_PORT = int(os.environ.get('SUBTITLE_API_PORT', '5000'))
DEFAULT_LANGUAGE = os.environ.get('DEFAULT_LANGUAGE', 'en')
DEFAULT_MODEL = os.environ.get('WHISPER_MODEL', 'base')

ALLOWED_MODELS = {'tiny', 'base', 'small', 'medium', 'large'}
LANGUAGE_RE = re.compile(r'^[A-Za-z]{2,5}$')

# Add FFmpeg to PATH
if FFMPEG_PATH not in os.environ['PATH']:
    os.environ['PATH'] = FFMPEG_PATH + os.pathsep + os.environ['PATH']

app = Flask(__name__)
# Single source of CORS headers — adding them again in after_request duplicates
# Access-Control-Allow-Origin and makes browsers reject the response.
CORS(app, resources={r"/*": {
    "origins": [STASH_URL, "http://localhost:9090", "http://127.0.0.1:9090"],
    "methods": ["GET", "POST", "OPTIONS"],
}})

# Configure logging with file output
from logging.handlers import RotatingFileHandler

# Create logs directory (absolute — scheduled tasks start in C:\Windows\System32)
os.makedirs(BASE_DIR / 'logs', exist_ok=True)

# Configure logger
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

# File handler with rotation
file_handler = RotatingFileHandler(
    BASE_DIR / 'logs' / 'subtitle_api.log',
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

# Whisper model cache
MODEL_CACHE = {}

# Queue system with progress tracking
@dataclass
class SubtitleJob:
    scene_id: str
    video_path: str
    language: str
    model_size: str
    timestamp: float

class SubtitleQueue:
    def __init__(self):
        self.queue = Queue()
        self.current_job: Optional[SubtitleJob] = None
        self.lock = threading.Lock()
        self.progress = 0  # 0-100
        self.status_message = ""

    def add_job(self, job: SubtitleJob):
        self.queue.put(job)
        logger.info(f"Job added to queue. Queue size: {self.queue.qsize()}")

    def update_progress(self, progress: int, message: str = ""):
        with self.lock:
            self.progress = progress
            self.status_message = message
            logger.info(f"Progress: {progress}% - {message}")

    def get_status(self):
        with self.lock:
            return {
                'is_processing': self.current_job is not None,
                'current_job': {
                    'scene_id': self.current_job.scene_id,
                    'video_path': Path(self.current_job.video_path).name
                } if self.current_job else None,
                'queue_size': self.queue.qsize(),
                'progress': self.progress,
                'status_message': self.status_message
            }

    def process_queue(self):
        while True:
            try:
                job = self.queue.get(block=True)

                with self.lock:
                    self.current_job = job

                logger.info(f"Processing job for scene {job.scene_id}. Remaining: {self.queue.qsize()}")

                try:
                    self.update_progress(0, "Starting subtitle generation...")
                    generate_subtitles_internal(
                        job.video_path,
                        job.language,
                        job.model_size,
                        subtitle_queue
                    )
                    self.update_progress(100, "Completed!")
                except Exception as e:
                    logger.error(f"Error processing job for scene {job.scene_id}: {e}", exc_info=True)
                    self.update_progress(0, f"Error: {str(e)}")
                finally:
                    with self.lock:
                        self.current_job = None
                        self.progress = 0
                        self.status_message = ""

                    self.queue.task_done()

            except Exception as e:
                logger.error(f"Queue processing error: {e}", exc_info=True)

# Initialize queue
subtitle_queue = SubtitleQueue()

# Start queue processing thread
queue_thread = threading.Thread(target=subtitle_queue.process_queue, daemon=True)
queue_thread.start()
logger.info("Queue processing thread started")

def get_model(model_size="base"):
    """Load or get cached Whisper model"""
    if model_size not in MODEL_CACHE:
        logger.info(f"Loading Whisper model: {model_size}")
        MODEL_CACHE[model_size] = whisper.load_model(model_size)
        logger.info(f"Model loaded: {model_size}")
    return MODEL_CACHE[model_size]

def format_timestamp(seconds):
    """Convert seconds to SRT timestamp format (HH:MM:SS,mmm)"""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int((seconds % 1) * 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"

def write_srt(segments, output_path):
    """Write SRT subtitle file"""
    with open(output_path, 'w', encoding='utf-8') as f:
        for i, segment in enumerate(segments, start=1):
            start = format_timestamp(segment['start'])
            end = format_timestamp(segment['end'])
            text = segment['text'].strip()

            f.write(f"{i}\n")
            f.write(f"{start} --> {end}\n")
            f.write(f"{text}\n\n")

def validate_params(model_size, language):
    """Return an error string if model/language params are invalid, else None."""
    if model_size not in ALLOWED_MODELS:
        return f"Invalid model '{model_size}'. Allowed: {sorted(ALLOWED_MODELS)}"
    if not LANGUAGE_RE.match(language):
        return f"Invalid language '{language}'. Expected a 2-5 letter code like 'en' or 'ko'."
    return None

def is_allowed_media_path(path):
    """Only allow files under the media library root (DATA_PATH_HOST)."""
    try:
        media_root = Path(DATA_PATH_HOST).resolve()
        return Path(path).resolve().is_relative_to(media_root)
    except (OSError, ValueError):
        return False

def trigger_stash_scan(stash_url=None):
    """Trigger Stash metadata scan"""
    try:
        if stash_url is None:
            stash_url = STASH_URL
        query = """
        mutation {
          metadataScan(input: { rescan: false })
        }
        """

        response = requests.post(
            f'{stash_url}/graphql',
            json={'query': query},
            headers={'Content-Type': 'application/json'},
            timeout=10
        )

        if response.ok:
            logger.info("Stash scan triggered successfully")
            return True
        else:
            logger.warning(f"Failed to trigger scan: {response.status_code}")
            return False

    except Exception as e:
        logger.error(f"Error triggering scan: {e}")
        return False

@app.before_request
def log_request():
    logger.info(f"{request.method} {request.path} - Origin: {request.headers.get('Origin', 'N/A')}")

@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint"""
    logger.debug("Health check requested")
    return jsonify({
        'status': 'ok',
        'service': 'Subtitle Generation API',
        'version': '1.0.0'
    })

@app.route('/queue/status', methods=['GET'])
def queue_status():
    """Get current queue status"""
    # JSONP support removed: reflecting the callback param was an XSS vector,
    # and the UI now uses fetch() with CORS + plugin CSP connect-src.
    return jsonify(subtitle_queue.get_status())

@app.route('/progress', methods=['GET'])
def progress_page():
    """Progress monitoring web page"""
    html = """
<!DOCTYPE html>
<html lang="ko">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Subtitle Generation Progress</title>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 20px;
        }
        .container {
            background: white;
            border-radius: 20px;
            padding: 40px;
            box-shadow: 0 20px 60px rgba(0,0,0,0.3);
            max-width: 600px;
            width: 100%;
        }
        h1 {
            color: #333;
            margin-bottom: 10px;
            font-size: 28px;
        }
        .subtitle {
            color: #666;
            margin-bottom: 30px;
            font-size: 14px;
        }
        .status-card {
            background: #f8f9fa;
            border-radius: 12px;
            padding: 20px;
            margin-bottom: 20px;
        }
        .status-row {
            display: flex;
            justify-content: space-between;
            margin-bottom: 12px;
            font-size: 14px;
        }
        .status-label {
            color: #666;
            font-weight: 500;
        }
        .status-value {
            color: #333;
            font-weight: 600;
        }
        .status-value.processing {
            color: #667eea;
        }
        .status-value.idle {
            color: #51cf66;
        }
        .progress-container {
            margin: 30px 0;
        }
        .progress-header {
            display: flex;
            justify-content: space-between;
            margin-bottom: 10px;
        }
        .progress-label {
            font-weight: 600;
            color: #333;
        }
        .progress-percent {
            font-weight: 700;
            color: #667eea;
            font-size: 18px;
        }
        .progress-bar-bg {
            background: #e9ecef;
            border-radius: 10px;
            height: 24px;
            overflow: hidden;
            box-shadow: inset 0 2px 4px rgba(0,0,0,0.1);
        }
        .progress-bar {
            background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
            height: 100%;
            border-radius: 10px;
            transition: width 0.3s ease;
            display: flex;
            align-items: center;
            justify-content: flex-end;
            padding-right: 10px;
            color: white;
            font-size: 12px;
            font-weight: 600;
        }
        .status-message {
            margin-top: 15px;
            padding: 15px;
            background: #e7f5ff;
            border-left: 4px solid #667eea;
            border-radius: 8px;
            color: #333;
            font-size: 14px;
        }
        .queue-info {
            display: flex;
            gap: 15px;
            margin-top: 20px;
        }
        .queue-badge {
            flex: 1;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 15px;
            border-radius: 12px;
            text-align: center;
        }
        .queue-number {
            font-size: 32px;
            font-weight: 700;
            margin-bottom: 5px;
        }
        .queue-label {
            font-size: 12px;
            opacity: 0.9;
        }
        .spinner {
            display: inline-block;
            width: 16px;
            height: 16px;
            border: 3px solid rgba(102, 126, 234, 0.3);
            border-radius: 50%;
            border-top-color: #667eea;
            animation: spin 1s ease-in-out infinite;
        }
        @keyframes spin {
            to { transform: rotate(360deg); }
        }
        .footer {
            margin-top: 30px;
            text-align: center;
            color: #999;
            font-size: 12px;
        }
        .refresh-hint {
            display: inline-block;
            margin-top: 10px;
            padding: 8px 16px;
            background: #f8f9fa;
            border-radius: 20px;
            color: #666;
            font-size: 12px;
        }
    </style>
</head>
<body>
    <div class="container">
        <h1>🎬 Subtitle Generation</h1>
        <p class="subtitle">Real-time progress monitoring</p>

        <div class="status-card">
            <div class="status-row">
                <span class="status-label">Status:</span>
                <span class="status-value" id="status">Checking...</span>
            </div>
            <div class="status-row" id="current-job-row" style="display:none;">
                <span class="status-label">Current Job:</span>
                <span class="status-value" id="current-job"></span>
            </div>
        </div>

        <div class="progress-container">
            <div class="progress-header">
                <span class="progress-label">Progress</span>
                <span class="progress-percent" id="progress-percent">0%</span>
            </div>
            <div class="progress-bar-bg">
                <div class="progress-bar" id="progress-bar" style="width: 0%"></div>
            </div>
            <div class="status-message" id="status-message" style="display:none;"></div>
        </div>

        <div class="queue-info">
            <div class="queue-badge">
                <div class="queue-number" id="queue-size">0</div>
                <div class="queue-label">In Queue</div>
            </div>
            <div class="queue-badge" style="background: linear-gradient(135deg, #51cf66 0%, #37b24d 100%);">
                <div class="queue-number" id="auto-refresh">✓</div>
                <div class="queue-label">Auto-refresh 2s</div>
            </div>
        </div>

        <div class="footer">
            Subtitle Generation API v1.0.0
            <div class="refresh-hint">Page updates every 2 seconds</div>
        </div>
    </div>

    <script>
        async function updateStatus() {
            try {
                const response = await fetch('/queue/status');
                const data = await response.json();

                // Update status
                const statusEl = document.getElementById('status');
                if (data.is_processing) {
                    statusEl.textContent = 'Processing';
                    statusEl.className = 'status-value processing';
                } else {
                    statusEl.textContent = 'Idle';
                    statusEl.className = 'status-value idle';
                }

                // Update current job
                const jobRow = document.getElementById('current-job-row');
                const jobEl = document.getElementById('current-job');
                if (data.current_job) {
                    jobRow.style.display = 'flex';
                    jobEl.textContent = `Scene ${data.current_job.scene_id} - ${data.current_job.video_path}`;
                } else {
                    jobRow.style.display = 'none';
                }

                // Update progress
                const progress = data.progress || 0;
                document.getElementById('progress-percent').textContent = progress + '%';
                document.getElementById('progress-bar').style.width = progress + '%';

                // Update status message
                const messageEl = document.getElementById('status-message');
                if (data.status_message) {
                    messageEl.textContent = data.status_message;
                    messageEl.style.display = 'block';
                } else {
                    messageEl.style.display = 'none';
                }

                // Update queue size
                document.getElementById('queue-size').textContent = data.queue_size || 0;

            } catch (error) {
                console.error('Error fetching status:', error);
                document.getElementById('status').textContent = 'Error';
                document.getElementById('status').className = 'status-value';
            }
        }

        // Update immediately and then every 2 seconds
        updateStatus();
        setInterval(updateStatus, 2000);
    </script>
</body>
</html>
    """
    return html

@app.route('/generate', methods=['POST'])
def generate_subtitles():
    """
    Generate subtitles for a video file

    Request body:
    {
        "video_path": "/path/to/video.mp4",
        "language": "en",  // optional, default: en
        "model": "base"    // optional, default: base
    }
    """
    try:
        data = request.json

        if not data or 'video_path' not in data:
            return jsonify({
                'success': False,
                'error': 'video_path is required'
            }), 400

        video_path = Path(data['video_path'])
        language = data.get('language', DEFAULT_LANGUAGE)
        model_size = data.get('model', DEFAULT_MODEL)

        param_error = validate_params(model_size, language)
        if param_error:
            return jsonify({'success': False, 'error': param_error}), 400

        # Refuse paths outside the media library (this endpoint would otherwise
        # read any file on disk and write a .srt next to it)
        if not is_allowed_media_path(video_path):
            return jsonify({
                'success': False,
                'error': f'video_path must be under the media library root ({DATA_PATH_HOST})'
            }), 400

        # Validate video file exists
        if not video_path.exists():
            return jsonify({
                'success': False,
                'error': f'Video file not found: {video_path}'
            }), 404

        # Generate output SRT path
        srt_path = video_path.with_suffix(f'.{language}.srt')

        # Check if subtitle already exists
        if srt_path.exists():
            logger.info(f"Subtitle already exists: {srt_path.name}")

            # Trigger scan anyway
            trigger_stash_scan()

            return jsonify({
                'success': True,
                'message': 'Subtitle already exists',
                'subtitle_path': str(srt_path),
                'already_exists': True
            })

        logger.info(f"Generating subtitles for: {video_path.name}")

        # Load Whisper model
        model = get_model(model_size)

        # Transcribe audio
        logger.info("Transcribing audio...")
        result = model.transcribe(
            str(video_path),
            language=language,
            verbose=False
        )

        # Write SRT file
        logger.info(f"Writing subtitle file: {srt_path.name}")
        write_srt(result["segments"], srt_path)

        logger.info(f"Subtitle generated: {srt_path}")

        # Trigger Stash scan
        trigger_stash_scan()

        return jsonify({
            'success': True,
            'message': 'Subtitle generated successfully',
            'subtitle_path': str(srt_path),
            'language': language,
            'segments_count': len(result["segments"])
        })

    except Exception as e:
        logger.error(f"Error generating subtitles: {e}", exc_info=True)
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

@app.route('/scene/<scene_id>', methods=['GET', 'POST'])
def generate_for_scene(scene_id):
    """
    Generate subtitles for a Stash scene

    Request body (POST) or query params (GET):
    {
        "language": "en",  // optional
        "model": "base"    // optional
    }
    """
    try:
        # Support both POST JSON and GET query parameters
        if request.method == 'POST':
            data = request.json or {}
        else:
            data = request.args.to_dict()

        language = data.get('language', DEFAULT_LANGUAGE)
        model_size = data.get('model', DEFAULT_MODEL)
        # Always talk to our own Stash instance — accepting a stash_url from the
        # request would let callers make this server POST to arbitrary URLs (SSRF).
        stash_url = STASH_URL

        param_error = validate_params(model_size, language)
        if param_error:
            return jsonify({'success': False, 'error': param_error}), 400

        # Get scene info from Stash
        query = """
        query FindScene($id: ID!) {
          findScene(id: $id) {
            id
            title
            files {
              path
            }
          }
        }
        """

        response = requests.post(
            f'{stash_url}/graphql',
            json={'query': query, 'variables': {'id': scene_id}},
            headers={'Content-Type': 'application/json'},
            timeout=10
        )

        if not response.ok:
            return jsonify({
                'success': False,
                'error': f'Failed to get scene info: {response.status_code}'
            }), 500

        scene_data = response.json().get('data', {}).get('findScene')

        if not scene_data:
            return jsonify({
                'success': False,
                'error': f'Scene not found: {scene_id}'
            }), 404

        files = scene_data.get('files', [])
        if not files:
            return jsonify({
                'success': False,
                'error': 'No video files found for this scene'
            }), 404

        # Get primary video file
        video_path = files[0].get('path')

        if not video_path:
            return jsonify({
                'success': False,
                'error': 'No video path found'
            }), 404

        # Convert Docker container path to Windows host path
        # Stash returns /data/... but we need D:/Util/...
        container_prefix = DATA_PATH_CONTAINER
        if video_path.startswith(container_prefix):
            video_path = video_path.replace(container_prefix, DATA_PATH_HOST, 1)
        elif video_path.startswith(container_prefix.replace('/', '\\')):
            video_path = video_path.replace(container_prefix.replace('/', '\\'), DATA_PATH_HOST, 1)

        if not is_allowed_media_path(video_path):
            return jsonify({
                'success': False,
                'error': f'Resolved path is outside the media library root ({DATA_PATH_HOST})'
            }), 400

        scene_title = scene_data.get('title', 'Unknown')
        logger.info(f"========================================")
        logger.info(f"Scene ID: {scene_id}")
        logger.info(f"Title: {scene_title}")
        logger.info(f"Original path: {files[0].get('path')}")
        logger.info(f"Converted path: {video_path}")
        logger.info(f"========================================")

        # Check if subtitle already exists
        video_path_obj = Path(video_path)
        srt_path = video_path_obj.with_suffix(f'.{language}.srt')

        if srt_path.exists():
            logger.info(f"Subtitle already exists: {srt_path.name}")
            trigger_stash_scan()
            return jsonify({
                'success': True,
                'message': 'Subtitle already exists',
                'subtitle_path': str(srt_path),
                'already_exists': True
            })

        # Add to queue
        job = SubtitleJob(
            scene_id=scene_id,
            video_path=video_path,
            language=language,
            model_size=model_size,
            timestamp=time.time()
        )
        subtitle_queue.add_job(job)

        status = subtitle_queue.get_status()

        return jsonify({
            'success': True,
            'message': 'Job added to queue',
            'queued': True,
            'queue_position': status['queue_size'],
            'is_processing': status['is_processing']
        })

    except Exception as e:
        logger.error(f"Error processing scene: {e}", exc_info=True)
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

def generate_subtitles_internal(video_path, language, model_size, queue=None):
    """Internal function to generate subtitles with progress tracking"""
    video_path = Path(video_path)

    if not video_path.exists():
        logger.error(f"Video file not found: {video_path}")
        raise FileNotFoundError(f"Video file not found: {video_path}")

    srt_path = video_path.with_suffix(f'.{language}.srt')

    if srt_path.exists():
        logger.info(f"Subtitle already exists: {srt_path.name}")
        if queue:
            queue.update_progress(100, "Subtitle already exists")
        trigger_stash_scan()
        return  # Already exists, nothing to do

    logger.info(f"Generating subtitles for: {video_path.name}")

    if queue:
        queue.update_progress(10, "Loading Whisper model...")
    model = get_model(model_size)

    if queue:
        queue.update_progress(20, "Transcribing audio... (this may take 5-10 minutes)")
    logger.info("Transcribing audio...")
    result = model.transcribe(
        str(video_path),
        language=language,
        verbose=False
    )

    if queue:
        queue.update_progress(90, "Writing subtitle file...")
    logger.info(f"Writing subtitle file: {srt_path.name}")
    write_srt(result["segments"], srt_path)

    logger.info(f"Subtitle generated: {srt_path}")

    if queue:
        queue.update_progress(95, "Triggering Stash scan...")
    trigger_stash_scan()

    logger.info(f"Subtitle generation completed successfully for {video_path.name}")

if __name__ == '__main__':
    # Preload default model on startup
    logger.info(f"Preloading Whisper {DEFAULT_MODEL} model...")
    try:
        get_model(DEFAULT_MODEL)
        logger.info("Model preloaded successfully")
    except Exception as e:
        logger.error(f"Failed to preload model: {e}", exc_info=True)

    # Start server. Bind to loopback only: the UI calls this API from the
    # browser on this machine, and the endpoints are unauthenticated.
    logger.info("Starting Subtitle Generation API Server...")
    logger.info(f"Server running on http://localhost:{API_PORT}")
    app.run(host='127.0.0.1', port=API_PORT, debug=False)
