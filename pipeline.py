"""Pipeline orchestrator for Firefly.

Called by cli.py and gui.py.  Contains no business logic — all processing
is delegated to modules (transcriber, ai_extractor, downloader, etc.).
"""
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import AppConfig

__version__ = '0.3.0'


def get_default_args() -> dict:
    """Shared defaults (config.json → env → hardcoded)."""
    cfg = {}
    cfg_path = Path(__file__).resolve().parent / 'config.json'
    if cfg_path.exists():
        try:
            with open(cfg_path, 'r', encoding='utf-8') as f:
                cfg = json.load(f)
        except (json.JSONDecodeError, IOError):
            pass
    return {
        'input': '',
        'output': cfg.get('output_dir', './output'),
        'model': cfg.get('model_size', 'base'),
        'language': cfg.get('language', 'auto'),
        'format': cfg.get('output_format', 'all'),
        'no_ai': not cfg.get('enable_ai_extract', True),
        'ai_model': cfg.get('ai_model', 'deepseek-chat'),
        'ai_api_key': (
            cfg.get('ai_api_key', '') or
            os.environ.get('AI_API_KEY', '')
        ),
        'ai_base_url': (
            cfg.get('ai_base_url', '') or
            os.environ.get('AI_BASE_URL', 'https://api.deepseek.com/v1')
        ),
        'no_timestamps': not cfg.get('enable_timestamps', True),
        'verbose': cfg.get('verbose', False),
        'download_video': cfg.get('download_video', False),
        'keep_audio': cfg.get('keep_audio', False),
        'subs_only': cfg.get('subs_only', False),
        'hf_endpoint': os.environ.get('HF_ENDPOINT', ''),
        'model_path': '',
        'classifier': cfg.get('classifier_backend', 'auto'),
        'category': cfg.get('category_override', ''),
    }


def create_config(args: dict) -> AppConfig:
    """Build AppConfig from flat args dict (shared by CLI and GUI)."""
    return AppConfig(
        input_path=args.get('input', ''),
        output_dir=args.get('output', './output'),
        model_size=args.get('model', 'base'),
        language=args.get('language', 'auto'),
        output_format=args.get('format', 'all'),
        enable_ai_extract=not args.get('no_ai', False),
        ai_model=args.get('ai_model', 'deepseek-chat'),
        ai_api_key=args.get('ai_api_key', ''),
        ai_base_url=args.get('ai_base_url', 'https://api.deepseek.com/v1'),
        enable_timestamps=not args.get('no_timestamps', False),
        verbose=args.get('verbose', False),
        download_video=args.get('download_video', False),
        keep_audio=args.get('keep_audio', False),
        subs_only=args.get('subs_only', False),
        hf_endpoint=args.get('hf_endpoint', ''),
        model_path=args.get('model_path', ''),
        classifier_backend=args.get('classifier', 'auto'),
        category_override=args.get('category', ''),
    )


def _save_run_log(step_log: list, pipeline_start: float,
                 config, result: dict):
    """Save run timing log to output dir. Always called, always writes."""
    from datetime import datetime
    elapsed = time.time() - pipeline_start
    # Logs go to {output_dir}/logs/run_<name>_<timestamp>.log
    name = Path(config.input_path).stem if config.input_path else 'unknown'
    ts = datetime.now().strftime('%Y%m%d_%H%M%S')
    log_dir = Path(config.output_dir) / 'logs'
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / f'run_{name}_{ts}.log'

    lines = [
        f'Firefly 运行日志',
        f'时间: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}',
        f'输入: {config.input_path}',
        f'模型: {config.model_size} | 语言: {config.language}',
        f'总耗时: {elapsed:.1f}s ({elapsed/60:.1f}min)',
        f'',
        f'{"步骤":<20} {"耗时(s)":>8}',
        f'{"-"*20} {"-"*8}',
    ]
    for s in step_log:
        dur = s['end'] - s['start'] if s['end'] else time.time() - s['start']
        lines.append(f'{s["step"]:<20} {dur:>8.1f}')

    if result.get('transcription'):
        t = result['transcription']
        lines.append(f'')
        lines.append(f'转录: {len(t.get("full_text",""))} 字, '
                     f'{t.get("duration",0):.0f}s 音频')

    log_path.write_text('\n'.join(lines), encoding='utf-8')
    result['run_log_path'] = str(log_path)


# ════════════════════════════════════════════════════════════════════════
# Core pipeline — called by BOTH CLI and GUI.  All side effects go here.
# ════════════════════════════════════════════════════════════════════════

