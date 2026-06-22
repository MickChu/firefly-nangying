"""Extract key information from transcripts using AI (OpenAI-compatible API).

Supports category-aware extraction:
  - stem: preserve formulas, add annotations, keep problem-solving flow
  - humanities: remove filler words, simplify expressions, extract arguments
  - general: standard summarization + key points

Category is auto-detected by content_classifier or manually specified.
"""

import json
import os
from typing import Optional


# ── Category-specific extraction prompts ─────────────────────────────────────

PROMPT_STEM = """你是一位理科教学助教。请分析以下视频转录文本（物理/数学/化学/编程类讲题内容），输出 JSON。

要求：
1. **公式 LaTeX**：所有数学公式、物理量必须使用 LaTeX 格式，用 $ 包围行内公式，$$ 包围独立公式。例如：
   - 行内：$F - mg\\sin\\theta - \\mu mg\\cos\\theta = ma$
   - 独立：$$v_A' = \\frac{m - M}{m + M} v_B$$
   - 物理量用下标：$v_A$, $v_B$, $\\mu_1$, $\\theta$
   - 分式用 \\frac{}{}，根号用 \\sqrt{}，希腊字母用 \\theta, \\mu, \\Delta
2. **步骤注释**：在关键解题步骤后添加简短注释，格式：【注：解释这一步的原理】
3. **逻辑链**：保持解题逻辑连贯，不要打乱步骤顺序。
4. **选项标记**：如果有 ABCD 选项分析，保留完整标记。
5. **画面提示**：如果内容涉及图表、坐标系、电路图等，needs_visual_review 设为 true。

输出 JSON 结构：
{
  "summary": "200字以内的中文摘要，保留关键公式（LaTeX格式）",
  "key_points": ["解题要点1", "要点2", ...] (5-10条),
  "topics": ["主题标签1", "主题标签2", ...],
  "annotated_transcript": "带注释整理后的文本（LaTeX公式+步骤注释，去口语废话）",
  "needs_visual_review": true/false,
  "visual_hint": "说明哪部分需要看画面"
}

回复只包含 JSON，不要加 markdown 代码块标记。"""

PROMPT_HUMANITIES = """你是一位文科编辑助手。请分析以下视频转录文本（历史/政治/语文/哲学等人文类内容），输出 JSON。

要求：
1. **去口语化**：删除口语填充词（那个、就是说、然后呢、对吧、嗯、啊、这个嘛...），将口语转书面语。
2. **精简重复**：合并重复论述，保留核心论点和论据。
3. **保留引用**：原文引用的诗句、名言、文献名原样保留。
4. **逻辑结构**：按「背景→论点→论据→结论」的框架整理。

输出 JSON 结构：
{
  "summary": "200字以内的中文摘要",
  "key_points": ["核心论点1", "论点2", ...] (5-10条),
  "topics": ["主题标签1", "主题标签2", ...],
  "refined_text": "精简书面化后的文本（去口语/去重复/结构化）",
  "needs_visual_review": true/false,
  "visual_hint": "说明哪部分需要看画面（如地图、图表等）"
}

回复只包含 JSON，不要加 markdown 代码块标记。"""

PROMPT_GENERAL = """你是一个专业的内容分析助手。请分析以下视频转录文本，输出 JSON。

要求：
1. **标准摘要**：200字以内的中文摘要，保留关键术语。
2. **要点提取**：5-10个最重要的信息点。
3. **主题标签**：用简短标签标注内容主题。
4. **画面判断**：如果涉及图表、演示、代码等需要画面配合的内容，needs_visual_review 为 true。

输出 JSON 结构：
{
  "summary": "200字以内的中文摘要",
  "key_points": ["要点1", "要点2", ...],
  "topics": ["主题标签1", "主题标签2", ...],
  "needs_visual_review": true/false,
  "visual_hint": "说明哪部分需要看画面"
}

回复只包含 JSON，不要加 markdown 代码块标记。"""

# ── English prompts ─────────────────────────────────────────────────────────

