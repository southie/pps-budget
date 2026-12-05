"""Download ERS's Fall 2026 budget benchmarking deck and PPS's span-of-control memo from PPS's BoardBook,
and render the slides as PNGs (data/raw/ers_deck/slideNN.png) for checking data/ers/*.json against them.

    python tools/fetch_ers_deck.py [--refresh]
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import RAW, get

BB = 'https://meetings.boardbook.org/Documents/DownloadPDF/{}?org=915'
FILES = {'14724060': 'ers_budget_benchmarking_fall_2026.pdf', '14724065': 'pps_span_of_control_memo_2026-12-01.pdf'}
refresh = '--refresh' in sys.argv
out = os.path.join(RAW, 'ers_deck')
for fid, name in FILES.items():
    b = get(BB.format(fid), os.path.join(out, name), refresh)
    assert b[:4] == b'%PDF', f'{name}: not a PDF'
    print(name, len(b), 'bytes')
import pymupdf  # PyMuPDF
d = pymupdf.open(os.path.join(out, FILES['14724060']))
for i, p in enumerate(d):
    p.get_pixmap(dpi=110).save(os.path.join(out, f'slide{i + 1:02d}.png'))
print(len(d), 'slides rendered to', out)
