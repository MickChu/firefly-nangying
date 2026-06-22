"""Extract audio from video files using ffmpeg.

Output: 16kHz mono WAV — optimal for Whisper.
"""

import subprocess
import shutil
from pathlib import Path


def check_ffmpeg() -> bool:
    """Check if ffmpeg is installed and accessible."""
    return shutil.which('ffmpeg') is not None


def extract_audio(video_path: str, output_dir: str,
                  sample_rate: int = 16000,
                  progress_callback=None) -> str:
    """Extract audio track from a video file.

    Args:
        video_path: Path to video file.
        output_dir: Directory for the extracted .wav file.
        sample_rate: Target sample rate in Hz (Whisper wants 16kHz).
        progress_callback: Optional fn(msg: str).

    Returns:
        Path to extracted 16kHz mono WAV file.

    Raises:
        RuntimeError: ffmpeg not found.
        subprocess.CalledProcessError: ffmpeg extraction failed.
    """
    if not check_ffmpeg():
        raise RuntimeError(
            'ffmpeg not found!\n'
            'Install: https://ffmpeg.org/download.html\n'
            '  Windows: winget install ffmpeg\n'
            '  macOS:   brew install ffmpeg\n'
            '  Linux:   apt install ffmpeg'
        )

    video = Path(video_path)
    if not video.exists():
        raise FileNotFoundError(f'文件不存在: {video_path}')

    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    stem = video.stem
    output_path = out_dir / f'{stem}_audio.wav'

    if progress_callback:
        progress_callback(f'正在提取音频: {video.name} → {output_path.name}')

    cmd = [
        'ffmpeg',
        '-i', str(video),
        '-vn',               # drop video stream
        '-acodec', 'pcm_s16le',  # 16-bit PCM
        '-ar', str(sample_rate),  # 16kHz
        '-ac', '1',           # mono
        '-y',                 # overwrite
        str(output_path),
    ]

    try:
        subprocess.run(
            cmd,
            check=True,
            capture_output=True,
            text=True,
            timeout=600,  # 10 min max
        )
    except subprocess.TimeoutExpired:
        raise RuntimeError('音频提取超时（超过10分钟）')
    except subprocess.CalledProcessError as e:
        raise RuntimeError(f'音频提取失败:\n{e.stderr}')

    if not output_path.exists() or output_path.stat().st_size == 0:
        raise RuntimeError('音频提取失败: 输出文件为空')

    if progress_callback:
        size_mb = output_path.stat().st_size / (1024 * 1024)
        progress_callback(f'音频提取完成: {size_mb:.1f} MB')

    return str(output_path)
