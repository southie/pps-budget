"""Tigard-Tualatin: General Fund L&M dollars by object group, from the General Fund requirements report
(function x object: adopted_2025_26.pdf pages 165-186, adopted_2026_27.pdf pages 158-185; columns: the first and second
"Adopted", the prior year's and this year's). Object lines read "210 - Public Employees Retirement System <figures>";
the 2026-27 book adds "<group> - ... Total:" lines, which are skipped (see _function_object.py).

    python -I tools/or_objects/tigard_tualatin.py
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _function_object import read_slug, check

SLUG = 'tigard_tualatin'


def read():
    return read_slug(SLUG)


if __name__ == '__main__':
    check(SLUG, read)
