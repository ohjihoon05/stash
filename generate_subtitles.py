#!/usr/bin/env python3
"""
Stash 비디오 자막 자동 생성 스크립트
Whisper를 사용해서 음성을 인식하고 SRT 자막 파일 생성
"""

import os
import sys
import subprocess
from pathlib import Path

# Add FFmpeg to PATH
ffmpeg_path = r'C:\Users\ohjh\AppData\Local\Microsoft\WinGet\Links'
if ffmpeg_path not in os.environ['PATH']:
    os.environ['PATH'] = ffmpeg_path + os.pathsep + os.environ['PATH']

def check_requirements():
    """필수 패키지 확인"""
    try:
        import whisper
        print("[OK] Whisper installed")
    except ImportError:
        print("[ERROR] Whisper not installed")
        print("\nInstall command:")
        print("pip install openai-whisper")
        sys.exit(1)

    # ffmpeg 확인 (건너뜀 - Whisper가 자동으로 처리)
    # try:
    #     subprocess.run(["ffmpeg", "-version"], capture_output=True, check=True)
    #     print("[OK] FFmpeg installed")
    # except (subprocess.CalledProcessError, FileNotFoundError):
    #     print("[WARNING] FFmpeg not found in PATH, but Whisper will try to find it")
    pass

def generate_subtitles(video_path, language="en", model_size="base"):
    """
    비디오에서 자막 생성

    Args:
        video_path: 비디오 파일 경로
        language: 음성 언어 (en, ko, ja, zh 등)
        model_size: Whisper 모델 크기 (tiny, base, small, medium, large)
                   - tiny: 가장 빠름, 정확도 낮음
                   - base: 빠름, 적당한 정확도 (기본값)
                   - small: 보통 속도, 좋은 정확도
                   - medium: 느림, 매우 좋은 정확도
                   - large: 가장 느림, 최고 정확도
    """
    import whisper

    video_path = Path(video_path)

    if not video_path.exists():
        print(f"[ERROR] File not found: {video_path}")
        return None

    # 출력 파일명 생성
    srt_path = video_path.with_suffix(f'.{language}.srt')

    if srt_path.exists():
        response = input(f"[WARNING] Subtitle file already exists: {srt_path.name}\nOverwrite? (y/N): ")
        if response.lower() != 'y':
            print("Cancelled.")
            return None

    print(f"\n[VIDEO] {video_path.name}")
    print(f"[LANGUAGE] {language}")
    print(f"[MODEL] {model_size}")
    print(f"[OUTPUT] {srt_path.name}\n")

    # Whisper 모델 로드
    print(f"Loading model... (first run will download model)")
    model = whisper.load_model(model_size)

    # 음성 인식 실행
    print("Transcribing audio... (this may take a while)")
    result = model.transcribe(
        str(video_path),
        language=language,
        verbose=False  # Disable verbose to avoid Unicode errors
    )

    # SRT 파일 생성
    print(f"\nGenerating subtitle file: {srt_path.name}")
    write_srt(result["segments"], srt_path)

    print(f"\n[DONE] {srt_path}")
    return srt_path

def write_srt(segments, output_path):
    """SRT 포맷으로 자막 저장"""
    with open(output_path, 'w', encoding='utf-8') as f:
        for i, segment in enumerate(segments, start=1):
            # SRT 포맷:
            # 1
            # 00:00:00,000 --> 00:00:02,000
            # 자막 텍스트

            start = format_timestamp(segment['start'])
            end = format_timestamp(segment['end'])
            text = segment['text'].strip()

            f.write(f"{i}\n")
            f.write(f"{start} --> {end}\n")
            f.write(f"{text}\n\n")

def format_timestamp(seconds):
    """초를 SRT 타임스탬프 포맷으로 변환 (HH:MM:SS,mmm)"""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int((seconds % 1) * 1000)

    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"

def batch_generate(directory, language="en", model_size="base", extensions=['.mp4', '.mkv', '.avi']):
    """폴더의 모든 비디오에 대해 자막 생성"""
    directory = Path(directory)

    # 비디오 파일 찾기
    video_files = []
    for ext in extensions:
        video_files.extend(directory.rglob(f'*{ext}'))

    if not video_files:
        print(f"[ERROR] No video files found in: {directory}")
        return

    print(f"\n[FOUND] {len(video_files)} video files")

    # 이미 자막이 있는 파일 필터링
    files_to_process = []
    for video in video_files:
        srt_path = video.with_suffix(f'.{language}.srt')
        if not srt_path.exists():
            files_to_process.append(video)
        else:
            print(f"[SKIP] Already has subtitles: {video.name}")

    if not files_to_process:
        print("\n[INFO] All files already have subtitles")
        return

    print(f"\n[TODO] {len(files_to_process)} files to process\n")

    for i, video_path in enumerate(files_to_process, 1):
        print(f"\n{'='*60}")
        print(f"Progress: {i}/{len(files_to_process)}")
        print(f"{'='*60}")

        try:
            generate_subtitles(video_path, language, model_size)
        except Exception as e:
            print(f"[ERROR] Failed: {e}")
            continue

    print(f"\n[COMPLETE] Processed {len(files_to_process)} files")

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="비디오에서 자막 자동 생성 (Whisper)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
사용 예시:
  # 단일 파일
  python generate_subtitles.py video.mp4

  # 언어 지정 (한국어)
  python generate_subtitles.py video.mp4 --language ko

  # 더 정확한 모델 사용
  python generate_subtitles.py video.mp4 --model medium

  # 폴더 전체 처리
  python generate_subtitles.py /data --batch

모델 크기:
  tiny   - 가장 빠름 (1GB VRAM)
  base   - 빠름, 권장 (1GB VRAM)
  small  - 보통 (2GB VRAM)
  medium - 느림, 높은 정확도 (5GB VRAM)
  large  - 가장 느림, 최고 정확도 (10GB VRAM)
        """
    )

    parser.add_argument('path', help='비디오 파일 또는 폴더 경로')
    parser.add_argument('--language', '-l', default='en',
                       help='음성 언어 (en, ko, ja, zh 등, 기본값: en)')
    parser.add_argument('--model', '-m', default='base',
                       choices=['tiny', 'base', 'small', 'medium', 'large'],
                       help='Whisper 모델 크기 (기본값: base)')
    parser.add_argument('--batch', '-b', action='store_true',
                       help='폴더의 모든 비디오 처리')

    args = parser.parse_args()

    # 필수 패키지 확인
    check_requirements()

    path = Path(args.path)

    if args.batch or path.is_dir():
        # 배치 처리
        batch_generate(path, args.language, args.model)
    else:
        # 단일 파일 처리
        generate_subtitles(path, args.language, args.model)
