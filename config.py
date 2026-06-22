"""Configuration management for video_text_extractor.

AppConfig is the single source of truth for all pipeline parameters.
Used by both CLI and GUI.
"""

from pathlib import Path
from pydantic import BaseModel, Field


class AppConfig(BaseModel):
    """App configuration — shared between CLI & GUI."""

    # ── Input ───────────────────────────────────────────────────────────
    input_path: str = ''

    # ── Output ──────────────────────────────────────────────────────────
    output_dir: str = './output'
    temp_dir: str = './temp'

    # ── Whisper ─────────────────────────────────────────────────────────
    model_size: str = 'base'         # tiny|base|small|medium|large
    language: str = 'auto'           # zh|en|auto
    device: str = 'auto'             # cpu|cuda|auto
    compute_type: str = 'auto'       # auto|int8|float16|int8_float16
    beam_size: int = 5
    best_of: int = 5

    # ── Output format ───────────────────────────────────────────────────
    output_format: str = 'all'       # txt|md|json|all
    enable_timestamps: bool = True

    # ── AI extraction ───────────────────────────────────────────────────
    enable_ai_extract: bool = True
    ai_model: str = 'gpt-4o'
    ai_api_key: str = Field(default='', exclude=True)
    ai_base_url: str = 'https://api.openai.com/v1'
    ai_temperature: float = 0.3
    ai_max_tokens: int = 2000

    # ── Download options (v0.2) ─────────────────────────────────────────
    download_video: bool = False     # Also download full video
    keep_audio: bool = False         # Keep intermediate audio files
    subs_only: bool = False           # Only use subtitles, fail if none
    hf_endpoint: str = ''             # HuggingFace mirror URL
    model_path: str = ''              # Local pre-downloaded model path

    # ── Content classifier (v0.3) ─────────────────────────────────────
    classifier_backend: str = 'auto'  # auto | keyword | text2vec
    category_override: str = ''       # Manually override category (stem|humanities|general)

    # ── Misc ────────────────────────────────────────────────────────────
    verbose: bool = False

    # ── Properties ──────────────────────────────────────────────────────
    @property
    def output_path(self) -> Path:
        return Path(self.output_dir).resolve()

    @property
    def temp_path(self) -> Path:
        return Path(self.temp_dir).resolve()


# ── Constants ───────────────────────────────────────────────────────────────

# Default AI extraction prompt
DEFAULT_EXTRACTION_PROMPT = """你是一个专业的内容分析助手。请分析以下视频转录文本，返回 JSON:

{
  "summary": "200字以内的中文摘要（保留关键术语）",
  "key_points": ["要点1", "要点2", ...],
  "topics": ["主题标签1", "主题标签2", ...],
  "needs_visual_review": true/false,
  "visual_hint": "如果 needs_visual_review 为 true，说明原因（涉及公式/图表/代码/演示等）"
}

规则：
1. summary 保留原文中的关键术语、公式符号、数据
2. key_points 提取 5-10 个最重要的信息点
3. topics 用简短标签标注内容主题
4. 如果内容涉及以下任一情况，needs_visual_review 为 true：
   - 数学公式推导
   - 物理/化学实验演示
   - 编程代码展示
   - 图表/数据可视化
   - 操作步骤演示
   - 需要看画面才能理解的任何内容
5. 回复只包含 JSON，不要加 markdown 代码块标记。

转录文本：
{text}"""

# Supported file formats
SUPPORTED_VIDEO_FORMATS = (
    '.mp4', '.avi', '.mkv', '.mov', '.webm', '.flv', '.wmv'
)
SUPPORTED_AUDIO_FORMATS = (
    '.mp3', '.wav', '.m4a', '.aac', '.flac', '.ogg'
)

# Whisper model size mapping
MODEL_SIZE_MAP = {
    'tiny':   'tiny',
    'base':   'base',
    'small':  'small',
    'medium': 'medium',
    'large':  'large-v3',
}
