"""Download online video content: subtitles, audio-only, or full video.

Supports YouTube and Bilibili. Strategy:
  1. Subtitles first — fastest, zero bandwidth for video.
  2. Audio-only fallback — yt-dlp downloads best audio stream (~50 MB/hr).
  3. Full video on demand — user opts in for visual-required content.

All subprocess calls routed through subprocess.run — no raw os.system.
"""

import json
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Optional

import requests


# ── Platform detection ────────────────────────────────────────────────────────

def detect_platform(url: str) -> Optional[str]:
    """Detect video platform from URL.

    Returns:
        'youtube', 'bilibili', or None if unknown.
    """
    url_lower = url.lower()
    if any(k in url_lower for k in ('youtube.com', 'youtu.be')):
        return 'youtube'
    if any(k in url_lower for k in ('bilibili.com', 'b23.tv')):
        return 'bilibili'
    return None


def extract_youtube_id(url: str) -> Optional[str]:
    """Extract YouTube video ID from URL."""
    patterns = [
        r'(?:v=|/v/|youtu\.be/)([a-zA-Z0-9_-]{11})',
        r'(?:embed/)([a-zA-Z0-9_-]{11})',
    ]
    for pat in patterns:
        m = re.search(pat, url)
        if m:
            return m.group(1)
    return None


def extract_bilibili_bvid(url: str) -> Optional[str]:
    """Extract Bilibili BV号 from URL."""
    # BV1xx4y1x7xx format
    m = re.search(r'(BV[a-zA-Z0-9]{10})', url)
    if m:
        return m.group(1)
    # b23.tv short link → follow redirect
    if 'b23.tv' in url:
        try:
            r = requests.head(url, allow_redirects=True, timeout=10,
                              headers={'User-Agent': 'Mozilla/5.0'})
            return extract_bilibili_bvid(r.url)
        except Exception:
            pass
    return None


# ── Subtitle fetching ─────────────────────────────────────────────────────────

def fetch_subtitles(url: str, langs: list = None,
                    timeout: int = 30) -> Optional[str]:
    """Unified subtitle fetch — tries platform-specific methods then yt-dlp.

    Args:
        url: Video URL.
        langs: Preferred languages in priority order (e.g. ['zh-Hans', 'zh', 'en']).
        timeout: Seconds before giving up.

    Returns:
        Full subtitle text if available, None otherwise.
    """
    if langs is None:
        langs = ['zh-Hans', 'zh', 'en']

    platform = detect_platform(url)

    # 1. Platform-specific fast path (native APIs, no yt-dlp)
    if platform == 'youtube':
        text = _fetch_youtube_subs(url, langs)
        if text:
            return text
    elif platform == 'bilibili':
        text = _fetch_bilibili_subs(url)
        if text:
            return text

    # 2. yt-dlp fallback for any platform (may fail on some sites)
    try:
        return _fetch_subs_ytdlp(url, langs)
    except Exception:
        return None


def _fetch_youtube_subs(url: str, langs: list) -> Optional[str]:
    """Fetch YouTube subtitles via youtube-transcript-api (fast, no download)."""
    try:
        from youtube_transcript_api import (
            YouTubeTranscriptApi,
            NoTranscriptFound,
            TranscriptsDisabled,
        )
    except ImportError:
        return None

    video_id = extract_youtube_id(url)
    if not video_id:
        return None

    try:
        transcript_list = YouTubeTranscriptApi.list_transcripts(video_id)
    except (NoTranscriptFound, TranscriptsDisabled, Exception):
        return None

    # Try to find a manual transcript first, then auto-generated
    transcript = None
    for lang in langs:
        try:
            transcript = transcript_list.find_transcript([lang])
            break
        except NoTranscriptFound:
            continue

    if transcript is None:
        for lang in langs:
            try:
                transcript = transcript_list.find_generated_transcript([lang])
                break
            except NoTranscriptFound:
                continue

    if transcript is None:
        return None

    try:
        entries = transcript.fetch()
        # Also try to get translated version if available
        if transcript.language_code == 'en' and any(
            l.startswith('zh') for l in langs
        ):
            try:
                transcript = transcript.translate('zh-Hans')
                entries = transcript.fetch()
            except Exception:
                pass
        return ' '.join(e.text for e in entries if e.text.strip())
    except Exception:
        return None


