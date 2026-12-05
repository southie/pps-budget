"""Salem-Keizer: L&M function dollars by object group, from the General Fund "Requirements Detail" pages.

Each function's block (e.g. "2320 - Executive Administration Services", L&M blocks on pages 70-85 of adopted_2025_26.pdf and 71-89 of adopted_2026_27.pdf) lists object lines
under printed group subtotals: "Total Salaries and Wages" (100s), "Total Associated Payroll Costs" (200s), then
"Total Purchased Services", "Total Supplies and Materials", "Total Capital Outlay", "Total Other" ...; the block ends
with the function's total ("Total Executive Administration Services"). The group subtotals are read in the same
columns tools/fetch_or_budget_dollars.py reads (both adopted columns: the prior year's and this year's).

    python -I tools/or_objects/salem_keizer.py
"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _function_object_blocks as fob

SLUG = 'salem_keizer'


def group(t):
    if not re.match(fob.OBJ_TOTAL, t):
        return None
    if t.startswith('Total Salaries and Wages'):
        return 'sal'
    if t.startswith('Total Associated Payroll Costs'):
        return 'ben'
    for pre, og in (('Total Purchased Services', 'svc'), ('Total Supplies', 'sup'), ('Total Capital', 'cap')):
        if t.startswith(pre):
            return og
    return 'oth'


def read():
    return fob.read(SLUG, group)[0]


if __name__ == '__main__':
    fob.check(SLUG, *fob.read(SLUG, group))
