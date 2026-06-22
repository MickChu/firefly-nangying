# 🪲 Firefly（囊萤）

> *Catch scattered fireflies of knowledge from videos, turn them into light.*

---

晋人车胤家贫，夏夜以练囊盛数十萤火，照书而读。晋人孙康家贫，冬夜映雪光读书。更有古人，夤夜秉烛，夙夜匪懈，唯恐光阴空逝。一豆灯火都求之不易——萤火虫的微光、雪地的反光、将尽的残烛，便是全部的照明。一字一句，靠的是肉眼硬抗，靠的是意志苦撑。

今天呢？你有明亮的屏幕、高速网络、海量的教学视频，甚至一个随时待命的 AI——它能帮你提取字幕、转写音频、整理笔记、画出重点。你不再需要「囊萤」，不再需要「秉烛」。但恰恰因为一切来得太容易，也最容易被轻视。

我们把视频开着倍速听完，把笔记丢进收藏夹吃灰，把 AI 生成的摘要当作「已经学会」。古人一夜只能读完几页书，我们一夜能刷完几十个视频，但脑子里真正留下的，未必抵得过古人一句「学而时习之」。

所以这个工具不是帮你偷懒的。它是帮你**把省下来的机械劳动时间，拿去真正地思考、咀嚼、复述、创造**。让 AI 负责「转录」与「分类」，你专注于更贵重的事——**内化**。

你不需要在寒夜里冻僵手指，也能拥有整座图书馆。你不需要捕捉萤火虫，也能拥有永不熄灭的 AI 烛光。但萤火虫的微光之所以动人，是因为那是一个人不肯向贫困低头的倔强。而你今天最大的贫困，不是缺少工具，而是缺少那份倔强。

愿你使用本工具时，心里装着囊萤、映雪、秉烛的古人。不必再受他们身体的苦，但要继承他们心志的韧。

---

## 它做什么

把教学视频变成可读、可查、可思考的文字内容。

```
视频/音频 → 字幕（优先）或 语音转录 → 内容分类 → AI 精炼 → 输出
                                      ├─ 理科：保留公式 + 步骤注释
                                      ├─ 文科：去口语 + 书面化
                                      └─ 通用：标准摘要 + 要点
```

## 快速开始

```bash
# 1. 安装依赖
pip install -r requirements.txt

# 2. 配置 API Key
# 方式 A：环境变量
set AI_API_KEY=sk-your-key
set AI_BASE_URL=https://api.deepseek.com/v1
# 方式 B：配置文件
cp config.example.json config.json  # 编辑填入你的 Key

# 3. 运行
python cli.py -i "https://www.bilibili.com/video/BVxxx" --ai-model deepseek-chat

# 本地视频（无需 API Key）
python cli.py -i "lecture.mp4" --no-ai

# 打开 GUI
python gui.py
```

## CLI 参数

```
-i, --input        视频路径或 URL（必填）
-o, --output       输出目录（默认 ./output）
--model            Whisper 模型: tiny|base|small|medium|large
--language         语言代码: zh|en|auto
--format           输出格式: txt|md|json|all
--no-ai            禁用 AI 精炼
--ai-model         模型名称（默认 gpt-4o）
--ai-api-key       API Key
--ai-base-url      API Base URL
--no-timestamps    禁用时间戳
-v, --verbose      详细输出

--download-video   同时下载完整视频（公式/图表类需看画面时用）
--keep-audio       保留中间音频文件
--subs-only        仅用字幕，无则报错

--classifier       分类器后端: auto|keyword|text2vec
--category         手动指定内容类型: stem|humanities|general
--model-path       本地 Whisper 模型路径
--hf-mirror        HuggingFace 镜像
```

## 架构

```
囊萤/
├── cli.py                    # CLI 入口（纯调度层）
├── gui.py                    # Tkinter 图形界面（纯渲染层）
├── pipeline.py               # 核心流水线编排
├── config.py                 # 统一配置（AppConfig + 常量）
├── content_classifier.py    # 内容分类器（关键词 + text2vec）
├── downloader.py            # 字幕 / 音频 / 视频下载（yt-dlp）
├── audio.py                 # ffmpeg 音频提取
├── transcriber.py           # faster-whisper 转录
├── ai_extractor.py          # AI 精炼（分类 Prompt + LaTeX 公式）
├── output.py                # TXT / MD / HTML / JSON 输出
├── utils.py                 # 公共工具函数
├── katex/                   # KaTeX 自包含渲染（离线可用）
├── config.example.json      # 配置文件模板
├── requirements.txt
├── README.md
├── 劝学.md
└── .gitignore
```

### 设计原则

1. **测试只用 CLI。** 所有测试通过 `python cli.py -i ...` 完成，项目内禁止散落临时测试脚本。
2. **CLI/GUI 是纯调度层。** 不含独立业务逻辑，所有核心逻辑在模块内。
3. **CLI 和 GUI 功能同步。** 任何新增参数必须在两边同时暴露。

## 技术栈

- 语音识别：faster-whisper
- 视频下载：yt-dlp
- 音频处理：ffmpeg
- AI 精炼：OpenAI SDK（兼容 DeepSeek / Ollama 等）
- 内容分类：关键词启发式（方案 A）+ text2vec 嵌入模型（方案 B）
- 公式渲染：KaTeX（自包含离线包，`katex/` 目录，HTML 零网络依赖）
- GUI：Tkinter（内置，零额外依赖）
