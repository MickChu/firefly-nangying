"""Firefly (囊萤) CLI — command-line interface.

Usage:
    python cli.py -i "video.mp4"
    python cli.py -i "https://www.bilibili.com/video/BVxxx"
    python cli.py -i "https://youtu.be/xxx" --model small

Setup:
    1. Edit config.json, set "ai_api_key"
    2. OR set env: $env:AI_API_KEY='sk-xxx'
    3. Run: python cli.py -i <input>
"""
import argparse
import json
import os
import sys
from pathlib import Path

# Add project root to path (needed if running from outside)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from pipeline import run_pipeline, create_config, get_default_args, __version__

CONFIG_FILE = Path(__file__).resolve().parent / 'config.json'


def load_config_file() -> dict:
    """Load settings from config.json. Returns empty dict if missing."""
    if not CONFIG_FILE.exists():
        return {}
    try:
        with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError):
        return {}


BANNER = '''============================================================
  Firefly (囊萤) v{ver}
  字幕优先 → 内容分类 → AI 精炼
============================================================'''


def _write_batch_summary(log_path: str, batch_start, episodes: list,
                         start: int, ok: int, fail: int,
                         interrupted: bool = False):
    """Append batch summary section to the batch log file."""
    from datetime import datetime as _dt
    total = len(episodes) - start + 1
    elapsed = (_dt.now() - batch_start).total_seconds()
    elapsed_h = elapsed / 3600
    avg_sec = elapsed / max(ok + fail, 1)
    status = '⚠️ 中断' if interrupted else '✅ 完成'
    lines = [
        '',
        '=' * 60,
        f'  批量处理 {status}',
        '=' * 60,
        f'  预计: {total} 集 | 实际: {ok + fail} 集',
        f'  成功: {ok}  | 失败: {fail}',
        f'  总耗时: {elapsed:.0f}s ({elapsed_h:.1f}h)',
        f'  均耗: {avg_sec:.0f}s/集',
        f'  起时: {batch_start.strftime("%Y-%m-%d %H:%M:%S")}',
        f'  止时: {_dt.now().strftime("%Y-%m-%d %H:%M:%S")}',
        '=' * 60,
        '',
    ]
    with open(log_path, 'a', encoding='utf-8') as f:
        f.write('\n'.join(lines))


