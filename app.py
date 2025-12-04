#!/usr/bin/env python3
"""
YouTube Subtitle Downloader Web App
Downloads YouTube subtitles or transcribes audio if subtitles unavailable
"""

import os
import re
import sys
import io
import json
import tempfile
import shutil
import threading
from pathlib import Path
from flask import Flask, render_template, request, jsonify, send_file, session, Response, stream_with_context
import yt_dlp
import whisper
import uuid
from contextlib import redirect_stdout, redirect_stderr

app = Flask(__name__)
app.secret_key = os.urandom(24)

# Global Whisper model (loaded once)
whisper_model = None

# Store progress for each job
progress_store = {}


def get_whisper_model(model_size="base"):
    """Load Whisper model (cached globally)"""
    global whisper_model
    if whisper_model is None:
        whisper_model = whisper.load_model(model_size)
    return whisper_model


def try_download_youtube_subtitles(url, output_dir):
    """
    Try to download subtitles directly from YouTube
    
    Returns:
        Path to SRT file if successful, None otherwise
    """
    try:
        ydl_opts = {
            'writesubtitles': True,
            'writeautomaticsub': True,  # Also try auto-generated subtitles
            'subtitleslangs': ['en', 'en-US', 'en-GB'],  # Prefer English
            'subtitlesformat': 'srt',
            'skip_download': True,  # Only download subtitles, not video
            'outtmpl': os.path.join(output_dir, '%(title)s.%(ext)s'),
            'quiet': True,
        }
        
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            video_id = info.get('id')
            title = info.get('title', 'video')
            
            # Check if subtitles are available
            subtitles = info.get('subtitles', {})
            auto_subs = info.get('automatic_captions', {})
            
            if not subtitles and not auto_subs:
                return None
            
            # Download subtitles
            ydl.download([url])
            
            # Find the downloaded subtitle file (yt-dlp may name them with language codes)
            # Look for .srt files first
            subtitle_files = list(Path(output_dir).glob("*.srt"))
            if subtitle_files:
                return subtitle_files[0]
            
            # Also check for vtt and convert if needed
            vtt_files = list(Path(output_dir).glob("*.vtt"))
            if vtt_files:
                # Convert VTT to SRT (simple conversion)
                vtt_path = vtt_files[0]
                srt_path = vtt_path.with_suffix('.srt')
                convert_vtt_to_srt(vtt_path, srt_path)
                return srt_path
            
            return None
            
    except Exception as e:
        print(f"Error downloading YouTube subtitles: {e}")
        return None


