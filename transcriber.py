"""Transcribe audio to text using faster-whisper.

Manages model loading, transcription, and segment aggregation.
Supports HuggingFace mirrors (hf-mirror.com) for China mainland.
"""

import glob
import os
from pathlib import Path
from typing import Optional


class Transcriber:
    """Whisper-based speech-to-text transcription.

    Uses faster-whisper (CTranslate2 backend) for speed.
    Models auto-download from HuggingFace on first use.
    Set HF_ENDPOINT=https://hf-mirror.com for China mainland.
    """

    # Approximate model sizes for reference
    MODEL_SIZES = {
        'tiny':      '~75 MB',
        'base':      '~145 MB',
        'small':     '~488 MB',
        'medium':    '~1.5 GB',
        'large-v3':  '~3 GB',
    }

    # China mainland mirrors (tried in order until one works)
    HF_MIRRORS = [
        'https://hf-mirror.com',
        None,  # official HuggingFace
    ]

    def __init__(self, model_size: str = 'base',
                 device: str = 'auto',
                 compute_type: str = 'auto',
                 hf_endpoint: str = None,
                 model_path: str = None):
        """Initialize transcriber (lazy-loads model on first transcribe).

        Args:
            model_size: 'tiny'|'base'|'small'|'medium'|'large-v3'
            device: 'cpu'|'cuda'|'auto'
            compute_type: 'auto'|'int8'|'float16'|'int8_float16'
            hf_endpoint: HuggingFace endpoint (e.g. 'https://hf-mirror.com')
            model_path: Local path to pre-downloaded model directory
        """
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self.hf_endpoint = hf_endpoint or os.environ.get('HF_ENDPOINT')
        self.model_path = model_path
        self._model = None
        self._model_path = None

    def _ensure_model(self):
        """Lazy-load the Whisper model, preferring local cache.

        Priority: 1) explicit --model-path  2) HF cache on disk  3) download
        """
        if self._model is not None:
            return
        try:
            from faster_whisper import WhisperModel
        except ImportError:
            raise RuntimeError(
                'faster-whisper not installed.\n'
                'Run: pip install faster-whisper'
            )

        size_hint = self.MODEL_SIZES.get(self.model_size, '')

        # 1) Explicit local model path — use directly, no network
        if self.model_path:
            model_dir = Path(self.model_path)
            if not model_dir.exists():
                raise RuntimeError(f'模型目录不存在: {self.model_path}')
            print(f'使用本地模型: {model_dir}')
            self._model = WhisperModel(
                str(model_dir),
                device=self.device,
                compute_type=self.compute_type,
                local_files_only=True,
            )
            print('模型加载完成。')
            return

        # 2) Check project-local models/ first, then user cache (no network)
        local_paths = [
            # Prefer models/ in project root (relative to this file)
            str(Path(__file__).resolve().parent / 'models' / 'whisper' / self.model_size),
            # Fallback: user home cache
            os.path.expandvars(
                rf'%USERPROFILE%\.cache\whisper_models\{self.model_size}'),
        ]
        for local_path in local_paths:
            if os.path.isdir(local_path):
                # Check if model files actually exist
                files = os.listdir(local_path)
                if any(f.endswith('.bin') or f == 'config.json' for f in files):
                    print(f'发现本地模型: {local_path}')
                    try:
                        self._model = WhisperModel(
                            local_path,
                            device=self.device,
                            compute_type=self.compute_type,
                            local_files_only=True,
                        )
                        print('从本地加载完成。')
                        return
                    except Exception as e:
                        print(f'本地模型加载失败: {e}')

        # 3) Download from HF mirror (first-run only)
        if self.hf_endpoint:
            os.environ['HF_ENDPOINT'] = self.hf_endpoint

        errors = []
        for mirror in self.HF_MIRRORS:
            try:
                if mirror:
                    os.environ['HF_ENDPOINT'] = mirror
                    label = mirror
                else:
                    label = 'huggingface.co'

                print(f'正在从 {label} 下载 Whisper 模型 '
                      f'({self.model_size}, {size_hint})...')
                self._model = WhisperModel(
                    self.model_size,
                    device=self.device,
                    compute_type=self.compute_type,
                )
                print('下载完成。')
                return
            except Exception as e:
                errors.append(f'{label}: {e}')
                if 'HF_ENDPOINT' in os.environ:
                    del os.environ['HF_ENDPOINT']

        # All failed
        model_dl_hint = (
            '无法自动下载 Whisper 模型。请手动下载并放到本地:\n'
            '  1. 从 https://hf-mirror.com/guillaumeklay/faster-whisper-base '
            '下载所有文件\n'
            '  2. 放到一个本地目录，如 C:\\whisper_models\\base\n'
            '  3. 使用 --model-path C:\\whisper_models\\base\n\n'
            '  或设置环境变量:\n'
            '  set HF_ENDPOINT=https://hf-mirror.com\n'
            '  请确保网络能访问 HuggingFace。'
        )
        raise RuntimeError(
            f'Whisper 模型加载失败。\n{model_dl_hint}\n'
            f'详细错误:\n  ' + '\n  '.join(errors)
        )

    def transcribe(self, audio_path: str, language: str = 'auto',
                   progress_callback=None) -> dict:
        """Transcribe audio file to text.

        Args:
            audio_path: Path to .wav or other audio file.
            language: 'zh'|'en'|'auto' — language hint.
            progress_callback: Optional fn(msg: str).

        Returns:
            {
                'full_text': "complete transcription...",
                'segments': [{'start': 0.0, 'end': 5.0, 'text': '...'}, ...],
                'language': 'zh',
                'duration': 120.5
            }
        """
        self._ensure_model()

        audio_file = Path(audio_path)
        if not audio_file.exists():
            raise FileNotFoundError(f'音频文件不存在: {audio_path}')

        # Normalize language
        lang = None if language == 'auto' else language

        if progress_callback:
            progress_callback(f'正在转录音频... ({audio_file.name})')

        segments_raw, info = self._model.transcribe(
            str(audio_file),
            language=lang,
            beam_size=5,
            best_of=5,
            vad_filter=True,          # filter silence
            vad_parameters=dict(
                min_silence_duration_ms=500,
            ),
        )

        detected_lang = info.language
        duration = info.duration

        if progress_callback:
            progress_callback(
                f'检测到语言: {detected_lang} | 音频时长: {duration:.0f}s'
            )

        segments = []
        full_parts = []
        for seg in segments_raw:
            segments.append({
                'start': round(seg.start, 2),
                'end': round(seg.end, 2),
                'text': seg.text.strip(),
            })
            full_parts.append(seg.text.strip())

        full_text = ' '.join(full_parts)

        if progress_callback:
            word_count = len(full_text)
            progress_callback(f'转录完成: {len(segments)} 段, 约 {word_count} 字')

        return {
            'full_text': full_text,
            'segments': segments,
            'language': detected_lang,
            'duration': duration,
        }


def load_model(model_size: str = 'base', device: str = 'auto',
               compute_type: str = 'auto'):
    """Load and return a Transcriber instance.

    Convenience function for quick access.
    """
    return Transcriber(
        model_size=model_size,
        device=device,
        compute_type=compute_type,
    )
