#!/usr/bin/env python3
"""
YouTube to MP3 Downloader
Downloads YouTube videos as MP3 audio files using yt-dlp
"""

import sys
import os
from pathlib import Path
import yt_dlp


def download_mp3(url, output_dir="downloads"):
    """
    Download a YouTube video as MP3
    
    Args:
        url: YouTube video URL
        output_dir: Directory to save the MP3 file (default: "downloads")
    """
    # Create output directory if it doesn't exist
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    
    # Configure yt-dlp options for MP3 download
    ydl_opts = {
        'format': 'bestaudio/best',
        'postprocessors': [{
            'key': 'FFmpegExtractAudio',
            'preferredcodec': 'mp3',
            'preferredquality': '192',
        }],
        'outtmpl': os.path.join(output_dir, '%(title)s.%(ext)s'),
        'quiet': False,
        'no_warnings': False,
    }
    
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            print(f"Downloading: {url}")
            ydl.download([url])
            print(f"Download complete! Files saved to: {output_dir}")
    except Exception as e:
        print(f"Error downloading video: {e}")
        sys.exit(1)


def main():
    """Main function to handle command line arguments"""
    if len(sys.argv) < 2:
        # Interactive mode: prompt for URL
        url = input("Enter YouTube URL: ").strip()
        if not url:
            print("Error: URL is required")
            sys.exit(1)
        output_dir = input("Enter output directory (press Enter for 'downloads'): ").strip()
        output_dir = output_dir if output_dir else "downloads"
    else:
        url = sys.argv[1]
        output_dir = sys.argv[2] if len(sys.argv) > 2 else "downloads"
    
    download_mp3(url, output_dir)


if __name__ == "__main__":
    main()