def run_pipeline(config: AppConfig, progress_callback=None) -> dict:
    """Run the full video-text extraction pipeline.

    This is the single entry point for ALL processing.
    CLI calls it. GUI calls it. Tests call it through CLI only.
    """
    import time as _time
    _pipeline_start = _time.time()
    _step_log = []  # [(step_name, start_ts, end_ts), ...]

    def _log(msg: str):
        if config.verbose:
            print(f'  [{_step_name()}] {msg}')
        if progress_callback:
            progress_callback(msg)

    def _step_begin(name: str):
        nonlocal _step_log
        current_step['name'] = name
        _step_log.append({'step': name, 'start': _time.time(), 'end': 0})

    def _step_end():
        if _step_log:
            _step_log[-1]['end'] = _time.time()

    current_step = {'name': 'init'}

    def _step_name():
        return current_step['name']

    from utils import is_url, is_media_file

    result = {
        'success': False,
        'source': config.input_path,
        'source_type': '',
        'subtitle_used': False,
        'transcription': None,
        'extraction': None,
        'output_files': {},
        'error': '',
    }

    # ── Step 0: Validate input ──────────────────────────────────────────
    _step_begin('验证输入')
    _log('验证输入...')

    if not config.input_path:
        result['error'] = '未提供输入路径'
        return result

    is_url_input = is_url(config.input_path)

    # ── Step 1: Get transcription text ──────────────────────────────────
    transcription_text = ''
    transcription_result = None
    audio_path = None  # track audio file for cleanup

    if is_url_input:
        result['source_type'] = 'url'

        # 1a. Try subtitles first
        _step_end()
        _step_begin('获取字幕')
        _log('尝试获取视频字幕...')

        from downloader import fetch_subtitles, get_video_info

        # Try to get video title; if Bilibili, fallback to BV id
        bvid = None
        try:
            from downloader import extract_bilibili_bvid
            bvid = extract_bilibili_bvid(config.input_path)
        except Exception:
            pass
        try:
            video_info = get_video_info(config.input_path)
        except Exception:
            video_info = None
        title = video_info.get('title', '') if video_info else ''
        if not title and bvid:
            title = bvid
        result['video_title'] = title

        subtitle_text = fetch_subtitles(config.input_path)

        if subtitle_text:
            _log(f'[OK] 通过字幕获取文本 ({len(subtitle_text)} 字符)')
            transcription_text = subtitle_text
            transcription_result = {
                'full_text': subtitle_text,
                'segments': [],
                'language': 'zh',
                'duration': video_info.get('duration', 0) if video_info else 0,
                'source': 'subtitle',
            }
            result['subtitle_used'] = True
        elif config.subs_only:
            result['error'] = '该视频没有可用字幕（已启用 --subs-only 模式）'
            return result
        else:
            # 1b. Download audio and transcribe
            _log('无字幕，切换到音频转录模式...')
            _log('（注：模型首次使用会自动下载到本地缓存 ~145MB，后续直接用缓存）')

            from downloader import download_audio
            _step_end(); _step_begin('下载音频')
            try:
                audio_path = download_audio(
                    config.input_path,
                    config.temp_dir,
                    progress_callback=_log if config.verbose else None,
                )
            except Exception as e:
                _log(f'音频下载异常: {e}')
                # yt-dlp 可能后处理报错但音频文件已存在，尝试复用
                audio_path = None
                import glob as _glob
                _audio_files = sorted(
                    Path(config.temp_dir).glob('*_audio.*'),
                    key=lambda p: p.stat().st_mtime,
                    reverse=True,
                )
                if _audio_files:
                    _log(f'复用已下载的临时音频: {_audio_files[0].name}')
                    audio_path = str(_audio_files[0])
            if not audio_path:
                result['error'] = '音频下载失败'
                return result

            _log(f'音频已下载: {Path(audio_path).name}')

            _step_end(); _step_begin('转录')
            from transcriber import Transcriber
            transcriber = Transcriber(
                model_size=config.model_size,
                hf_endpoint=config.hf_endpoint or None,
                model_path=config.model_path or None,
            )
            transcription_result = transcriber.transcribe(
                audio_path,
                language=config.language,
                progress_callback=_log if config.verbose else None,
            )
            transcription_text = transcription_result['full_text']

            # Clean up audio if not keeping
            if not config.keep_audio and audio_path:
                try:
                    os.remove(audio_path)
                    _log('临时音频已清理')
                except Exception:
                    pass
                audio_path = None

            result['subtitle_used'] = False

    else:
        # Local file
        result['source_type'] = 'file'

        if not is_media_file(config.input_path):
            result['error'] = f'不支持的文件格式: {config.input_path}'
            return result

        video_path = config.input_path
        result['video_title'] = Path(video_path).stem

        # Extract audio from video
        _step_end(); _step_begin('提取音频')
        from audio import extract_audio
        audio_path = extract_audio(
            video_path,
            config.temp_dir,
            progress_callback=_log if config.verbose else None,
        )

        # Transcribe
        _step_end(); _step_begin('转录')
        from transcriber import Transcriber
        transcriber = Transcriber(
            model_size=config.model_size,
            hf_endpoint=config.hf_endpoint or None,
            model_path=config.model_path or None,
        )
        transcription_result = transcriber.transcribe(
            audio_path,
            language=config.language,
            progress_callback=_log if config.verbose else None,
        )
        transcription_text = transcription_result['full_text']

        # Clean up audio if not keeping
        if not config.keep_audio and audio_path:
            try:
                os.remove(audio_path)
                _log('临时音频已清理')
            except Exception:
                pass
            audio_path = None

    result['transcription'] = transcription_result

    if not transcription_text:
        result['error'] = '转录结果为空'
        return result

    # ── Step 2: Save transcription ──────────────────────────────────────
    _step_end(); _step_begin('保存转录')
    _log('保存转录文本...')
    from output import save_transcription
    tx_path = save_transcription(
        transcription_result,
        config.output_dir,
        topic=result.get('video_title', ''),
        include_timestamps=config.enable_timestamps,
    )
    result['output_files']['transcription'] = tx_path
    _log(f'转录文本已保存: {tx_path}')

    # ── Step 3: Content Classification + AI Extraction (optional) ──────
    if config.enable_ai_extract:
        # 3a. Classify content type
        _step_end(); _step_begin('内容分类')
        category = config.category_override or ''
        classifier_info = None

        if not category:
            _log('正在分析内容类型...')
            try:
                from content_classifier import ContentClassifier
                cc = ContentClassifier(backend=config.classifier_backend)
                classifier_info = cc.classify(transcription_text)
                category = classifier_info['category']
                _log(
                    f'内容分类: {classifier_info["label"]} '
                    f'(置信度: {classifier_info["confidence"]}, '
                    f'后端: {classifier_info["backend"]})'
                )
            except Exception as e:
                _log(f'分类失败 (使用通用模式): {e}')
                category = 'general'
        else:
            from ai_extractor import get_category_label
            _log(f'内容分类: {get_category_label(category)} (手动指定)')

        result['category'] = category
        if classifier_info:
            result['classifier_info'] = classifier_info

        # 3b. AI extraction with language-adaptive prompt
        _step_end(); _step_begin('AI 分析')
        detected_lang = transcription_result.get('language', '') if transcription_result else ''
        lang_hint = ('EN' if detected_lang.startswith('en') else 'ZH')
        _log(f'启动 AI 信息提取 (模式: {category}, 语言: {lang_hint})...')
        try:
            from ai_extractor import InfoExtractor, get_category_prompt
            ai = InfoExtractor(
                api_key=config.ai_api_key,
                base_url=config.ai_base_url,
                model=config.ai_model,
            )
            # Select prompt based on detected language
            cat_prompt = get_category_prompt(category, language=detected_lang)
            extraction_result = ai.extract(
                transcription_text,
                category=category,
                prompt=cat_prompt,
                progress_callback=_log if config.verbose else None,
            )
            result['extraction'] = extraction_result

            # Save extraction
            from output import save_extraction
            ex_path = save_extraction(
                extraction_result,
                result.get('video_title', '视频'),
                config.output_dir,
                category=category,
                topic=result.get('video_title', ''),
            )
            result['output_files']['extraction'] = ex_path
            _log(f'摘要已保存: {ex_path}')

            # Show visual review hint
            if extraction_result.get('needs_visual_review'):
                _log(
                    f'[!] 建议观看原视频: '
                    f'{extraction_result.get("visual_hint", "")}'
                )
                if config.verbose and not config.download_video:
                    _log('提示: 使用 --download-video 可同时下载完整视频')

        except Exception as e:
            _log(f'AI 提取失败 (非致命): {e}')
            result['extraction'] = {'error': str(e)}
    else:
        _log('AI 提取已禁用')

    # ── Step 4: Save full JSON ──────────────────────────────────────────
    _step_end(); _step_begin('保存结果')
    from output import save_full_result
    json_path = save_full_result(
        result,
        config.output_dir,
        topic=result.get('video_title', ''),
    )
    result['output_files']['full_json'] = json_path
    _log(f'完整结果已保存: {json_path}')

    # ── Step 5: Download full video (on demand) ─────────────────────────
    if config.download_video and is_url_input:
        _step_end(); _step_begin('下载视频')
        _log('下载完整视频中 (用于画面复核)...')
        try:
            from downloader import download_video as dl_video
            video_path = dl_video(
                config.input_path,
                config.output_dir,
                progress_callback=_log if config.verbose else None,
            )
            if video_path:
                result['output_files']['video'] = video_path
                _log(f'视频已保存: {video_path}')
        except Exception as e:
            _log(f'视频下载失败 (非致命): {e}')

    # ── Done ────────────────────────────────────────────────────────────
    _step_end()
    result['success'] = True
    _save_run_log(_step_log, _pipeline_start, config, result)
    return result