def convert_vtt_to_srt(vtt_path, srt_path):
    """Convert VTT subtitle file to SRT format"""
    with open(vtt_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Remove WEBVTT header and any metadata
    content = re.sub(r'^WEBVTT.*?\n\n', '', content, flags=re.MULTILINE)
    
    lines = content.split('\n')
    srt_lines = []
    subtitle_num = 1
    i = 0
    
    while i < len(lines):
        line = lines[i].strip()
        
        # Skip empty lines and note/cue settings
        if not line or line.startswith('NOTE') or line.startswith('STYLE'):
            i += 1
            continue
        
        # Check if this is a timestamp line
        if '-->' in line:
            # Remove cue settings (e.g., "00:00:00.000 --> 00:00:05.000 align:start position:0%")
            timestamp = re.sub(r'<[^>]+>', '', line).strip()
            # Convert timestamp format (VTT uses . for milliseconds, SRT uses ,)
            timestamp = timestamp.replace('.', ',')
            srt_lines.append(f"{subtitle_num}\n{timestamp}\n")
            subtitle_num += 1
            i += 1
            
            # Collect text until next timestamp or empty line
            text_lines = []
            while i < len(lines):
                text = lines[i].strip()
                if not text or '-->' in text:
                    break
                # Remove HTML tags and cue settings
                text = re.sub(r'<[^>]+>', '', text)
                if text:
                    text_lines.append(text)
                i += 1
            
            if text_lines:
                srt_lines.append(' '.join(text_lines) + '\n\n')
        else:
            i += 1
    
    with open(srt_path, 'w', encoding='utf-8') as f:
        f.writelines(srt_lines)


def download_and_transcribe(url, output_dir, model_size="base", job_id=None):
    """
    Download YouTube video as MP3 and transcribe it
    
    Args:
        url: YouTube URL
        output_dir: Output directory
        model_size: Whisper model size
        job_id: Job ID for progress tracking
    
    Returns:
        Path to SRT file
    """
    if job_id:
        progress_store[job_id] = {'stage': 'downloading', 'progress': 0, 'message': 'Downloading audio...'}
    
    # Step 1: Download as MP3
    audio_dir = Path(output_dir) / "temp_audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    
    ydl_opts = {
        'format': 'bestaudio/best',
        'postprocessors': [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'mp3',
            'preferredquality': '192',
        }],
        'outtmpl': os.path.join(str(audio_dir), '%(title)s.%(ext)s'),
        'quiet': True,
    }
    
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        ydl.download([url])
    
    # Find the downloaded audio file
    audio_files = list(audio_dir.glob("*.mp3"))
    if not audio_files:
        raise Exception("Failed to download audio file")
    
    audio_path = audio_files[0]
    
    if job_id:
        progress_store[job_id] = {'stage': 'loading_model', 'progress': 10, 'message': 'Loading Whisper model...'}
    
    # Step 2: Transcribe with progress tracking
    model = get_whisper_model(model_size)
    
    if job_id:
        progress_store[job_id] = {'stage': 'transcribing', 'progress': 20, 'message': 'Starting transcription...'}
    
    # Capture Whisper's progress output by redirecting stdout
    class ProgressCapture:
        def __init__(self, job_id, original_stdout):
            self.job_id = job_id
            self.original_stdout = original_stdout
            
        def write(self, text):
            if self.job_id and text and text.strip():
                # Parse tqdm progress bar output
                # Format: " 48%|███████████████████████████████████████▊ | 173324/361236 [00:47<00:30, 6144.63frames/s]"
                import re
                # Check for percentage in progress bar
                match = re.search(r'(\d+)%', text)
                if match:
                    percent = int(match.group(1))
                    current_progress = progress_store.get(self.job_id, {}).get('progress', 20)
                    # Update progress between 20-90% for transcription phase
                    new_progress = 20 + int(percent * 0.7)
                    if new_progress > current_progress:  # Only update if progress increased
                        progress_store[self.job_id] = {
                            'stage': 'transcribing',
                            'progress': new_progress,
                            'message': f'Transcribing: {percent}%'
                        }
                
                # Check for "Detected language" message
                if 'Detected language' in text:
                    lang_match = re.search(r'Detected language: (\w+)', text)
                    if lang_match:
                        current = progress_store.get(self.job_id, {})
                        progress_store[self.job_id] = {
                            **current,
                            'message': f'Detected language: {lang_match.group(1)}'
                        }
            
        def flush(self):
            pass
    
    # Redirect stdout to capture progress (but don't suppress it completely)
    original_stdout = sys.stdout
    progress_capture = ProgressCapture(job_id, original_stdout)
    sys.stdout = progress_capture
    
    try:
        result = model.transcribe(str(audio_path), verbose=True, fp16=False)
    finally:
        sys.stdout = original_stdout
    
    if job_id:
        progress_store[job_id] = {'stage': 'saving', 'progress': 90, 'message': 'Saving subtitles...'}
    
    # Step 3: Save as SRT and TXT
    srt_path = Path(output_dir) / f"{audio_path.stem}.srt"
    txt_path = Path(output_dir) / f"{audio_path.stem}.txt"
    save_as_srt(result, srt_path)
    save_as_txt(result, txt_path)
    
    if job_id:
        progress_store[job_id] = {'stage': 'complete', 'progress': 100, 'message': 'Complete!'}
    
    return srt_path, txt_path


def save_as_srt(result, srt_path):
    """Save Whisper transcription result as SRT file"""
    segments = result.get("segments", [])
    if not segments:
        raise Exception("No segments found in transcription")
    
    with open(srt_path, 'w', encoding='utf-8') as f:
        for i, segment in enumerate(segments, 1):
            start = format_timestamp(segment['start'])
            end = format_timestamp(segment['end'])
            text = segment['text'].strip()
            f.write(f"{i}\n{start} --> {end}\n{text}\n\n")


def save_as_txt(result, txt_path):
    """Save Whisper transcription result as plain text file"""
    text = result.get("text", "").strip()
    if not text:
        # Fallback: combine all segments if text is not available
        segments = result.get("segments", [])
        if segments:
            text = " ".join(segment.get("text", "").strip() for segment in segments)
        else:
            raise Exception("No text found in transcription")
    
    with open(txt_path, 'w', encoding='utf-8') as f:
        f.write(text)


