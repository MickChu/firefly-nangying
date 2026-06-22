"""GUI entry point for video_text_extractor.

Uses tkinter (built into Python, no extra install required).
All processing logic is in main.py:run_pipeline() — this file only provides
a human-friendly GUI wrapper around the same pipeline.

Rules (enforced by README):
  1. CLI args and GUI fields MUST stay in sync — update both together.
  2. No temp test code anywhere.  Test only via CLI.
  3. Every GUI option must have a CLI equivalent.
"""

import sys
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext
from pathlib import Path

# Allow running from project root or video_text_extractor/ subdir
sys.path.insert(0, str(Path(__file__).parent))

from pipeline import (
    get_default_args,
    create_config,
    run_pipeline,
    __version__,
)


# ─── Styling constants ────────────────────────────────────────────────────────
PAD_X = 8
PAD_Y = 6
FIELD_WIDTH = 50


def run_gui():
    root = tk.Tk()
    root.title(f'视频内容提取工具 v{__version__}')
    root.geometry('720x660')
    root.resizable(False, False)

    # ── State ──────────────────────────────────────────────────────────────
    args = get_default_args()

    # ── Variables ──────────────────────────────────────────────────────────
    var_input    = tk.StringVar(value=args['input'])
    var_output   = tk.StringVar(value=args['output'])
    var_model    = tk.StringVar(value=args['model'])
    var_language = tk.StringVar(value=args['language'])
    var_format   = tk.StringVar(value=args['format'])
    var_no_ai    = tk.BooleanVar(value=args['no_ai'])
    var_ai_model = tk.StringVar(value=args['ai_model'])
    var_ai_key   = tk.StringVar(value=args['ai_api_key'])
    var_ai_url   = tk.StringVar(value=args['ai_base_url'])
    var_no_ts    = tk.BooleanVar(value=args['no_timestamps'])
    var_verbose  = tk.BooleanVar(value=args['verbose'])
    # v0.2 new
    var_dl_video = tk.BooleanVar(value=args['download_video'])
    var_keep_audio = tk.BooleanVar(value=args['keep_audio'])
    var_subs_only  = tk.BooleanVar(value=args['subs_only'])
    var_model_path = tk.StringVar(value=args.get('model_path', ''))
    var_hf_mirror  = tk.StringVar(value=args.get('hf_endpoint', ''))
    var_classifier = tk.StringVar(value=args.get('classifier', 'auto'))
    var_category   = tk.StringVar(value=args.get('category', ''))

    # ── Helpers ────────────────────────────────────────────────────────────
    def browse_file():
        path = filedialog.askopenfilename(
            title='选择视频/音频文件',
            filetypes=[
                ('视频文件', '*.mp4 *.avi *.mkv *.mov *.webm *.flv *.wmv'),
                ('音频文件', '*.mp3 *.wav *.m4a *.flac *.ogg'),
                ('所有文件', '*.*'),
            ],
        )
        if path:
            var_input.set(path)

    def browse_output():
        path = filedialog.askdirectory(title='选择输出目录')
        if path:
            var_output.set(path)

    def build_args_dict():
        return {
            'input': var_input.get(),
            'output': var_output.get(),
            'model': var_model.get(),
            'language': var_language.get(),
            'format': var_format.get(),
            'no_ai': var_no_ai.get(),
            'ai_model': var_ai_model.get(),
            'ai_api_key': var_ai_key.get(),
            'ai_base_url': var_ai_url.get(),
            'no_timestamps': var_no_ts.get(),
            'verbose': var_verbose.get(),
            'download_video': var_dl_video.get(),
            'keep_audio': var_keep_audio.get(),
            'subs_only': var_subs_only.get(),
            'hf_endpoint': var_hf_mirror.get(),
            'model_path': var_model_path.get(),
            'classifier': var_classifier.get(),
            'category': var_category.get(),
        }

    def on_run():
        d = build_args_dict()
        if not d['input']:
            messagebox.showerror('错误', '请输入视频文件路径或 URL')
            return

        config = create_config(d)

        # Disable button while running
        btn_run.config(state='disabled', text='处理中...')
        txt_log.delete(1.0, tk.END)
        txt_log.insert(tk.END, f'开始处理: {config.input_path}\n')
        root.update_idle()

        def log_cb(msg):
            txt_log.insert(tk.END, msg + '\n')
            txt_log.see(tk.END)
            root.update_idle()

        result = run_pipeline(config, progress_callback=log_cb)

        btn_run.config(state='normal', text='▶ 开始处理')

        if result.get('success'):
            txt_log.insert(tk.END, '\n═══ ✅ 处理完成 ═══\n')

            source_label = '字幕' if result.get('subtitle_used') else '转录'
            txt_log.insert(tk.END, f'文本来源: {source_label}\n')

            if result.get('transcription'):
                chars = len(result['transcription'].get('full_text', ''))
                txt_log.insert(tk.END, f'文本长度: {chars} 字符\n')

            txt_log.insert(tk.END, '\n输出文件:\n')
            for key, path in result.get('output_files', {}).items():
                if path:
                    labels = {
                        'transcription': '转录文本',
                        'extraction': 'AI 摘要',
                        'full_json': '完整 JSON',
                        'video': '完整视频',
                    }
                    txt_log.insert(
                        tk.END, f'  [{labels.get(key, key)}] {path}\n'
                    )

            extraction = result.get('extraction', {})
            if extraction and extraction.get('needs_visual_review'):
                txt_log.insert(
                    tk.END,
                    f'\n⚠️  建议观看原视频: '
                    f'{extraction.get("visual_hint", "")}\n'
                )

            messagebox.showinfo(
                '完成',
                f'处理完成！\n'
                f'来源: {source_label}\n'
                f'文本: {chars if result.get("transcription") else 0} 字符'
            )
        else:
            err = result.get('error', '未知错误')
            txt_log.insert(tk.END, f'\n═══ ❌ 错误: {err} ═══\n')
            messagebox.showerror('错误', err)

    # ── Layout ──────────────────────────────────────────────────────────────
    frm = ttk.Frame(root, padding=12)
    frm.grid(sticky='nsew')
    root.columnconfigure(0, weight=1)
    root.rowconfigure(0, weight=1)

    row = 0

    # ── 输入 (文件或 URL) ──────────────────────────────────────────────────
    ttk.Label(frm, text='输入（视频文件路径 或 在线视频 URL）：').grid(
        row=row, column=0, sticky='w', pady=(0, 2)
    )
    row += 1

    frm_input = ttk.Frame(frm)
    frm_input.grid(row=row, column=0, columnspan=3, sticky='ew', pady=(0, PAD_Y))
    row += 1

    ent_input = ttk.Entry(frm_input, textvariable=var_input, width=FIELD_WIDTH)
    ent_input.pack(side='left', fill='x', expand=True)
    ttk.Button(frm_input, text='浏览...', command=browse_file).pack(
        side='left', padx=(PAD_X, 0)
    )

    # ── 输出目录 ────────────────────────────────────────────────────────────
    frm_out = ttk.Frame(frm)
    frm_out.grid(row=row, column=0, columnspan=3, sticky='ew', pady=(0, PAD_Y))
    row += 1

    ttk.Label(frm_out, text='输出目录：').pack(side='left')
    ent_out = ttk.Entry(frm_out, textvariable=var_output, width=40)
    ent_out.pack(side='left', fill='x', expand=True, padx=(PAD_X, PAD_X))
    ttk.Button(frm_out, text='浏览...', command=browse_output).pack(side='left')

    # ── 选项 ────────────────────────────────────────────────────────────────
    frm_opt = ttk.LabelFrame(frm, text='转录选项', padding=8)
    frm_opt.grid(row=row, column=0, columnspan=3, sticky='ew', pady=(0, PAD_Y))
    row += 1

    ttk.Label(frm_opt, text='Whisper 模型：').grid(row=0, column=0, sticky='w')
    cb_model = ttk.Combobox(
        frm_opt, textvariable=var_model,
        values=['tiny', 'base', 'small', 'medium', 'large'],
        state='readonly', width=10,
    )
    cb_model.grid(row=0, column=1, sticky='w', padx=PAD_X)

    ttk.Label(frm_opt, text='语言：').grid(
        row=0, column=2, sticky='w', padx=(PAD_X * 2, PAD_X)
    )
    ent_lang = ttk.Entry(frm_opt, textvariable=var_language, width=10)
    ent_lang.grid(row=0, column=3, sticky='w')

    ttk.Label(frm_opt, text='输出格式：').grid(
        row=0, column=4, sticky='w', padx=(PAD_X * 2, PAD_X)
    )
    cb_fmt = ttk.Combobox(
        frm_opt, textvariable=var_format,
        values=['txt', 'md', 'json', 'all'],
        state='readonly', width=8,
    )
    cb_fmt.grid(row=0, column=5, sticky='w', padx=PAD_X)

    # ── 视频下载选项 (v0.2) ────────────────────────────────────────────────
    frm_video = ttk.LabelFrame(frm, text='视频下载', padding=8)
    frm_video.grid(row=row, column=0, columnspan=3, sticky='ew',
                   pady=(0, PAD_Y))
    row += 1

    ttk.Checkbutton(
        frm_video, text='同时下载完整视频（适合数学/物理等需要画面的内容）',
        variable=var_dl_video,
    ).grid(row=0, column=0, columnspan=3, sticky='w')
    ttk.Checkbutton(
        frm_video, text='仅使用字幕（无字幕则报错，不下载音频）',
        variable=var_subs_only,
    ).grid(row=1, column=0, columnspan=3, sticky='w')
    ttk.Checkbutton(
        frm_video, text='保留中间音频文件',
        variable=var_keep_audio,
    ).grid(row=2, column=0, columnspan=3, sticky='w')

    ttk.Label(frm_video, text='HF 镜像：').grid(
        row=3, column=0, sticky='w', pady=(PAD_Y, 0)
    )
    ent_hf = ttk.Entry(frm_video, textvariable=var_hf_mirror, width=40)
    ent_hf.grid(
        row=3, column=1, columnspan=2, sticky='ew',
        pady=(PAD_Y, 0), padx=PAD_X
    )

    ttk.Label(frm_video, text='模型路径：').grid(
        row=4, column=0, sticky='w', pady=(PAD_Y, 0)
    )
    ent_mp = ttk.Entry(frm_video, textvariable=var_model_path, width=40)
    ent_mp.grid(
        row=4, column=1, columnspan=2, sticky='ew',
        pady=(PAD_Y, 0), padx=PAD_X
    )

    # ── 内容分类 ───────────────────────────────────────────────────────
    frm_cls = ttk.LabelFrame(frm, text='内容分类', padding=8)
    frm_cls.grid(row=row, column=0, columnspan=3, sticky='ew',
                 pady=(0, PAD_Y))
    row += 1

    ttk.Label(frm_cls, text='分类器：').grid(row=0, column=0, sticky='w')
    cb_cls = ttk.Combobox(
        frm_cls, textvariable=var_classifier,
        values=['auto', 'keyword', 'text2vec'],
        state='readonly', width=10,
    )
    cb_cls.grid(row=0, column=1, sticky='w', padx=PAD_X)

    ttk.Label(frm_cls, text='手动类型：').grid(
        row=0, column=2, sticky='w', padx=(PAD_X * 2, PAD_X)
    )
    cb_cat = ttk.Combobox(
        frm_cls, textvariable=var_category,
        values=['', 'stem', 'humanities', 'general'],
        state='readonly', width=12,
    )
    cb_cat.grid(row=0, column=3, sticky='w')
    ttk.Label(frm_cls, text='(空=自动检测)').grid(
        row=0, column=3, sticky='e'
    )

    # ── AI 选项 ─────────────────────────────────────────────────────────────
    frm_ai = ttk.LabelFrame(frm, text='AI 信息提取', padding=8)
    frm_ai.grid(row=row, column=0, columnspan=3, sticky='ew', pady=(0, PAD_Y))
    row += 1

    ttk.Checkbutton(
        frm_ai, text='禁用 AI 提取（仅转录）', variable=var_no_ai
    ).grid(row=0, column=0, columnspan=3, sticky='w')

    ttk.Label(frm_ai, text='AI 模型：').grid(
        row=1, column=0, sticky='w', pady=(PAD_Y, 0)
    )
    ent_ai_model = ttk.Entry(frm_ai, textvariable=var_ai_model, width=20)
    ent_ai_model.grid(row=1, column=1, sticky='w', pady=(PAD_Y, 0), padx=PAD_X)

    ttk.Label(frm_ai, text='API Key：').grid(
        row=2, column=0, sticky='w', pady=(PAD_Y, 0)
    )
    ent_key = ttk.Entry(frm_ai, textvariable=var_ai_key, width=40, show='*')
    ent_key.grid(
        row=2, column=1, columnspan=3, sticky='ew', pady=(PAD_Y, 0), padx=PAD_X
    )

    ttk.Label(frm_ai, text='Base URL：').grid(
        row=3, column=0, sticky='w', pady=(PAD_Y, 0)
    )
    ent_url = ttk.Entry(frm_ai, textvariable=var_ai_url, width=40)
    ent_url.grid(
        row=3, column=1, columnspan=3, sticky='ew', pady=(PAD_Y, 0), padx=PAD_X
    )

    # ── 其他选项 ────────────────────────────────────────────────────────────
    frm_misc = ttk.Frame(frm)
    frm_misc.grid(row=row, column=0, columnspan=3, sticky='w', pady=(0, PAD_Y))
    row += 1

    ttk.Checkbutton(
        frm_misc, text='禁用时间戳', variable=var_no_ts
    ).pack(side='left')
    ttk.Checkbutton(
        frm_misc, text='详细输出', variable=var_verbose
    ).pack(side='left', padx=(PAD_X * 2, 0))

    # ── 日志 ────────────────────────────────────────────────────────────────
    ttk.Label(frm, text='日志：').grid(
        row=row, column=0, sticky='w', pady=(PAD_Y, 2)
    )
    row += 1

    txt_log = scrolledtext.ScrolledText(
        frm, height=10, state='normal', font=('Consolas', 9)
    )
    txt_log.grid(row=row, column=0, columnspan=3, sticky='nsew',
                 pady=(0, PAD_Y))
    row += 1

    # ── 运行按钮 ────────────────────────────────────────────────────────────
    btn_run = ttk.Button(frm, text='▶ 开始处理', command=on_run)
    btn_run.grid(row=row, column=0, pady=(PAD_Y, 0))

    # ── 权重 ────────────────────────────────────────────────────────────────
    for i in range(3):
        frm.columnconfigure(i, weight=1)

    root.mainloop()


if __name__ == '__main__':
    run_gui()
