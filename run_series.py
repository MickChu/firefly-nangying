"""Firefly (nangying) — Full 178-episode series batch controller.

Automatically runs segments of 15 episodes each, back-to-back.
State is saved to output/series_state.json for resume support.
"""
import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
STATE_FILE = BASE_DIR / 'output' / 'series_state.json'
SEGMENT_SIZE = 15
TOTAL_EPISODES = 178
VIDEO_URL = 'https://www.bilibili.com/video/BV1J4411i76E'


def load_state() -> dict:
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text(encoding='utf-8'))
        except (json.JSONDecodeError, IOError):
            pass
    return {
        'completed': 0,
        'next_start': 1,
        'status': 'running',
        'segments_done': 0,
        'started_at': None,
    }


def save_state(state: dict):
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(
        json.dumps(state, ensure_ascii=False, indent=2),
        encoding='utf-8',
    )


def run_segment(start: int) -> int:
    end = min(start + SEGMENT_SIZE - 1, TOTAL_EPISODES)
    now = datetime.now().strftime('%H:%M:%S')
    print()
    print('=' * 60)
    print(f'  [{now}] Segment {start}~{end} / {TOTAL_EPISODES} total')
    print('=' * 60)

    cmd = [
        sys.executable, '-u', str(BASE_DIR / 'cli.py'),
        '-i', VIDEO_URL,
        '--series',
        '--start-from', str(start),
        '--max-episodes', str(SEGMENT_SIZE),
    ]
    result = subprocess.run(cmd, cwd=BASE_DIR)
    return result.returncode


def main():
    state = load_state()
    if state.get('status') == 'done':
        print(f'[OK] All {TOTAL_EPISODES} episodes done!')
        return 0

    if not state.get('started_at'):
        state['started_at'] = datetime.now().isoformat()
        save_state(state)

    segment = 0
    while state['next_start'] <= TOTAL_EPISODES:
        segment += 1
        start = state['next_start']
        end = min(start + SEGMENT_SIZE - 1, TOTAL_EPISODES)

        print(f'\n[>>] Segment {segment}: episodes {start}~{end}')
        ret = run_segment(start)

        if ret != 0:
            print(f'\n[FAIL] Segment {segment} crashed (code={ret})')
            state['status'] = 'error'
            state['last_error'] = f'segment {segment} exit code {ret}'
            save_state(state)
            return ret

        state['completed'] = end
        state['next_start'] = end + 1
        state['segments_done'] = segment
        save_state(state)

        print(f'\n[OK] Segment {segment} done (episodes {start}~{end})')

        if end >= TOTAL_EPISODES:
            state['status'] = 'done'
            state['completed_at'] = datetime.now().isoformat()
            save_state(state)
            print()
            print('=' * 60)
            print(f'  [DONE] All {TOTAL_EPISODES} episodes processed!')
            print('=' * 60)
            return 0

    return 0


if __name__ == '__main__':
    sys.exit(main())
