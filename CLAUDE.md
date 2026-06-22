# CLAUDE.md — Firefly（囊萤）

> AI agent instructions for working with this codebase.
> Read this before touching any code.

---

## Project Identity

- **Name:** Firefly（囊萤）
- **Purpose:** Extract and refine knowledge from educational videos
- **Pipeline:** Video → Subtitles/Transcription → Content Classification → AI Refinement → Output
- **Version:** v0.3.0

---

## Project Structure

```
囊萤/
├── cli.py              # CLI entry point — pure dispatch layer
├── gui.py              # Tkinter GUI — pure rendering layer
├── pipeline.py         # Core orchestration (run_pipeline)
├── config.py           # AppConfig (Pydantic) + constants + prompts
├── downloader.py       # yt-dlp + B站 API + YouTube transcript
├── audio.py            # ffmpeg audio extraction
├── transcriber.py      # faster-whisper transcription
├── content_classifier.py  # Keyword heuristic (plan A) + text2vec (plan B)
├── ai_extractor.py     # AI refinement (3 prompts: STEM/Humanities/General)
├── output.py           # TXT / MD / HTML / JSON output
├── utils.py            # Shared utilities
├── katex/              # Offline KaTeX bundle (zero network dependency)
├── config.example.json # Config template (no real keys)
├── requirements.txt
├── README.md
├── README_CN.md
└── 劝学.md
```

---

## Architecture Rules (HARD)

1. **CLI/GUI are pure dispatch layers.** No business logic in `cli.py` or `gui.py`. All logic lives in the flat modules.

2. **CLI and GUI must stay in sync.** Every new parameter must be exposed in BOTH interfaces. `config.py:AppConfig` is the single source of truth for defaults.

3. **Test only via CLI.** Run `python cli.py -i ...` for testing. NEVER create standalone test scripts.

4. **No unnecessary new files.** Before creating a new `.py` module, ask: can this go in an existing module?

---

## How to Run

```bash
# Install
pip install -r requirements.txt

# CLI — online video
$env:AI_API_KEY='sk-xxx'
$env:AI_BASE_URL='https://api.deepseek.com/v1'
python cli.py -i "https://www.bilibili.com/video/BVxxx" --ai-model deepseek-chat

# CLI — local file (no API key needed)
python cli.py -i "lecture.mp4" --no-ai

# GUI
python gui.py
```

---

## Key Parameters

| Param | Default | Notes |
|-------|---------|-------|
| `--model` | `base` | Whisper: tiny/base/small/medium/large |
| `--language` | `auto` | zh/en/auto |
| `--format` | `all` | txt/md/json/all |
| `--no-ai` | off | Skip AI refinement |
| `--classifier` | `auto` | auto/keyword/text2vec |
| `--category` | `` | Manually set: stem/humanities/general |
| `--model-path` | `` | Local Whisper model path |
| `--subs-only` | off | Use subtitles only, fail if none |
| `--download-video` | off | Also download full video |
| `--keep-audio` | off | Keep intermediate audio files |

---

## Config

API keys go in `config.json` (template: `config.example.json`). Alternatively, use environment variables `AI_API_KEY` and `AI_BASE_URL`.

**Never commit `config.json` with real keys.** It is `.gitignore`d.

---

## Dependencies

```
faster-whisper>=1.0.0
yt-dlp>=2024.1.0
openai>=1.0.0
youtube-transcript-api>=0.6.0
pydantic>=2.0.0
requests>=2.31.0
```

---

## Content Classification

Two backends, selected by `--classifier`:

- **keyword** (plan A, current default): Rule-based keyword matching. Zero dependencies. Confidence ≥ 0.75 for STEM detection.
- **text2vec** (plan B, future): Embedding-based semantic classification using `shibing624/text2vec`. Not yet implemented.

Categories: `stem` (理科), `humanities` (文科), `general` (通用).

---

## AI Refinement Prompts

Three category-specific prompts in `config.py`:

- **STEM:** Preserve formulas/math notation, add step-by-step annotations, use `$...$` for LaTeX.
- **Humanities:** Remove filler words, formalize spoken language into written style.
- **General:** Standard summarization with key points.

---

## Output Structure

```
output/
├── YYYY-MM-DD/
│   ├── 精炼_<title>.md        # AI-refined markdown
│   ├── 转录_<title>.txt       # Raw transcription
│   ├── 完整_<title>.json      # Full data (transcript + AI response)
│   └── <title>.html           # Rendered with KaTeX (if applicable)
```

---

## Known Limitations

- HuggingFace blocked in China — model must be pre-downloaded via `--model-path`
- YouTube blocked in China — `youtube-transcript-api` unavailable
- B站 yt-dlp extractors occasionally break due to anti-scraping updates
- B站 AI subtitles not enabled on most videos; manual subtitles preferred
- `hf-mirror.com` API returns 403 (direct file download works)
