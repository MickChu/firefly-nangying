# 🪲 Firefly（囊萤）

> *集知识之萤火于练囊，化为不灭之光。*

---

## 缘起

晋人车胤家贫，夏夜以练囊盛数十萤火，照书而读。晋人孙康家贫，冬夜映雪光读书。更有古人，夤夜秉烛，夙夜匪懈，唯恐光阴空逝。一豆灯火都求之不易——萤火虫的微光、雪地的反光、将尽的残烛，便是全部的照明。一字一句，靠的是肉眼硬抗，靠的是意志苦撑。

今天呢？你有明亮的屏幕、高速网络、海量的教学视频，甚至一个随时待命的 AI——它能帮你提取字幕、转写音频、整理笔记、画出重点。你不再需要「囊萤」，不再需要「秉烛」。但恰恰因为一切来得太容易，也最容易被轻视。

我们把视频开着倍速听完，把笔记丢进收藏夹吃灰，把 AI 生成的摘要当作「已经学会」。古人一夜只能读完几页书，我们一夜能刷完几十个视频，但脑子里真正留下的，未必抵得过古人一句「学而时习之」。

所以这个工具不是帮你偷懒的。它是帮你**把省下来的机械劳动时间，拿去真正地思考、咀嚼、复述、创造**。让 AI 负责「转录」与「分类」，你专注于更贵重的事——**内化**。

你不需要在寒夜里冻僵手指，也能拥有整座图书馆。你不需要捕捉萤火虫，也能拥有永不熄灭的 AI 烛光。但萤火虫的微光之所以动人，是因为那是一个人不肯向贫困低头的倔强。而你今天最大的贫困，不是缺少工具，而是缺少那份倔强。

愿你使用本工具时，心里装着囊萤、映雪、秉烛的古人。不必再受他们身体的苦，但要继承他们心志的韧。

---

## 它能做什么

将教学视频转化为可读、可查、可思考的文字内容。

```
视频/音频 → 字幕（优先） 或 语音转录 → 内容分类 → AI 精炼 → 输出
                                          ├─ 理科：保留公式 + 步骤注释
                                          ├─ 文科：去口语 + 书面化
                                          └─ 通用：标准摘要 + 要点
```

- 🎬 **多平台支持**：B站、YouTube、本地视频/音频文件
- 📝 **智能转录**：优先抓取字幕，无字幕则用 Whisper 语音识别
- 🏷️ **自动分类**：识别理科（STEM）/ 文科（人文）/ 通用内容
- 🤖 **AI 精炼**：按内容类型使用不同 Prompt，理科保留公式、文科去口语化
- 📐 **公式渲染**：LaTeX 数学公式自动转 KaTeX HTML，离线可用
- 📄 **多格式输出**：TXT / Markdown / HTML / JSON

---

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置 API Key

**方式 A：环境变量（推荐）**

```bash
# Windows PowerShell
$env:AI_API_KEY='你的Key'
$env:AI_BASE_URL='https://api.deepseek.com/v1'

# Linux / macOS
export AI_API_KEY='你的Key'
export AI_BASE_URL='https://api.deepseek.com/v1'
```

**方式 B：配置文件**

```bash
cp config.example.json config.json
# 编辑 config.json，填入你的 ai_api_key
```

### 3. 运行

```bash
# B站视频
python cli.py -i "https://www.bilibili.com/video/BVxxx" --ai-model deepseek-chat

# YouTube 视频
python cli.py -i "https://youtu.be/xxx" --ai-model deepseek-chat

# 本地视频（无需 API Key）
python cli.py -i "lecture.mp4" --no-ai

# 本地音频
python cli.py -i "recording.mp3"

# 打开图形界面
python gui.py
```

---