def main(argv=None):
    """CLI entry: config.json → env vars → CLI args → run pipeline."""
    # 1. Load config.json
    cfg = load_config_file()

    # 2. Parse CLI args
    parser = argparse.ArgumentParser(
        prog='firefly',
        description='Firefly (囊萤) — 教学视频内容提取与 AI 精炼工具',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
配置:
  API Key 写入 config.json 的 "ai_api_key" 字段，或设环境变量 AI_API_KEY。
  命令行参数会覆盖 config.json 的对应值。

示例:
  python cli.py -i "video.mp4"
  python cli.py -i "https://www.bilibili.com/video/BVxxx"
  python cli.py -i "https://www.bilibili.com/video/BVxxx" --series   # 处理整个合集
  python cli.py -i "https://youtu.be/xxx" --model small
  python cli.py -i "video.mp4" --no-ai
  python cli.py -i "https://..." --download-video
''',
    )
    parser.add_argument('-i', '--input', default=cfg.get('input', ''),
                        help='视频文件路径或 URL')
    parser.add_argument('-o', '--output', default=cfg.get('output_dir', './output'),
                        help='输出目录')
    parser.add_argument('--model', default=cfg.get('model_size', 'small'),
                        choices=['tiny', 'base', 'small', 'medium', 'large'],
                        help='Whisper 模型大小')
    parser.add_argument('--language', default=cfg.get('language', 'auto'),
                        help='语言: zh / en / auto')
    parser.add_argument('--format', default=cfg.get('output_format', 'all'),
                        choices=['txt', 'md', 'json', 'all'],
                        help='输出格式')
    parser.add_argument('--no-ai', action='store_true',
                        default=not cfg.get('enable_ai_extract', True),
                        help='禁用 AI 提取')
    parser.add_argument('--ai-model', default=cfg.get('ai_model', 'deepseek-chat'),
                        help='AI 模型名称')
    parser.add_argument('--ai-api-key', default=None,
                        help='AI API Key（覆盖 config.json）')
    parser.add_argument('--ai-base-url', default=None,
                        help='AI API Base URL')
    parser.add_argument('--no-timestamps', action='store_true',
                        default=not cfg.get('enable_timestamps', True),
                        help='禁用时间戳')
    parser.add_argument('-v', '--verbose', action='store_true',
                        default=cfg.get('verbose', False),
                        help='详细输出')
    parser.add_argument('--download-video', action='store_true',
                        default=cfg.get('download_video', False),
                        help='同时下载完整视频')
    parser.add_argument('--keep-audio', action='store_true',
                        default=cfg.get('keep_audio', False),
                        help='保留中间音频文件')
    parser.add_argument('--subs-only', action='store_true',
                        default=cfg.get('subs_only', False),
                        help='仅用字幕，无字幕则报错')
    parser.add_argument('--model-path', default=None,
                        help='本地 Whisper 模型路径')
    parser.add_argument('--classifier', default=cfg.get('classifier_backend', 'auto'),
                        choices=['auto', 'keyword', 'text2vec'],
                        help='分类器后端')
    parser.add_argument('--category', default=cfg.get('category_override', ''),
                        choices=['', 'stem', 'humanities', 'general'],
                        help='手动指定内容类型')
    parser.add_argument('--series', action='store_true',
                        help='处理视频所属的整个B站合集（需输入B站BV号）')
    parser.add_argument('--start-from', type=int, default=1,
                        help='合集批量处理起始序号（断点续传，默认1）')
    parser.add_argument('--max-episodes', type=int, default=0,
                        help='每段最多处理 N 集（0=不限制，配合周期任务分段执行）')
    parser.add_argument('--version', action='version',
                        version=f'Firefly {__version__} (囊萤)')

    cli_args = parser.parse_args(argv)

    # 3. Merge: config.json → env vars → CLI args (later wins)
    defaults = get_default_args()
    args_dict = {**defaults}

    # config.json values
    if cfg.get('ai_api_key'):
        args_dict['ai_api_key'] = cfg['ai_api_key']
    if cfg.get('ai_base_url'):
        args_dict['ai_base_url'] = cfg['ai_base_url']

    # CLI overrides
    if cli_args.input:
        args_dict['input'] = cli_args.input
    args_dict['output'] = cli_args.output
    args_dict['model'] = cli_args.model
    args_dict['language'] = cli_args.language
    args_dict['format'] = cli_args.format
    args_dict['no_ai'] = cli_args.no_ai
    args_dict['ai_model'] = cli_args.ai_model
    args_dict['no_timestamps'] = cli_args.no_timestamps
    args_dict['verbose'] = cli_args.verbose
    args_dict['download_video'] = cli_args.download_video
    args_dict['keep_audio'] = cli_args.keep_audio
    args_dict['subs_only'] = cli_args.subs_only
    args_dict['model_path'] = cli_args.model_path or ''
    args_dict['classifier'] = cli_args.classifier
    args_dict['category'] = cli_args.category

    if cli_args.ai_api_key:
        args_dict['ai_api_key'] = cli_args.ai_api_key
    if cli_args.ai_base_url:
        args_dict['ai_base_url'] = cli_args.ai_base_url

    # 4. Handle --series: fetch episode list and run each
    if cli_args.series and cli_args.input and 'bilibili' in cli_args.input:
        from fetch_series import get_series_id, get_series_episodes
        bvid = cli_args.input.split('/')[-1].split('?')[0]
        if not bvid.startswith('BV'):
            # Try extracting BV from URL
            import re
            m = re.search(r'(BV[a-zA-Z0-9]{10})', cli_args.input)
            bvid = m.group(1) if m else bvid
        sid = get_series_id(bvid) if bvid.startswith('BV') else None
        if sid:
            episodes = get_series_episodes(bvid)
            start = max(1, cli_args.start_from)

            # ── Batch log setup ────────────────────────────────────────
            from datetime import datetime as _dt
            _batch_start = _dt.now()
            _log_dir = os.path.join(cli_args.output, 'logs')
            os.makedirs(_log_dir, exist_ok=True)
            _batch_log = os.path.join(
                _log_dir,
                f'batch_{_batch_start.strftime("%Y%m%d_%H%M%S")}.log'
            )

            def _wlog(msg: str):
                """Write to batch log with timestamp."""
                ts = _dt.now().strftime('%Y-%m-%d %H:%M:%S')
                line = f'[{ts}] {msg}'
                with open(_batch_log, 'a', encoding='utf-8') as f:
                    f.write(line + '\n')

            max_eps = cli_args.max_episodes
            end_at = start + max_eps - 1 if max_eps > 0 else len(episodes)
            if end_at > len(episodes):
                end_at = len(episodes)

            _wlog(f'===== 批量处理启动 =====')
            _wlog(f'合集: {len(episodes)} 集')
            _wlog(f'本段: 第 {start} ~ {end_at} 集 (共 {end_at-start+1} 集)')
            _wlog(f'模型: {args_dict.get("model", "base")} '
                  f'| AI: {args_dict.get("ai_model", "deepseek-chat")}')
            _wlog(f'首集: https://www.bilibili.com/video/{episodes[0]["bvid"]}')
            _wlog(f'日志: {_batch_log}')
            _wlog('')

            print(f'合集共 {len(episodes)} 集，本段处理第 {start} ~ {end_at} 集')
            print(f'运行日志: {_batch_log}')
            ok = fail = 0
            try:
                for i, ep in enumerate(episodes, 1):
                    if i < start:
                        continue
                    if i > end_at:
                        _wlog(f'本段上限 {max_eps} 集已达，停止')
                        print(f'\n[=] 本段上限 {max_eps} 集处理完毕，停止 (下段从第 {i} 集开始)')
                        break
                    url = f"https://www.bilibili.com/video/{ep['bvid']}"
                    ep_start = _dt.now()
                    print(f'\n{"="*60}')
                    print(f'[{i}/{len(episodes)}] {ep["title"]}')
                    print(f'{"="*60}')
                    _wlog(f'[{i}/{len(episodes)}] 开始: {ep["title"]}')
                    ep_args = dict(args_dict)
                    ep_args['input'] = url
                    config = create_config(ep_args)
                    result = run_pipeline(config, progress_callback=print if args_dict['verbose'] else None)
                    ep_elapsed = (_dt.now() - ep_start).total_seconds()
                    if result.get('success'):
                        ok += 1
                        _wlog(f'[{i}/{len(episodes)}] ✅ 完成 ({ep_elapsed:.0f}s)')
                    else:
                        fail += 1
                        err = result.get('error', '未知')
                        print(f'  [!] 失败: {err}')
                        _wlog(f'[{i}/{len(episodes)}] ❌ 失败 ({ep_elapsed:.0f}s): {err}')
            except KeyboardInterrupt:
                _wlog('')
                _wlog(f'⚠️ 用户中断 (已处理 {ok+fail}/{len(episodes)-start+1} 集)')
                print('\n[!] 用户中断')
                _write_batch_summary(_batch_log, _batch_start, episodes, start, ok, fail, interrupted=True)
                return 1

            _write_batch_summary(_batch_log, _batch_start, episodes, start, ok, fail, interrupted=False)
            print(f'\n批量完成: {ok} OK, {fail} FAIL')
            print(f'运行日志: {_batch_log}')
            return 0 if fail == 0 else 1
        else:
            print('未找到合集信息')
            return 1

    # 5. Build config and run (single video)
    config = create_config(args_dict)

    print(BANNER.format(ver=__version__))
    print(f'  输入:     {config.input_path}')
    print(f'  输出:     {config.output_path}')
    print(f'  Whisper:  {config.model_size} / lang={config.language}')
    print(f'  AI 提取:  '
          f'{"ON  (%s)" % config.ai_model if config.enable_ai_extract else "OFF"}')
    if config.download_video:
        print(f'  视频:     ON')
    print()

    result = run_pipeline(config, progress_callback=print)

    print()
    if result.get('success'):
        print('=' * 60)
        print('[OK] 处理完成!')
        print('=' * 60)
        src = '字幕' if result.get('subtitle_used') else '转录'
        print(f'  文本来源: {src}')
        t = result.get('transcription', {})
        if t:
            print(f'  文本长度: {len(t.get("full_text", ""))} 字符')
        if result.get('run_log_path'):
            print(f'  运行日志: {result["run_log_path"]}')
        print()
        print('  输出文件:')
        labels = {
            'transcription': '转录文本',
            'extraction': 'AI 摘要',
            'full_json': '完整 JSON',
            'video': '完整视频',
        }
        for key, path in result.get('output_files', {}).items():
            if path:
                print(f'    [{labels.get(key, key)}] {path}')
        return 0
    else:
        print('=' * 60)
        print(f'[FAIL] {result.get("error", "未知错误")}')
        print('=' * 60)
        return 1


if __name__ == '__main__':
    sys.exit(main())