PROMPT_STEM_EN = """You are a STEM teaching assistant. Analyze the following lecture transcript (physics, mathematics, chemistry, programming, or engineering), output JSON.

Requirements:
1. **LaTeX formulas**: All mathematical expressions must use LaTeX format. Inline: $F = ma$, block: $$\\int_a^b f(x)dx$$
2. **Step annotations**: Add brief annotations after key steps to explain the reasoning.
3. **Logical flow**: Keep the problem-solving chain coherent; do not reorder steps.
4. **Option analysis**: If analyzing multiple-choice options (A/B/C/D), preserve them.
5. **Visual cues**: If the content involves diagrams, graphs, or visual aids, set needs_visual_review to true.

Output JSON structure:
{
  "summary": "200-word summary in English, keeping key formulas (LaTeX)",
  "key_points": ["Key point 1", "Point 2", ...] (5-10 items),
  "topics": ["topic tag 1", "topic tag 2", ...],
  "annotated_transcript": "Annotated transcript (LaTeX formulas + step annotations, cleaned)",
  "needs_visual_review": true/false,
  "visual_hint": "Description of what needs visual inspection"
}

Reply with JSON only, no markdown code block markers."""

PROMPT_HUMANITIES_EN = """You are a humanities editor. Analyze the following transcript (history, political science, literature, philosophy, etc.), output JSON.

Requirements:
1. **Clean**: Remove filler words (um, like, you know, basically, actually...), convert spoken to written English.
2. **Condense**: Merge repetitive statements, keep core arguments and evidence.
3. **Preserve quotes**: Keep direct quotes, citations, and referenced works exactly as stated.
4. **Structure**: Organize by context -> argument -> evidence -> conclusion.

Output JSON structure:
{
  "summary": "200-word summary in English",
  "key_points": ["Core argument 1", "Argument 2", ...] (5-10 items),
  "topics": ["topic tag 1", "topic tag 2", ...],
  "refined_text": "Clean, structured text (no filler, de-repetition)",
  "needs_visual_review": true/false,
  "visual_hint": "Description of what needs visual inspection"
}

Reply with JSON only, no markdown code block markers."""

PROMPT_GENERAL_EN = """You are a professional content analysis assistant. Analyze the following transcript, output JSON.

Requirements:
1. **Summary**: 200-word English summary, keep key terminology.
2. **Key points**: 5-10 most important takeaways.
3. **Topic tags**: Short tags for content categorization.
4. **Visual check**: If content involves charts, demonstrations, or code that needs visual inspection, set needs_visual_review to true.

Output JSON structure:
{
  "summary": "200-word English summary",
  "key_points": ["Key point 1", "Key point 2", ...],
  "topics": ["topic tag 1", "topic tag 2", ...],
  "needs_visual_review": true/false,
  "visual_hint": "Description of what needs visual inspection"
}

Reply with JSON only, no markdown code block markers."""

PROMPT_MAP = {
    'stem':       PROMPT_STEM,
    'humanities': PROMPT_HUMANITIES,
    'general':    PROMPT_GENERAL,
    'stem_en':    PROMPT_STEM_EN,
    'humanities_en': PROMPT_HUMANITIES_EN,
    'general_en': PROMPT_GENERAL_EN,
}


EN_CATEGORIES = {
    'stem':       'stem_en',
    'humanities': 'humanities_en',
    'general':    'general_en',
}


def get_category_prompt(category: str, language: str = 'zh') -> str:
    """Get the extraction prompt for a category, language-adaptive.

    Args:
        category: 'stem' | 'humanities' | 'general'
        language: 'zh' | 'en' — detected language from Whisper

    Returns:
        The appropriate prompt string.
    """
    if language and language.startswith('en'):
        en_key = EN_CATEGORIES.get(category, 'general_en')
        return PROMPT_MAP.get(en_key, PROMPT_GENERAL_EN)
    return PROMPT_MAP.get(category, PROMPT_GENERAL)


def get_category_label(category: str) -> str:
    """Get human-readable label for a category."""
    labels = {
        'stem':       '理科讲题',
        'humanities': '文科论述',
        'general':    '通用教程',
    }
    return labels.get(category, '通用教程')


# ── InfoExtractor ────────────────────────────────────────────────────────────


