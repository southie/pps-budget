"""Redmond: L&M function dollars by major object, from "General Fund Requirements By Function" (pages 46-57 of both books).

Each function's block (e.g. "2321 - Office of The Superintendent") lists its major objects, "100 - Salaries",
"200 - Associated Payroll Costs", "300 - Purchased Services", "400 - Supplies and Materials", "500 - Capital Outlay",
"600 - Other Objects" (and 700 where used), then "Total <function name>:". The lines are read in the same columns
tools/fetch_or_budget_dollars.py reads (both adopted columns: the prior year's and this year's).

    python -I tools/or_objects/redmond.py
"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _function_object_blocks as fob

SLUG = 'redmond'


def group(t):
    m = re.match(r'([1-7])00 ?- ?[A-Za-z]', t)
    if not m:
        return None
    return {'1': 'sal', '2': 'ben'}.get(m.group(1), 'oth')


def read():
    return fob.read(SLUG, group)[0]


if __name__ == '__main__':
    fob.check(SLUG, *fob.read(SLUG, group))
