"""Output module — save transcription, extraction, and full results.

Output structure:
  output_dir/
    {project_name}/
      转录.txt
      精炼.md
      完整.json
"""

import json
from datetime import datetime
from pathlib import Path

from utils import safe_filename


def _project_dir(output_dir: str, project_name: str = '默认') -> Path:
    """Get/Create project subdirectory: output_dir/{project_name}/"""
    name = safe_filename(project_name) if project_name else '默认'
    d = Path(output_dir) / name
    d.mkdir(parents=True, exist_ok=True)
    return d


def save_transcription(transcription: dict, output_dir: str,
                       topic: str = '',
                       include_timestamps: bool = True) -> str:
    """Save transcription to a .txt file.

    Args:
        transcription: Result from Transcriber.transcribe().
        output_dir: Root output directory.
        topic: Topic/title — used as project folder name.
        include_timestamps: Whether to include segment timestamps.

    Returns:
        Path to saved file.
    """
    d = _project_dir(output_dir, project_name=topic)
    filepath = d / '转录.txt'

    lines = []
    lines.append(f'转录文本: {topic or "未知"}')
    lines.append(f'语言: {transcription.get("language", "?")}')
    lines.append(f'时长: {transcription.get("duration", 0):.0f} 秒')
    lines.append(f'生成时间: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}')
    lines.append('')

    if include_timestamps and transcription.get('segments'):
        for seg in transcription['segments']:
            start = _fmt_time(seg.get('start', 0))
            text = seg.get('text', '')
            lines.append(f'[{start}] {text}')
    else:
        lines.append(transcription.get('full_text', ''))

    filepath.write_text('\n'.join(lines), encoding='utf-8')
    return str(filepath)


def save_extraction(extraction: dict, video_title: str,
                    output_dir: str, category: str = 'general',
                    topic: str = '') -> str:
    """Save AI extraction as a Markdown file.

    Args:
        extraction: Result from InfoExtractor.extract().
        video_title: Original video title (for the header).
        output_dir: Root output directory.
        category: Content category for header display.
        topic: Topic for project folder name (uses video_title if empty).

    Returns:
        Path to saved .md file.
    """
    project_name = topic or video_title or '默认'
    d = _project_dir(output_dir, project_name=project_name)
    filepath = d / '精炼.md'

    lines = []

    # Category badge
    from ai_extractor import get_category_label
    cat_label = get_category_label(category)

    # Header
    lines.append(f'# {video_title or "视频内容摘要"}')
    lines.append('')
    lines.append(f'> 内容类型: {cat_label}')
    lines.append(f'> 生成时间: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}')
    lines.append('')

    # Visual review warning
    if extraction.get('needs_visual_review'):
        hint = extraction.get('visual_hint', '')
        lines.append('> [!] **建议观看原视频**')
        lines.append(f'> {hint}')
        lines.append('')

    # Summary
    lines.append('## 摘要')
    lines.append('')
    lines.append(extraction.get('summary', '（无摘要）'))
    lines.append('')

    # Key points
    points = extraction.get('key_points', [])
    if points:
        lines.append('## 关键要点')
        lines.append('')
        for i, point in enumerate(points, 1):
            lines.append(f'{i}. {point}')
        lines.append('')

    # Topics
    topics_list = extraction.get('topics', [])
    if topics_list:
        lines.append('## 主题标签')
        lines.append('')
        tags = ' '.join(f'`{t}`' for t in topics_list)
        lines.append(tags)
        lines.append('')

    # Category-specific extra sections
    if category == 'stem' and extraction.get('annotated_transcript'):
        lines.append('---')
        lines.append('')
        lines.append('## 带注释整理')
        lines.append('')
        lines.append(extraction['annotated_transcript'])
        lines.append('')
    elif category == 'humanities' and extraction.get('refined_text'):
        lines.append('---')
        lines.append('')
        lines.append('## 精炼文本')
        lines.append('')
        lines.append(extraction['refined_text'])
        lines.append('')

    filepath.write_text('\n'.join(lines), encoding='utf-8')
    return str(filepath)


def save_html(extraction: dict, video_title: str,
              output_dir: str, category: str = 'general',
              topic: str = '') -> str:
    """Generate a self-contained HTML file with KaTeX math rendering.

    Useful for STEM content where LaTeX formulas need to be visually rendered.
    Opens in any browser, no server needed.

    Args:
        extraction: Result from InfoExtractor.extract().
        video_title: Original video title.
        output_dir: Root output directory.
        category: Content category.
        topic: Topic for project folder name.

    Returns:
        Path to saved .html file.
    """
    project_name = topic or video_title or '默认'
    d = _project_dir(output_dir, project_name=project_name)
    filepath = d / f'精炼.html'

    from ai_extractor import get_category_label
    cat_label = get_category_label(category)

    # Pick the main content block
    if category == 'stem':
        body_md = extraction.get('annotated_transcript', '')
    elif category == 'humanities':
        body_md = extraction.get('refined_text', '')
    else:
        body_md = extraction.get('summary', '')

    # Escape backslashes and backticks for JS string
    body_escaped = body_md.replace('\\', '\\\\').replace('`', '\\`')
    summary_escaped = extraction.get('summary', '').replace(
        '\\', '\\\\'
    ).replace('`', '\\`')

    points_html = ''.join(
        f'<li>{p}</li>' for p in extraction.get('key_points', [])
    )
    topics_html = ', '.join(extraction.get('topics', []))
    visual_html = ''
    if extraction.get('needs_visual_review'):
        visual_html = (
            f'<div class="visual-warn">'
            f'[!] 建议观看原视频：{extraction.get("visual_hint", "")}'
            f'</div>'
        )

    html = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{video_title} - Firefly</title>
