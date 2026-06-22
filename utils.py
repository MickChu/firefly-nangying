"""Common utility functions."""

import os
import re
import sys
import shutil
from pathlib import Path
from urllib.parse import urlparse


def is_url(path: str) -> bool:
    """Check if input is a URL."""
    try:
        result = urlparse(path)
        return all([result.scheme, result.netloc])
    except Exception:
        return False


def is_video_file(path: str) -> bool:
    """Check if file is a supported video format."""
    from config import SUPPORTED_VIDEO_FORMATS
    return Path(path).suffix.lower() in SUPPORTED_VIDEO_FORMATS


def is_audio_file(path: str) -> bool:
    """Check if file is a supported audio format."""
    from config import SUPPORTED_AUDIO_FORMATS
    return Path(path).suffix.lower() in SUPPORTED_AUDIO_FORMATS


def is_media_file(path: str) -> bool:
    """Check if file is a supported media format."""
    return is_video_file(path) or is_audio_file(path)


def check_ffmpeg() -> bool:
    """Check if ffmpeg is installed."""
    return shutil.which("ffmpeg") is not None


def ensure_dir(path: str) -> Path:
    """Ensure directory exists, create if not."""
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


def safe_filename(name: str) -> str:
    """Generate safe filename (remove special chars)."""
    name = re.sub(r'[<>:"/\\|?*]', '_', name)
    name = re.sub(r'_+', '_', name)
    return name.strip('_') or "output"


def format_time(seconds: float) -> str:
    """Format seconds as [HH:]MM:SS."""
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    if h > 0:
        return f"{h:02d}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


def print_progress(msg: str, end: str = "\n"):
    """Print progress message (overwritable line)."""
    sys.stdout.write(f"\r{' ' * 80}\r{msg}")
    sys.stdout.flush()
    if end:
        sys.stdout.write(end)