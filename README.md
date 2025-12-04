# YouTube Subtitle Downloader & Transcriber

A Python toolkit to download YouTube subtitles or transcribe audio files. Includes a web interface for easy subtitle extraction.

## Why I Built This

I found myself constantly needing transcripts from YouTube videos—whether it was for research, studying, or creating content. While YouTube has built-in subtitles for many videos, I kept running into issues:

- Some videos had no subtitles at all
- Auto-generated subtitles weren't always available
- I wanted plain text versions for easier reading and searching
- Downloading subtitles required multiple tools and manual work

After one too many times of manually copying text from YouTube's subtitle viewer or struggling to find a simple solution, I decided to build my own tool. This project combines the best of both worlds: it first tries to grab existing YouTube subtitles (which is fast and accurate), and if those aren't available, it automatically falls back to AI transcription using Whisper.

The web interface makes it dead simple—just paste a URL and get your subtitles in both SRT (for video players) and TXT (for reading) formats. No more jumping between different tools or dealing with complex command-line arguments.

Whether you're a student, researcher, content creator, or just someone who wants to read instead of watch, this tool makes getting transcripts effortless.

## Requirements

- Python 3.8 or higher
- FFmpeg (required for audio conversion and transcription)

### Installing FFmpeg

**macOS:**
```bash
brew install ffmpeg
```

**Linux (Ubuntu/Debian):**
```bash
sudo apt-get update
sudo apt-get install ffmpeg
```

**Windows:**
Download from [FFmpeg website](https://ffmpeg.org/download.html) and add to PATH.

## Installation

1. Install Python dependencies:
```bash
pip install -r requirements.txt
```

---

## Web Application (Recommended)

The easiest way to download YouTube subtitles is through the web interface.

### Starting the Web App

```bash
python app.py
```

Then open your browser and go to: **http://localhost:5000**

### Features

- **Automatic subtitle detection**: Tries to download subtitles directly from YouTube first
- **AI transcription fallback**: If YouTube subtitles aren't available, automatically downloads the video and transcribes it using Whisper
- **SRT format**: Downloads are in standard SRT subtitle format, compatible with all video players
- **Model selection**: Choose the transcription model quality (only used if YouTube subtitles unavailable)

### How It Works

1. Enter a YouTube URL
2. The app first tries to extract existing subtitles from YouTube (manual or auto-generated)
3. If subtitles aren't available, it:
   - Downloads the video as MP3
   - Transcribes it using Whisper AI
   - Generates SRT subtitles with timestamps
4. Download the SRT file

---

## Command Line Tools

### YouTube to MP3 Downloader

### Interactive Mode (Recommended)
Simply run the script without arguments and it will prompt you for the URL:
```bash
python download_mp3.py
```

### Command Line Mode
```bash
python download_mp3.py <youtube_url> [output_directory]
```

**Important:** When using command line mode, make sure to quote the URL to avoid shell interpretation issues:

```bash
# Download to default "downloads" directory (quoted URL)
python download_mp3.py "https://www.youtube.com/watch?v=VIDEO_ID"

# Download to custom directory
python download_mp3.py "https://www.youtube.com/watch?v=VIDEO_ID" my_music
```

## Notes

- The script downloads audio at 192 kbps quality
- Files are saved with the video title as the filename
- The output directory will be created automatically if it doesn't exist

---

## Audio Transcription

The `transcribe_audio.py` script transcribes all audio files in the `./audio` directory using OpenAI's Whisper model.

### Usage

**Basic usage (transcribes all audio files in ./audio):**
```bash
python transcribe_audio.py
```

**With options:**
```bash
# Use a larger, more accurate model (slower)
python transcribe_audio.py --model large

# Specify custom directories
python transcribe_audio.py --audio-dir ./my_audio --output-dir ./my_transcripts

# Re-transcribe files even if transcripts exist
python transcribe_audio.py --no-skip
```

### Model Options

- `tiny` - Fastest, least accurate
- `base` - Good balance (default)
- `small` - Better accuracy
- `medium` - High accuracy
- `large` - Best accuracy, slowest

### Output

The script creates:
- **Text transcripts** (`.txt` files) - Plain text transcription
- **SRT subtitles** (`.srt` files) - Timestamped subtitles for video players

Both are saved in the `transcripts` directory (or your specified output directory).

### Notes

- The script automatically skips files that already have transcripts (use `--no-skip` to override)
- Supports multiple audio formats: MP3, WAV, M4A, FLAC, OGG, WMA, AAC
- First run will download the Whisper model (one-time download)

