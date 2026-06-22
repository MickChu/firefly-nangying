"""B站合集/系列视频列表获取

注意：seasons_archives_list API 近期增加了反爬验证（code -352/-400），
改用 web-interface/view 接口从 ugc_season.sections 提取全部剧集。
"""
import requests
from typing import Optional

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)',
    'Referer': 'https://www.bilibili.com/',
}


def get_series_id(bvid: str) -> Optional[int]:
    """从单个 BV 号获取所属合集 ID"""
    r = requests.get(
        f'https://api.bilibili.com/x/web-interface/view?bvid={bvid}',
        headers=HEADERS)
    if r.status_code != 200:
        return None
    data = r.json().get('data', {})
    ugc = data.get('ugc_season')
    if ugc:
        return ugc.get('id')
    return None


def get_series_episodes(bvid: str) -> list:
    """从 BV 号获取合集全部视频列表。

    通过 view API 返回的 ugc_season.sections 提取全部剧集信息，
    不再使用已失效的 seasons_archives_list 接口。

    Args:
        bvid: 合集中任一视频的 BV 号。

    Returns:
        [{'bvid': 'BVxxx', 'title': '...', 'cid': 123, 'duration': 0}, ...]
    """
    r = requests.get(
        f'https://api.bilibili.com/x/web-interface/view?bvid={bvid}',
        headers=HEADERS)
    if r.status_code != 200:
        return []
    data = r.json().get('data', {})
    ugc = data.get('ugc_season')
    if not ugc:
        return []

    episodes = []
    sections = ugc.get('sections', [])
    for sec in sections:
        for ep in sec.get('episodes', []):
            arc = ep.get('arc', {})
            episodes.append({
                'bvid': ep.get('bvid', ''),
                'title': ep.get('title', ''),
                'cid': ep.get('cid', 0),
                'duration': arc.get('duration', ep.get('duration', 0)),
            })
    return episodes


if __name__ == '__main__':
    import sys
    if len(sys.argv) > 1:
        bvid = sys.argv[1]
        if bvid.startswith('BV'):
            sid = get_series_id(bvid)
            print(f'Series ID: {sid}')
            if not sid:
                print('No series found!')
                sys.exit(1)
            eps = get_series_episodes(bvid)
            print(f'Total episodes: {len(eps)}')
            for ep in eps:
                print(f'https://www.bilibili.com/video/{ep["bvid"]}  {ep["title"]}')
        else:
            print('Usage: python fetch_series.py BVxxxxx')
    else:
        # Demo
        bvid = 'BV1J4411i76E'
        sid = get_series_id(bvid)
        print(f'Series ID: {sid}')
        if sid:
            eps = get_series_episodes(bvid)
            print(f'{len(eps)} episodes:')
            for ep in eps:
                print(f'  {ep["bvid"]}  {ep["title"]}')