<link rel="stylesheet" href="../../katex/katex.bundle.css">
<script src="../../katex/katex.bundle.js"></script>
<script src="../../katex/auto-render.bundle.js"></script>
<style>
  body {{
    max-width: 800px; margin: 40px auto; padding: 0 20px;
    font-family: -apple-system, "Noto Sans SC", sans-serif;
    line-height: 1.8; color: #333;
  }}
  h1 {{ font-size: 1.6em; border-bottom: 2px solid #eee; padding-bottom: 8px; }}
  h2 {{ font-size: 1.2em; margin-top: 28px; color: #555; }}
  .meta {{ color: #888; font-size: 0.9em; margin-bottom: 20px; }}
  .visual-warn {{
    background: #fff3cd; border-left: 4px solid #ffc107;
    padding: 12px 16px; margin: 16px 0; border-radius: 4px;
  }}
  .content {{ margin-top: 24px; }}
  .content p {{ margin: 12px 0; }}
  ul {{ padding-left: 24px; }}
  li {{ margin: 6px 0; }}
  .katex-display {{ margin: 16px 0; }}
  .topics {{ margin-top: 12px; }}
  .topics span {{
    display: inline-block; background: #e8f0fe; color: #1a73e8;
    padding: 2px 10px; margin: 2px 4px; border-radius: 12px;
    font-size: 0.85em;
  }}
</style>
</head>
<body>

<h1>{video_title}</h1>
<div class="meta">
  内容类型: {cat_label} &nbsp;|&nbsp;
  生成时间: {datetime.now().strftime("%Y-%m-%d %H:%M")}
</div>

{visual_html}

<h2>摘要</h2>
<div class="content" id="summary">{summary_escaped}</div>

<h2>关键要点</h2>
<ul>{points_html}</ul>

<div class="topics">
  <strong>主题：</strong>
  {"".join(f'<span>{t}</span>' for t in extraction.get("topics", []))}
</div>

<h2>详细内容</h2>
<div class="content" id="main">{body_escaped}</div>

<script>
  renderMathInElement(document.getElementById("summary"), {{
    delimiters: [
      {{left: "$$", right: "$$", display: true}},
      {{left: "$", right: "$", display: false}},
    ]
  }});
  renderMathInElement(document.getElementById("main"), {{
    delimiters: [
      {{left: "$$", right: "$$", display: true}},
      {{left: "$", right: "$", display: false}},
    ]
  }});
</script>

</body>
</html>'''

    filepath.write_text(html, encoding='utf-8')
    return str(filepath)


def save_full_result(result: dict, output_dir: str,
                     topic: str = '') -> str:
    """Save complete pipeline result as JSON.

    Args:
        result: Full result from run_pipeline().
        output_dir: Root output directory.
        topic: Topic for project folder name.

    Returns:
        Path to saved .json file.
    """
    d = _project_dir(output_dir, project_name=topic or '默认')
    filepath = d / '完整.json'

    clean = _make_serializable(result)

    filepath.write_text(
        json.dumps(clean, ensure_ascii=False, indent=2),
        encoding='utf-8',
    )
    return str(filepath)


def generate_output_filename(prefix: str, ext: str,
                             output_dir: str,
                             project_name: str = '默认') -> Path:
    """Generate filename in project subdirectory.

    Args:
        prefix: e.g. 'transcription'.
        ext: e.g. 'txt' (no dot).
        output_dir: Root output directory.
        project_name: Project folder name.

    Returns:
        Full Path.
    """
    d = _project_dir(output_dir, project_name=project_name)
    return d / f'{safe_filename(prefix)}.{ext}'


# ── Internal helpers ──────────────────────────────────────────────────────────

def _fmt_time(seconds: float) -> str:
    """Seconds → [HH:]MM:SS."""
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    if h > 0:
        return f'{h:02d}:{m:02d}:{s:02d}'
    return f'{m:02d}:{s:02d}'


def _make_serializable(obj):
    """Recursively convert object to JSON-serializable form."""
    if isinstance(obj, dict):
        return {k: _make_serializable(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [_make_serializable(v) for v in obj]
    elif isinstance(obj, Path):
        return str(obj)
    elif hasattr(obj, '__dict__'):
        return str(obj)
    return obj
