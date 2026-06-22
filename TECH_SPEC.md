# Firefly（囊萤） — 项目文档

## 版本历史

- v0.3.0 (2026-05-26): 内容分类器 + 分类 Prompt（理科/文科/通用）+ LaTeX 公式渲染 + KaTeX 离线化 + 项目更名
- v0.2.0 (2026-05-26): 核心流水线实现（字幕→音频→转录→AI 精炼）
- v0.1.0 (2026-05-26): 框架搭建（CLI + GUI + 模块骨架）

## 当前状态

### 已实现功能

| 模块 | 状态 | 说明 |
|------|------|------|
| 字幕获取 | ✅ | YouTube（youtube-transcript-api）/ B站（原生 API）/ yt-dlp 兜底 |
| 音频下载 | ✅ | yt-dlp bestaudio，~11MB/17分钟 |
| 音频提取 | ✅ | ffmpeg → 16kHz mono WAV |
| Whisper 转录 | ✅ | faster-whisper base 模型（145MB），CPU ~2min/17min音频 |
| 内容分类 | ✅ | 关键词启发式（方案A），置信度 0.75+，零依赖 |
| AI 精炼 | ✅ | DeepSeek API，三套 Prompt（STEM 保留公式+注释 / 文科去口语化 / 通用摘要） |
| LaTeX 公式 | ✅ | AI 自动输出 $...$ 格式，STEM 模式专用 Prompt |
| HTML 渲染 | ✅ | KaTeX 自包含离线包（katex/ 目录），零网络依赖 |
| 画面判断 | ✅ | AI 自动检测 needs_visual_review，给出 visual_hint |
| 输出格式 | ✅ | TXT（转录）/ MD（精炼）/ HTML（渲染）/ JSON（完整数据） |
| 输出结构 | ✅ | output/YYYY-MM-DD/主题名.扩展名 |
| CLI | ✅ | 18 个参数全覆盖 |
| GUI | ✅ | Tkinter，18 个参数与 CLI 完全同步 |

### 环境条件

| 条件 | 状态 | 备注 |
|------|------|------|
| HuggingFace | ⚠️ 被墙 | 模型已手动下载到 `~/.cache/whisper_models/base/` |
| hf-mirror.com API | ❌ 403 | 直接文件下载可用，API 拦截 |
| YouTube | ❌ 被墙 | youtube-transcript-api 不可用 |
| B站 API | ✅ | 字幕接口正常，多数视频未开AI字幕 |
| B站 yt-dlp | ⚠️ | 偶尔更新反爬，音频下载仍可绕过 |
| DeepSeek API | ✅ | 已配置，模型用 deepseek-chat |

### 已部署模型

- Whisper base: `C:\Users\xbt\.cache\whisper_models\base\`（138MB model.bin）
- KaTeX: 项目 `katex/` 目录（1.75MB 离线包）

## 未来改进方向

### 近期（v0.4）

- [ ] **方案 B 升级**：接入 text2vec 嵌入模型，替代关键词分类器，提升分类准确率
- [ ] **AI 流式输出**：DeepSeek 支持 streaming，减少等待感知时间
- [ ] **并发转录**：多文件批量处理，排队+进度条
- [ ] **B站 Cookie 支持**：解决部分视频 yt-dlp 下载失败的问题
- [ ] **说话人分离**：whisperX 的 diarization，多人对话场景（如课堂讨论）

### 中期（v0.5+）

- [ ] **摘要深度分级**：参考 Ai-note-generator —— 标题级/段落级/完整注释级
- [ ] **导出格式扩展**：PDF（带公式）、Anki卡片（错题/知识点复习）
- [ ] **本地 LLM 支持**：Ollama 集成，完全离线
- [ ] **Web UI**：Streamlit 或 Gradio，替代 Tkinter
- [ ] **字幕语言翻译**：英文视频 → 中文字幕 → 中文摘要

### 远期（v1.0+）

- [ ] **画面识别**：截取关键帧 + 视觉模型分析图表/公式
- [ ] **知识图谱**：提取知识点关系，构建个人学习地图
- [ ] **间隔复习**：基于记忆曲线，自动生成复习提醒
- [ ] **多平台字幕**：支持 Coursera、网易公开课、学堂在线等

## 架构规范（项目级约束）

1. **测试只用 CLI。** `python run.py -i ...`，禁止散落临时测试脚本。
2. **CLI/GUI 纯 I/O 层。** 不含独立业务逻辑，全部调用功能模块。
3. **CLI 和 GUI 功能同步。** 新增参数必须双端暴露，`get_default_args()` 是唯一默认值来源。

## 环境变量

```bash
AI_API_KEY=***            # DeepSeek / OpenAI API Key
AI_BASE_URL=https://api.deepseek.com/v1
HF_ENDPOINT=              # HuggingFace 镜像（国内可选）
```

## 关键依赖

```
faster-whisper>=1.0.0
yt-dlp>=2024.1.0
openai>=1.0.0
youtube-transcript-api>=0.6.0
pydantic>=2.0.0
requests>=2.31.0
```