def _fetch_bilibili_subs(url: str) -> Optional[str]:
    """Fetch Bilibili AI subtitles via open API."""
    bvid = extract_bilibili_bvid(url)
    if not bvid:
        return None

    headers = {
        'User-Agent': (
            'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
            'AppleWebKit/537.36 (KHTML, like Gecko) '
            'Chrome/120.0.0.0 Safari/537.36'
        ),
        'Referer': 'https://www.bilibili.com/',
    }

    session = requests.Session()
    session.headers.update(headers)

    # Step 1: get cid
    try:
        r = session.get(
            'https://api.bilibili.com/x/web-interface/view',
            params={'bvid': bvid},
            timeout=15,
        )
        data = r.json()
        if data.get('code') != 0:
            return None
        cid = data['data']['cid']
    except Exception:
        return None

    # Step 2: get subtitle list
    try:
        r = session.get(
            'https://api.bilibili.com/x/player/v2',
            params={'bvid': bvid, 'cid': cid},
            timeout=15,
        )
        data = r.json()
        if data.get('code') != 0:
            return None
        subtitles = data['data'].get('subtitle', {}).get('subtitles', [])
        if not subtitles:
            return None

        # Prefer Chinese
        sub_url = None
        for sub in subtitles:
            if sub.get('lan') in ('ai-zh', 'zh-Hans', 'zh-CN', 'zh'):
                sub_url = sub['sub_url']
                break
        if sub_url is None:
            sub_url = subtitles[0]['sub_url']

        if sub_url.startswith('//'):
            sub_url = 'https:' + sub_url
    except Exception:
        return None

    # Step 3: download and parse subtitle JSON
    try:
        r = session.get(sub_url, timeout=15)
        sub_data = r.json()
        body = sub_data.get('body', [])
        lines = [item['content'] for item in body if item.get('content', '').strip()]
        return ' '.join(lines)
    except Exception:
        return None


def _fetch_subs_ytdlp(url: str, langs: list) -> Optional[str]:
    """Use yt-dlp to download subtitles, then read them back."""
    try:
        import yt_dlp
    except ImportError:
        return None

    import tempfile

    with tempfile.TemporaryDirectory() as tmpdir:
        lang_codes = ','.join(langs[:3])
        opts = {
            'skip_download': True,
            'writesubtitles': True,
            'writeautomaticsub': True,
            'subtitleslangs': [l for l in langs if l != 'auto'],
            'outtmpl': f'{tmpdir}/%(id)s.%(ext)s',
            'quiet': True,
            'no_warnings': True,
        }
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                ydl.download([url])
        except Exception:
            return None

        # Find any subtitle file
        vtt_files = list(Path(tmpdir).glob('*.vtt'))
        srt_files = list(Path(tmpdir).glob('*.srt'))
        sub_files = vtt_files + srt_files
        if not sub_files:
            return None

        # Parse VTT/SRT → plain text
        text = _parse_vtt_text(sub_files[0])
        return text if text else None


def _parse_vtt_text(filepath: Path) -> str:
    """Simple VTT/SRT → plain text stripping timestamps and tags."""
    lines_out = []
    try:
        content = filepath.read_text(encoding='utf-8')
    except UnicodeDecodeError:
        try:
            content = filepath.read_text(encoding='gbk')
        except Exception:
            return ''

    for line in content.splitlines():
        line = line.strip()
        # Skip headers, timestamps, cue numbers
        if not line:
            continue
        if line.startswith('WEBVTT') or line.startswith('Kind:'):
            continue
        if re.match(r'^\d{2}:', line):  # timestamp
            continue
        if re.match(r'^\d+$', line):    # pure number (SRT cue)
            continue
        if line.startswith('NOTE'):
            continue
        # Strip <c> and other VTT tags
        line = re.sub(r'<[^>]+>', '', line)
        if line.strip():
            lines_out.append(line.strip())
    return ' '.join(lines_out)


# ── Audio download ────────────────────────────────────────────────────────────

