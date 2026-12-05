"""North Clackamas: General Fund L&M dollars by object group, from the "Major Object - Object" detail under each
function (adopted_2025_26.pdf pages 30-53, adopted_2026_27.pdf pages 31-53; the same pages and columns that
tools/fetch_or_budget_dollars.py reads for the function totals: 2025-26 book, 2024-25 and 2025-26 adopted; 2026-27 book,
2025-26 adopted and 2026-27 adopted, printed under "Adopted" left of the object label and "Proposed" right of it).
Object lines read "<figures> 111 - Licensed <figures>"; a major object with one line has no "Total Object:" line, so
each group is the sum of its object lines (see _function_object.py).

    python -I tools/or_objects/north_clackamas.py
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _function_object import read_slug, check

SLUG = 'north_clackamas'


def read():
    return read_slug(SLUG)


if __name__ == '__main__':
    check(SLUG, read)
