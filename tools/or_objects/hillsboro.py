"""Hillsboro: no object split for the L&M functions in either book; read() returns nothing.

The books print the General Fund two ways, never crossed: by function (accounts 100.<function>.0000, "General Fund
Expenditures by Function", pages 74-76 of adopted_2025_26.pdf and 75-77 of adopted_2026_27.pdf; the rows
or_budget_dollars.csv reads) and by object across all functions (accounts 100.0000.<object>, "General Fund
Expenditures by Object", pages 70-72 / 71-73; summaries on 69 / 70). No account in either book carries both a
function and an object (no <fund>.2xxx.0[1-6]xx line). The other candidates are not by function and object either:
"All Funds Salaries, Benefits and Positions" (page 21 / 20: all funds by employee group), "Budgeted Personnel
Resource Allocations" (page 118: FTE), the special revenue, debt service and capital funds' by-object and by-function
tables (separate, as in the General Fund).

    python -I tools/or_objects/hillsboro.py
"""

SLUG = 'hillsboro'


def read():
    return []


if __name__ == '__main__':
    print('hillsboro: the books give no object split by function (General Fund by function and by object are separate tables); 0 rows')
