#!/usr/bin/env python3
"""
Subtitle Generation API Server for Stash
Provides REST API to generate subtitles using Whisper
"""

from flask import Flask, request, jsonify
from flask_cors import CORS
import whisper
import requests
from pathlib import Path
import logging
import os
import threading
from queue import Queue
from dataclasses import dataclass
from typing import Optional
import time

# Add FFmpeg to PATH
ffmpeg_path = r'C:\Users\ohjh\AppData\Local\Microsoft\WinGet\Links'
if ffmpeg_path not in os.environ['PATH']:
    os.environ['PATH'] = ffmpeg_path + os.pathsep + os.environ['PATH']

app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": "*", "methods": ["GET", "POST", "OPTIONS"]}})  # Enable CORS for Stash UI

@app.after_request
def after_request(response):
    response.headers.add('Access-Control-Allow-Origin', '*')
    response.headers.add('Access-Control-Allow-Headers', 'Content-Type,Authorization')
    response.headers.add('Access-Control-Allow-Methods', 'GET,POST,OPTIONS')
    return response

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='[%(asctime)s] %(levelname)s: %(message)s'
)
logger = logging.getLogger(__name__)

# Whisper model cache
MODEL_CACHE = {}

# Queue system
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

    def add_job(self, job: SubtitleJob):
        self.queue.put(job)
        logger.info(f"Job added to queue. Queue size: {self.queue.qsize()}")

    def get_status(self):
        with self.lock:
            return {
                'is_processing': self.current_job is not None,
                'current_job': {
                    'scene_id': self.current_job.scene_id,
                    'video_path': Path(self.current_job.video_path).name
                } if self.current_job else None,
                'queue_size': self.queue.qsize()
            }

    def process_queue(self):
        while True:
            try:
                job = self.queue.get(block=True)

                with self.lock:
                    self.current_job = job

                logger.info(f"Processing job for scene {job.scene_id}. Remaining: {self.queue.qsize()}")

                try:
                    generate_subtitles_internal(
                        job.video_path,
                        job.language,
                        job.model_size
                    )
                except Exception as e:
                    logger.error(f"Error processing job for scene {job.scene_id}: {e}", exc_info=True)
                finally:
                    with self.lock:
                        self.current_job = None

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

def trigger_stash_scan(stash_url="http://localhost:9999"):
    """Trigger Stash metadata scan"""
    try:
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

@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint"""
    return jsonify({
        'status': 'ok',
        'service': 'Subtitle Generation API',
        'version': '1.0.0'
    })

@app.route('/queue/status', methods=['GET'])
def queue_status():
    """Get current queue status"""
    status = subtitle_queue.get_status()
    return jsonify(status)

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
        language = data.get('language', 'en')
        model_size = data.get('model', 'base')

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

        language = data.get('language', 'en')
        model_size = data.get('model', 'base')
        stash_url = data.get('stash_url', 'http://localhost:9999')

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
        if video_path.startswith('/data/'):
            video_path = video_path.replace('/data/', 'D:/Util/', 1)
        elif video_path.startswith('\\data\\'):
            video_path = video_path.replace('\\data\\', 'D:/Util/', 1)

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

def generate_subtitles_internal(video_path, language, model_size):
    """Internal function to generate subtitles (no return value needed for queue processing)"""
    video_path = Path(video_path)

    if not video_path.exists():
        logger.error(f"Video file not found: {video_path}")
        raise FileNotFoundError(f"Video file not found: {video_path}")

    srt_path = video_path.with_suffix(f'.{language}.srt')

    if srt_path.exists():
        logger.info(f"Subtitle already exists: {srt_path.name}")
        trigger_stash_scan()
        return  # Already exists, nothing to do

    logger.info(f"Generating subtitles for: {video_path.name}")

    model = get_model(model_size)

    logger.info("Transcribing audio...")
    result = model.transcribe(
        str(video_path),
        language=language,
        verbose=False
    )

    logger.info(f"Writing subtitle file: {srt_path.name}")
    write_srt(result["segments"], srt_path)

    logger.info(f"Subtitle generated: {srt_path}")

    trigger_stash_scan()

    logger.info(f"Subtitle generation completed successfully for {video_path.name}")

if __name__ == '__main__':
    # Preload base model on startup
    logger.info("Preloading Whisper base model...")
    try:
        get_model("base")
        logger.info("Model preloaded successfully")
    except Exception as e:
        logger.error(f"Failed to preload model: {e}")

    # Start server
    logger.info("Starting Subtitle Generation API Server...")
    logger.info("Server running on http://localhost:5000")
    app.run(host='0.0.0.0', port=5000, debug=False)
