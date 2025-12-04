#!/usr/bin/env python3
"""
Audio Transcription Script
Transcribes all audio files in the ./audio directory using Whisper
"""

import os
import sys
from pathlib import Path
import whisper


def get_audio_files(audio_dir="audio"):
    """
    Get all audio files from the audio directory
    
    Args:
        audio_dir: Directory containing audio files
        
    Returns:
        List of audio file paths
    """
    audio_extensions = {'.mp3', '.wav', '.m4a', '.flac', '.ogg', '.wma', '.aac'}
    audio_dir_path = Path(audio_dir)
    
    if not audio_dir_path.exists():
        print(f"Error: Directory '{audio_dir}' does not exist")
        sys.exit(1)
    
    audio_files = [
        f for f in audio_dir_path.iterdir()
        if f.is_file() and f.suffix.lower() in audio_extensions
    ]
    
    return sorted(audio_files)


def transcribe_file(audio_path, model, output_dir="transcripts", skip_existing=True, verbose=True):
    """
    Transcribe a single audio file
    
    Args:
        audio_path: Path to the audio file
        model: Whisper model instance
        output_dir: Directory to save transcriptions
        skip_existing: Skip files that already have transcripts
        verbose: Show transcription progress
        
    Returns:
        Path to the saved transcript file, or None if skipped
    """
    # Create output directory
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    
    # Generate output filename
    audio_name = audio_path.stem
    transcript_path = Path(output_dir) / f"{audio_name}.txt"
    
    # Skip if transcript already exists
    if skip_existing and transcript_path.exists():
        print(f"⏭️  Skipping {audio_path.name} (transcript already exists)")
        return None
    
    # Get file size for progress indication
    file_size_mb = audio_path.stat().st_size / (1024 * 1024)
    print(f"🎤 Transcribing: {audio_path.name} ({file_size_mb:.1f} MB)")
    print("   This may take a while, especially with the large model on CPU...")
    if verbose:
        print("   Progress will be shown below:\n")
    
    try:
        # Transcribe the audio with verbose output for progress
        result = model.transcribe(
            str(audio_path),
            verbose=verbose,
            fp16=False  # Use FP32 on CPU (avoids warning)
        )
        text = result["text"].strip()
        
        # Save transcript
        with open(transcript_path, 'w', encoding='utf-8') as f:
            f.write(text)
        
        print(f"✅ Saved transcript: {transcript_path}")
        
        # Optionally save as SRT (subtitles)
        srt_path = Path(output_dir) / f"{audio_name}.srt"
        save_as_srt(result, srt_path)
        
        return transcript_path
        
    except Exception as e:
        print(f"❌ Error transcribing {audio_path.name}: {e}")
        return None


def save_as_srt(result, srt_path):
    """
    Save transcription as SRT subtitle file
    
    Args:
        result: Whisper transcription result
        srt_path: Path to save SRT file
    """
    try:
        segments = result.get("segments", [])
        if not segments:
            return
        
        with open(srt_path, 'w', encoding='utf-8') as f:
            for i, segment in enumerate(segments, 1):
                start = format_timestamp(segment['start'])
                end = format_timestamp(segment['end'])
                text = segment['text'].strip()
                f.write(f"{i}\n{start} --> {end}\n{text}\n\n")
        
        print(f"📝 Saved subtitles: {srt_path}")
    except Exception as e:
        print(f"⚠️  Warning: Could not save SRT file: {e}")


def format_timestamp(seconds):
    """
    Format seconds as SRT timestamp (HH:MM:SS,mmm)
    
    Args:
        seconds: Time in seconds
        
    Returns:
        Formatted timestamp string
    """
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int((seconds % 1) * 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def main():
    """Main function"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Transcribe audio files from ./audio directory")
    parser.add_argument(
        "--model",
        type=str,
        default="base",
        choices=["tiny", "base", "small", "medium", "large"],
        help="Whisper model size (default: base). Larger models are more accurate but slower."
    )
    parser.add_argument(
        "--audio-dir",
        type=str,
        default="audio",
        help="Directory containing audio files (default: audio)"
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default="transcripts",
        help="Directory to save transcripts (default: transcripts)"
    )
    parser.add_argument(
        "--no-skip",
        action="store_true",
        help="Re-transcribe files even if transcripts already exist"
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress progress output during transcription"
    )
    
    args = parser.parse_args()
    
    # Get audio files
    audio_files = get_audio_files(args.audio_dir)
    
    if not audio_files:
        print(f"No audio files found in '{args.audio_dir}' directory")
        sys.exit(1)
    
    print(f"Found {len(audio_files)} audio file(s)")
    
    # Warn about large model speed
    if args.model == "large":
        print("⚠️  Warning: The 'large' model is very slow on CPU (can take 10-30x real-time)")
        print("   Consider using 'base' or 'small' for faster transcription\n")
    
    print(f"Loading Whisper model: {args.model}...")
    
    # Load Whisper model
    try:
        model = whisper.load_model(args.model)
    except Exception as e:
        print(f"Error loading Whisper model: {e}")
        print("Make sure you have installed openai-whisper: pip install openai-whisper")
        sys.exit(1)
    
    print(f"✅ Model loaded successfully\n")
    
    # Transcribe each file
    transcribed = 0
    skipped = 0
    
    for audio_file in audio_files:
        result = transcribe_file(
            audio_file,
            model,
            args.output_dir,
            skip_existing=not args.no_skip,
            verbose=not args.quiet
        )
        
        if result is None:
            skipped += 1
        else:
            transcribed += 1
    
    print(f"\n📊 Summary: {transcribed} transcribed, {skipped} skipped")


if __name__ == "__main__":
    main()