class InfoExtractor:
    """AI-powered transcript analyser with category-aware extraction.

    Supports any OpenAI-compatible API: OpenAI, DeepSeek, Ollama, etc.
    """

    def __init__(self, api_key: str = None, base_url: str = None,
                 model: str = 'gpt-4o', temperature: float = 0.3,
                 max_tokens: int = 2000):
        """Initialize AI extractor.

        Args:
            api_key: API key (env AI_API_KEY by default).
            base_url: API endpoint (env AI_BASE_URL by default).
            model: Model name.
            temperature: 0.0-2.0, lower = more consistent.
            max_tokens: Max output length.
        """
        self.api_key = api_key or os.environ.get('AI_API_KEY', '')
        self.base_url = base_url or os.environ.get(
            'AI_BASE_URL', 'https://api.openai.com/v1'
        )
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens

    def extract(self, text: str, category: str = 'general',
                prompt: str = None, progress_callback=None) -> dict:
        """Extract structured info from transcript using category-aware prompts.

        Args:
            text: Full transcript text.
            category: 'stem' | 'humanities' | 'general' — determines prompt style.
            prompt: Custom system prompt (overrides category prompt).
            progress_callback: Optional fn(msg: str).

        Returns:
            {
                'summary': '...',
                'key_points': ['...', ...],
                'topics': ['...', ...],
                'needs_visual_review': True/False,
                'visual_hint': '...',
                'annotated_transcript': '...',  # stem only
                'refined_text': '...',          # humanities only
            }
        """
        if not self.api_key:
            raise RuntimeError(
                'AI API Key 未设置。\n'
                'CLI: --ai-api-key sk-xxx\n'
                '环境变量: set AI_API_KEY=sk-xxx'
            )

        try:
            from openai import OpenAI
        except ImportError:
            raise RuntimeError(
                'openai not installed. Run: pip install openai'
            )

        category_label = get_category_label(category)

        if progress_callback:
            progress_callback(
                f'AI 正在分析... (模型: {self.model}, 模式: {category_label})'
            )

        system_prompt = prompt or get_category_prompt(category)

        client = OpenAI(
            api_key=self.api_key,
            base_url=self.base_url,
        )

        # Truncate text if too long
        max_input_chars = 30000
        if len(text) > max_input_chars:
            text = text[:max_input_chars] + '...(truncated)'
            if progress_callback:
                progress_callback(f'文本过长，已截断至 {max_input_chars} 字符')

        # Ensure clean UTF-8, replace problematic chars
        text = text.encode('utf-8', errors='replace').decode('utf-8')

        try:
            response = client.chat.completions.create(
                model=self.model,
                messages=[
                    {'role': 'system', 'content': system_prompt},
                    {'role': 'user', 'content': text},
                ],
                temperature=self.temperature,
                max_tokens=self.max_tokens,
            )
        except Exception as e:
            raise RuntimeError(f'AI API 调用失败: {e}')

        raw_response = response.choices[0].message.content

        if progress_callback:
            progress_callback('AI 分析完成，正在解析结果...')

        result = _parse_response(raw_response, category)

        if progress_callback:
            points_count = len(result.get('key_points', []))
            topics_str = ', '.join(result.get('topics', []))
            extra = ''
            if category == 'stem':
                ann_len = len(result.get('annotated_transcript', ''))
                extra = f' | 注释文本: {ann_len} 字'
            elif category == 'humanities':
                ref_len = len(result.get('refined_text', ''))
                extra = f' | 精炼文本: {ref_len} 字'
            visual = '[!] 需要画面' if result.get('needs_visual_review') else '[OK] 纯文本'
            progress_callback(
                f'分类: {category_label} | 摘要: {len(result.get("summary", ""))} 字 | '
                f'要点: {points_count} 条 | 主题: {topics_str} | '
                f'{visual}{extra}'
            )

        return result


def _parse_response(response: str, category: str = 'general') -> dict:
    """Parse AI JSON response, handling common formatting issues."""
    default = {
        'summary': '',
        'key_points': [],
        'topics': [],
        'needs_visual_review': False,
        'visual_hint': '',
    }
    if category == 'stem':
        default['annotated_transcript'] = ''
    if category == 'humanities':
        default['refined_text'] = ''

    text = response.strip()

    # Remove markdown code fences
    if text.startswith('```'):
        lines = text.split('\n')
        if lines[0].startswith('```'):
            lines = lines[1:]
        if lines and lines[-1].strip() == '```':
            lines = lines[:-1]
        text = '\n'.join(lines).strip()

    # Find JSON bounds
    start = text.find('{')
    end = text.rfind('}')
    if start != -1 and end != -1:
        text = text[start:end + 1]

    try:
        data = json.loads(text)
        result = {**default, **data}
        for key in ('key_points', 'topics'):
            if not isinstance(result.get(key), list):
                result[key] = []
        if not isinstance(result.get('needs_visual_review'), bool):
            result['needs_visual_review'] = False
        return result
    except json.JSONDecodeError:
        return {**default, 'summary': response[:500]}


def parse_extraction_response(response: str) -> dict:
    """Public API for parsing extraction responses (backwards compat)."""
    return _parse_response(response)
