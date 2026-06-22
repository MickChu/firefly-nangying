#!/usr/bin/env python3
"""md2pdf — 将 Markdown 文件合并为 A4 PDF。

独立工具，也可被 cli.py 调用。

用法:
    python md2pdf.py <输入目录> [输出PDF路径]
    python md2pdf.py <文件1.md> <文件2.md> ... -o 输出.pdf

示例:
    python md2pdf.py output/2026-05-30/ 高一物理精炼.pdf
    python md2pdf.py output/2026-05-30/ -p "精炼_*.md" -o 汇总.pdf
"""
import argparse
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from src.md_to_pdf import merge_md_to_pdf, merge_files_to_pdf


def main():
    parser = argparse.ArgumentParser(
        prog='md2pdf',
        description='合并 .md 文件为 A4 PDF',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='示例:\n'
               '  python md2pdf.py output/2026-05-30/ 精炼集.pdf\n'
               '  python md2pdf.py file1.md file2.md -o out.pdf\n',
    )
    parser.add_argument('input', nargs='+', help='输入目录 或 .md 文件列表')
    parser.add_argument('-o', '--output', default='output.pdf', help='输出 PDF 路径')
    parser.add_argument('-p', '--pattern', default='精炼_*.md',
                        help='文件匹配模式（输入为目录时有效，默认 精炼_*.md）')
    parser.add_argument('--title', default='', help='封面标题')
    parser.add_argument('--subtitle', default='', help='封面副标题')

    args = parser.parse_args()

    # Determine if input is a directory or file list
    if len(args.input) == 1 and os.path.isdir(args.input[0]):
        # Directory mode
        print(f'扫描目录: {args.input[0]}')
        print(f'匹配模式: {args.pattern}')
        path = merge_md_to_pdf(
            input_dir=args.input[0],
            output_path=args.output,
            pattern=args.pattern,
            title=args.title,
            subtitle=args.subtitle,
        )
        print(f'PDF 已生成: {path}')
    else:
        # File list mode
        md_files = [f for f in args.input if f.endswith('.md')]
        if not md_files:
            print('错误: 未提供 .md 文件')
            return 1
        print(f'合并 {len(md_files)} 个文件...')
        path = merge_files_to_pdf(
            md_files=md_files,
            output_path=args.output,
            title=args.title,
            subtitle=args.subtitle,
        )
        print(f'PDF 已生成: {path}')

    return 0


if __name__ == '__main__':
    sys.exit(main())