## 命令行参数

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `-i, --input` | *(必填)* | 视频路径或 URL |
| `-o, --output` | `./output` | 输出目录 |
| `--model` | `base` | Whisper 模型大小：tiny / base / small / medium / large |
| `--language` | `auto` | 语言：zh / en / auto |
| `--format` | `all` | 输出格式：txt / md / json / all |
| `--no-ai` | 关闭 | 禁用 AI 精炼（仅转录） |
| `--ai-model` | `gpt-4o` | AI 模型名称 |
| `--ai-api-key` | — | API Key（也可用环境变量） |
| `--ai-base-url` | `https://api.openai.com/v1` | API 地址 |
| `--no-timestamps` | 关闭 | 禁用时间戳 |
| `-v, --verbose` | 关闭 | 详细输出 |
| `--download-video` | 关闭 | 同时下载完整视频 |
| `--keep-audio` | 关闭 | 保留中间音频文件 |
| `--subs-only` | 关闭 | 仅用字幕，无则报错 |
| `--classifier` | `auto` | 分类器：auto / keyword / text2vec |
| `--category` | — | 手动指定类型：stem / humanities / general |
| `--model-path` | — | 本地 Whisper 模型路径 |
| `--hf-mirror` | — | HuggingFace 镜像地址 |

---

## 项目架构

```
囊萤/
├── cli.py                    # CLI 入口（纯调度层，不写逻辑）
├── gui.py                    # Tkinter 图形界面（纯渲染层）
├── pipeline.py               # 核心流水线编排
├── config.py                 # 统一配置（AppConfig + 常量 + Prompt）
├── downloader.py             # 字幕/音频/视频下载（yt-dlp + B站API）
├── audio.py                  # ffmpeg 音频提取
├── transcriber.py            # faster-whisper 语音转文字
├── content_classifier.py     # 内容分类器（关键词 + text2vec）
├── ai_extractor.py           # AI 精炼（三套 Prompt，支持 LaTeX）
├── output.py                 # 多格式输出（TXT/MD/HTML/JSON）
├── utils.py                  # 公共工具函数
├── katex/                    # KaTeX 离线渲染包（零网络依赖）
├── config.example.json       # 配置文件模板
├── requirements.txt
├── README.md                 # 英文文档
├── README_CN.md              # 中文文档（本文件）
├── CLAUDE.md                 # AI 代理开发指南
└── 劝学.md                   # 项目哲学
```

### 设计原则

1. **测试只用 CLI。** `python cli.py -i ...`，禁止散落临时测试脚本。
2. **CLI/GUI 是纯调度层。** 不含独立业务逻辑，所有核心逻辑在功能模块中。
3. **CLI 和 GUI 功能同步。** 新增参数必须双端同时暴露。

---

## 技术栈

| 功能 | 技术 | 说明 |
|------|------|------|
| 语音识别 | faster-whisper | CPU 可用，base 模型 145MB |
| 视频下载 | yt-dlp | 支持 B站 / YouTube / 本地文件 |
| 音频处理 | ffmpeg | 提取为 16kHz mono WAV |
| AI 精炼 | OpenAI SDK | 兼容 DeepSeek / Ollama 等 |
| 内容分类 | 关键词启发式 | 零依赖，置信度 ≥ 0.75 |
| 公式渲染 | KaTeX | 自包含离线包，HTML 零网络依赖 |
| GUI | Tkinter | Python 内置，零额外依赖 |

---

## 输出示例

```
output/
└── 2026-05-26/
    ├── 精炼_【物理试卷】2025江苏卷选择题.md    # AI 精炼笔记
    ├── 转录_【物理试卷】2025江苏卷选择题.txt   # 原始转录
    ├── 完整_【物理试卷】2025江苏卷选择题.json  # 完整数据
    └── 【物理试卷】2025江苏卷选择题.html        # KaTeX 渲染
```

---

## 环境要求

- Python 3.10+
- ffmpeg（音频处理）
- Whisper 模型（首次运行自动下载，或手动放到 `--model-path`）

⚠️ **国内用户注意**：HuggingFace 被墙，建议用 `--model-path` 指向已下载的模型目录。

---

## 路线图

### v0.4（计划中）
- [ ] text2vec 语义分类（替代关键词方案）
- [ ] AI 流式输出
- [ ] 批量文件并发处理
- [ ] 说话人分离（whisperX diarization）

### v0.5+
- [ ] 摘要深度分级（标题级 / 段落级 / 完整注释级）
- [ ] PDF 导出（带公式）
- [ ] Anki 卡片导出
- [ ] Ollama 本地 LLM 集成
- [ ] Web UI（Streamlit / Gradio）

### v1.0+
- [ ] 画面关键帧识别 + 视觉模型分析
- [ ] 知识图谱构建
- [ ] 间隔复习系统

---

## 开源协议

MIT License — 详见 [LICENSE](LICENSE)

---

*囊萤夜读，非取其明，取其志也。*