def format_timestamp(seconds):
    """Format seconds as SRT timestamp (HH:MM:SS,mmm)"""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int((seconds % 1) * 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def convert_srt_to_txt(srt_path, txt_path):
    """Convert SRT subtitle file to plain text (extract text only)"""
    with open(srt_path, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    
    text_lines = []
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        
        # Skip subtitle number
        if line.isdigit():
            i += 1
            continue
        
        # Skip timestamp line
        if '-->' in line:
            i += 1
            # Next line(s) should be the text
            while i < len(lines):
                text = lines[i].strip()
                if not text:
                    break
                if '-->' in text or text.isdigit():
                    break
                text_lines.append(text)
                i += 1
        else:
            i += 1
    
    # Join text lines with spaces
    full_text = ' '.join(text_lines)
    
    with open(txt_path, 'w', encoding='utf-8') as f:
        f.write(full_text)


@app.route('/')
def index():
    """Main page"""
    return render_template('index.html')


@app.route('/progress/<job_id>')
def progress_stream(job_id):
    """Stream progress updates via Server-Sent Events"""
    def generate():
        while True:
            if job_id in progress_store:
                progress = progress_store[job_id]
                yield f"data: {json.dumps(progress)}\n\n"
                
                if progress.get('stage') == 'complete' or progress.get('stage') == 'error':
                    break
            else:
                yield f"data: {json.dumps({'stage': 'waiting', 'progress': 0, 'message': 'Initializing...'})}\n\n"
            
            import time
            time.sleep(0.5)  # Update every 500ms
    
    return Response(stream_with_context(generate()), mimetype='text/event-stream')


@app.route('/download_subtitles', methods=['POST'])
def download_subtitles():
    """Download subtitles from YouTube URL"""
    data = request.json
    url = data.get('url', '').strip()
    model_size = data.get('model', 'base')
    
    if not url:
        return jsonify({'error': 'URL is required'}), 400
    
    # Create job ID for progress tracking
    job_id = uuid.uuid4().hex[:8]
    progress_store[job_id] = {'stage': 'starting', 'progress': 0, 'message': 'Starting...'}
    
    # Start processing in background thread
    def process_subtitles():
        try:
            # Create temporary directory for this request
            temp_dir = Path(tempfile.gettempdir()) / f"yt_subtitles_{job_id}"
            temp_dir.mkdir(parents=True, exist_ok=True)
            
            try:
                # Step 1: Try to download YouTube subtitles
                progress_store[job_id] = {'stage': 'checking', 'progress': 5, 'message': 'Checking for YouTube subtitles...'}
                srt_path = try_download_youtube_subtitles(url, str(temp_dir))
                
                method = "youtube"
                txt_path = None
                
                if not srt_path or not srt_path.exists():
                    # Step 2: Fall back to transcription
                    method = "transcription"
                    result = download_and_transcribe(url, str(temp_dir), model_size, job_id)
                    # Handle tuple return (srt_path, txt_path)
                    if isinstance(result, tuple):
                        srt_path, txt_path = result
                    else:
                        srt_path = result
                        txt_path = None
                
                if not srt_path or not srt_path.exists():
                    progress_store[job_id] = {'stage': 'error', 'progress': 0, 'message': 'Failed to generate subtitles', 'error': 'Failed to generate subtitles'}
                    return
                
                # Get video title for filename
                try:
                    with yt_dlp.YoutubeDL({'quiet': True}) as ydl:
                        info = ydl.extract_info(url, download=False)
                        title = info.get('title', 'video')
                        # Sanitize filename
                        title = "".join(c for c in title if c.isalnum() or c in (' ', '-', '_')).strip()
                        title = title[:100]  # Limit length
                except:
                    title = "video"
                
                # Move SRT to permanent location
                final_srt_path = Path('subtitles') / f"{title}.srt"
                final_srt_path.parent.mkdir(exist_ok=True)
                shutil.copy2(srt_path, final_srt_path)
                
                # Generate TXT from SRT if not already created
                final_txt_path = None
                if txt_path and txt_path.exists():
                    final_txt_path = Path('subtitles') / f"{title}.txt"
                    shutil.copy2(txt_path, final_txt_path)
                else:
                    # Convert SRT to TXT (extract text only)
                    final_txt_path = Path('subtitles') / f"{title}.txt"
                    convert_srt_to_txt(srt_path, final_txt_path)
                
                progress_store[job_id] = {
                    'stage': 'complete',
                    'progress': 100,
                    'message': 'Complete!',
                    'method': method,
                    'srt_filename': final_srt_path.name,
                    'txt_filename': final_txt_path.name,
                    'srt_download_url': f'/download/{final_srt_path.name}',
                    'txt_download_url': f'/download/{final_txt_path.name}'
                }
                
            except Exception as e:
                progress_store[job_id] = {'stage': 'error', 'progress': 0, 'message': str(e), 'error': str(e)}
            finally:
                # Cleanup temp directory
                if temp_dir.exists():
                    shutil.rmtree(temp_dir, ignore_errors=True)
                    
        except Exception as e:
            progress_store[job_id] = {'stage': 'error', 'progress': 0, 'message': str(e), 'error': str(e)}
    
    thread = threading.Thread(target=process_subtitles)
    thread.daemon = True
    thread.start()
    
    return jsonify({'job_id': job_id})


@app.route('/download/<filename>')
def download_file(filename):
    """Download subtitle file (SRT or TXT)"""
    file_path = Path('subtitles') / filename
    if not file_path.exists():
        return jsonify({'error': 'File not found'}), 404
    
    # Determine mimetype based on extension
    if filename.endswith('.txt'):
        mimetype = 'text/plain'
    elif filename.endswith('.srt'):
        mimetype = 'text/plain'  # SRT is also plain text
    else:
        mimetype = 'text/plain'
    
    return send_file(
        file_path,
        as_attachment=True,
        download_name=filename,
        mimetype=mimetype
    )


if __name__ == '__main__':
    # Create necessary directories
    Path('subtitles').mkdir(exist_ok=True)
    
    # Use port from environment variable or default to 5001 (5000 is often used by AirPlay on macOS)
    port = int(os.environ.get('PORT', 5001))
    
    print("Starting YouTube Subtitle Downloader...")
    print(f"Open http://localhost:{port} in your browser")
    app.run(debug=True, host='0.0.0.0', port=port)