def download_audio(url: str, output_dir: str,
                   progress_callback=None) -> Optional[str]:
    """Download best audio stream only (no video).

    Uses subprocess yt-dlp via Popen with hard kill timeout.
    Bilibili DASH audio often downloads fine but yt-dlp hangs after.

    Args:
        url: Video URL.
        output_dir: Where to save the audio file.
        progress_callback: Optional fn(msg: str) for progress reporting.

    Returns:
        Path to downloaded audio file, or None on failure.
    """
    try:
        import yt_dlp  # noqa: F401 — verify installed
    except ImportError:
        raise RuntimeError('yt-dlp not installed. Run: pip install yt-dlp')

    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # Determine filename: use BV id or video title
    title = 'audio'
    from utils import safe_filename
    try:
        bvid = extract_bilibili_bvid(url)
        if bvid:
            title = bvid
        else:
            info = get_video_info(url)
            if info and info.get('title'):
                title = safe_filename(info['title'])
    except Exception:
        import hashlib
        title = 'audio_' + hashlib.md5(url.encode()).hexdigest()[:8]

    outtmpl = str(out_dir / f'{title}_audio.%(ext)s')
    cmd = [
        'yt-dlp',
        '--format', 'bestaudio[ext=m4a]/bestaudio/best',
        '--output', outtmpl,
        '--quiet',
        '--no-warnings',
        '--ignore-errors',
        '--no-check-certificate',
        '--user-agent', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        '--referer', 'https://www.bilibili.com/',
        url,
    ]

    start = time.time()
    if progress_callback:
        progress_callback('正在下载音频...')

    # Use Popen so we can hard-kill the process tree on timeout
    creation_flags = 0
    if hasattr(subprocess, 'CREATE_NO_WINDOW'):
        creation_flags |= subprocess.CREATE_NO_WINDOW
    if hasattr(subprocess, 'CREATE_NEW_PROCESS_GROUP'):
        creation_flags |= subprocess.CREATE_NEW_PROCESS_GROUP

    proc = None
    try:
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            creationflags=creation_flags,
        )
        # Wait up to 120s, then hard kill
        proc.wait(timeout=120)
    except subprocess.TimeoutExpired:
        # yt-dlp downloaded audio but hangs after — kill it
        if proc:
            try:
                proc.kill()
                proc.wait(timeout=5)
            except Exception:
                pass
        if progress_callback:
            progress_callback('音频下载超时（已强制终止），检查文件...')
    except Exception as e:
        if proc:
            try:
                proc.kill()
            except Exception:
                pass
        raise RuntimeError(f'音频下载失败: {e}')

    elapsed = time.time() - start
    if progress_callback:
        progress_callback(f'音频下载完成 ({elapsed:.0f}s)')

    # Find the output file
    audio_files = sorted(
        out_dir.glob(f'{title}_audio.*'),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    if audio_files:
        return str(audio_files[0])
    return None


# ── Full video download ───────────────────────────────────────────────────────

def download_video(url: str, output_dir: str,
                   progress_callback=None) -> Optional[str]:
    """Download full video (for visual-required content review).

    Args:
        url: Video URL.
        output_dir: Where to save.
        progress_callback: Optional fn(msg: str).

    Returns:
        Path to downloaded video file, or None on failure.
    """
    try:
        import yt_dlp
    except ImportError:
        raise RuntimeError('yt-dlp not installed. Run: pip install yt-dlp')

    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    title = 'video'
    try:
        info = get_video_info(url)
        if info and info.get('title'):
            from utils import safe_filename
            title = safe_filename(info['title'])
    except Exception:
        pass

    output_template = str(out_dir / f'{title}.%(ext)s')

    def _progress(d):
        if d.get('status') == 'downloading' and progress_callback:
            pct = d.get('_percent_str', '').strip()
            speed = d.get('_speed_str', '').strip()
            eta = d.get('_eta_str', '').strip()
            progress_callback(f'下载视频中... {pct} 速度:{speed} 剩余:{eta}')
        elif d.get('status') == 'finished' and progress_callback:
            progress_callback('视频下载完成！')

    ydl_opts = {
        'format': 'bestvideo[height<=1080]+bestaudio/best[height<=1080]/best',
        'outtmpl': output_template,
        'merge_output_format': 'mp4',
        'quiet': True,
        'no_warnings': True,
        'progress_hooks': [_progress],
        'http_headers': {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Referer': 'https://www.bilibili.com/',
        },
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])
    except Exception as e:
        raise RuntimeError(f'视频下载失败: {e}')

    # Find output
    video_files = sorted(
        [p for p in out_dir.glob(f'{title}.*')
         if p.suffix.lower() in ('.mp4', '.mkv', '.webm', '.flv')],
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    if video_files:
        return str(video_files[0])
    return None


# ── Video info ────────────────────────────────────────────────────────────────

def get_video_info(url: str) -> Optional[dict]:
    """Get video metadata without downloading.

    Returns:
        {'title': ..., 'duration': ..., 'uploader': ..., 'url': ...}
        or None on failure.
    """
    try:
        import yt_dlp
    except ImportError:
        return None

    ydl_opts = {'quiet': True, 'no_warnings': True}
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            return {
                'title': info.get('title', ''),
                'duration': info.get('duration', 0),
                'uploader': info.get('uploader', ''),
                'url': info.get('webpage_url', url),
            }
    except Exception:
        return None


# ── Yt-dlp availability ──────────────────────────────────────────────────────

def check_ytdlp() -> bool:
    """Check if yt-dlp is installed."""
    try:
        import yt_dlp  # noqa: F401
        return True
    except ImportError:
        return False
