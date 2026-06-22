"""Quick test: verify the series fetch and output structure"""
import sys, os

# Test fetch_series
sys.path.insert(0, os.path.dirname(__file__))
from fetch_series import get_series_id, get_series_episodes

bvid = 'BV1J4411i76E'
sid = get_series_id(bvid)
print(f'Series ID: {sid}')
assert sid is not None, 'Series not found!'

eps = get_series_episodes(bvid)
print(f'Total episodes: {len(eps)}')
assert len(eps) == 178, f'Expected 178 episodes, got {len(eps)}'
print('Episode count matches!')
print(f'First: {eps[0]["title"]} ({eps[0]["bvid"]})')
print(f'Last:  {eps[-1]["title"]} ({eps[-1]["bvid"]})')
print('All good!')
