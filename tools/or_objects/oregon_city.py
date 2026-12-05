"""Oregon City: General Fund L&M dollars by object group, from "Budget Detail By Fund" (function - object:
adopted_2024_25.pdf pages 58-83, adopted_2025_26.pdf pages 66-91, adopted_2026_27.pdf pages 66-90; columns "Budget"
(the prior year's adopted) and "Adopted"). Object lines read "0112 - Classified Salaries <figures>" (see
_function_object.py). The 2024-25 book's 2640 Staff Services block prints no line for 0132 Extra Duty Contracts, but
its "Total Function 2640:" for 2024-25 adopted includes it ($2,000, shown in the 2025-26 book's Budget column), so
that one function-year's objects sum to $2,000 less than the function total.

    python -I tools/or_objects/oregon_city.py
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _function_object import read_slug, check

SLUG = 'oregon_city'


def read():
    return read_slug(SLUG)


if __name__ == '__main__':
    check(SLUG, read)
