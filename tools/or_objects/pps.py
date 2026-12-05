"""PPS: L&M functions' budgeted dollars by object group, where the Volume 1 budget books allow it.

PPS's Volume 1 prints, for all funds, the General Fund and each fund, a "Requirements by Function" table and a separate
"Requirements by Object" table (in thousands) -- never function x object. So a function's object split can be read only
where a fund's requirements are a single function: then the fund's object table is that function's (less the
operating contingency, object 581000 / function 61100, and the budgeted ending fund balance, 376520 / 71100).

- proposed_2025_26_vol1_amended.pdf (per-fund tables; 2024-25 "Budget" = adopted, 2025-26 proposed): funds 601
  Workers Compensation (p. 177-178), 602 Property & Liability Insurance (pp. 180-181) and 603 Unemployment Insurance
  (p. 183) are all function 2520 Fiscal Services. Their split: "Subtotal - 100 - SALARIES" (sal), "Subtotal - 200 -
  ASSOCIATED PAYROLL COSTS" (ben), and "Total Requirements by Object" less those two, the contingency and the ending
  fund balance (oth). Every other fund with L&M rows (100, 202, 205, 251, 252, 299, 438, 450) has several functions.
- proposed_2026_27_vol1.pdf (All Funds and General Fund tables, 2025-26 and 2026-27 adopted): no split (the
  All Funds and General Fund tables span many functions).
Volume 2 (department detail) is not in data/raw/or_budgets/pps.

Amounts are converted to dollars (x1000) as in or_budget_dollars.csv; scope 'all funds', fund as that CSV names it.

    python -I tools/or_objects/pps.py     (prints the check against data/derived/or_budget_dollars.csv)
"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pandas as pd
import pymupdf
from common import DERIVED
from fetch_or_budget_fte import DIR, ROOT, lines_of, category
from fetch_or_budget_dollars import DDOCS, header, targets, values

SLUG = 'pps'
FILE = 'proposed_2025_26_vol1_amended.pdf'
SECTION = re.compile(r'^(Resources|Requirements) by (Function|Object) - (\d{3} - [^(]*)\(in thousands\)')
OBJ_LINES = [('sal', r'^Subtotal - 100 - SALARIES'), ('ben', r'^Subtotal - 200 - ASSOCIATED PAYROLL'),
             ('svc', r'^Subtotal - 300 - PURCHASED SERVICES'), ('sup', r'^Subtotal - 400 - SUPPLIES'),
             ('cont', r'^Subtotal - 581000 '), ('end', r'^Subtotal - 376520 '), ('total', r'^Total Requirements by Object')]


def lm_codes():
    X = pd.read_csv(os.path.join(ROOT, 'data', 'ers', 'function_crosswalk_OR.csv'), dtype=str)
    return dict(zip(X.function_code, X.ers_category))


def read_funds(doc):
    """{fund: dict(func={code: {(ver, yr): v}}, obj={label: {(ver, yr): v}}, page=...)} from the book's per-fund tables."""
    d = pymupdf.open(os.path.join(DIR, SLUG, doc['file']))
    funds, sec, fund, head, tg = {}, None, None, None, {}
    for i in range(len(d)):
        lines = lines_of(d[i])
        h = header(lines)
        if h:
            head, tg = h, targets(h, doc['dcols'])
        pending = None
        for y, ws in lines:
            t = ' '.join(w[4] for w in ws)
            m = SECTION.match(t)
            if m:
                sec, fund = (m.group(1), m.group(2)), m.group(3).strip()
                funds.setdefault(fund, dict(func={}, obj={}, page=i + 1))
                continue
            if re.match(r'^(Summary of|Fund \d{3} - .* Detail$)', t) or re.search(r'by Major (Function|Object)', t):
                sec = None   # a fund's detail starts, or a fund-type summary page
                continue
            if sec is None or sec[0] != 'Requirements' or not tg:
                continue
            f = funds[fund]
            if pending and y - pending[1] < 12:   # a label whose figures sit on the next line
                v = values(ws, head, tg, 45)
                if v:
                    f['obj'][pending[0]] = v
                pending = None
            if sec[1] == 'Function':
                mf = re.match(r'^(\d{4,5}) - ', t)
                if mf:
                    f['func'][mf.group(1)] = values(ws[2:], head, tg, 45)
            else:
                for label, pat in OBJ_LINES:
                    if re.match(pat, t):
                        v = values(ws, head, tg, 45)
                        if label in ('cont', 'end'):   # the label's own object code is a number too
                            v = values([w for w in ws if not re.match(r'^\d{6}$', w[4])], head, tg, 45)
                        if v:
                            f['obj'][label] = v
                        else:
                            pending = (label, y)
    return funds


def read():
    cat = lm_codes()
    doc = next(x for x in DDOCS if x['slug'] == SLUG and x['file'] == FILE)
    out, notes = [], []
    for fund, f in read_funds(doc).items():
        cols = {k for v in f['func'].values() for k in v}
        for key in sorted(cols):
            ver, yr = key
            live = [c for c, v in f['func'].items() if len(c) == 4 and v.get(key, 0) != 0]
            if len(live) != 1 or category(live[0], cat) != 'lm':
                continue
            code = live[0]
            ob = {k: v.get(key, 0.0) for k, v in f['obj'].items()}
            if 'total' not in ob:
                notes.append(f'{fund} {code} {yr}: no object total read'); continue
            sal, ben = ob.get('sal', 0.0), ob.get('ben', 0.0)
            svc, sup = ob.get('svc', 0.0), ob.get('sup', 0.0)
            oth = ob['total'] - sal - ben - svc - sup - ob.get('cont', 0.0) - ob.get('end', 0.0)   # "Other Objects": 500-700
            for og, v in (('sal', sal), ('ben', ben), ('svc', svc), ('sup', sup), ('oth', oth)):
                out.append(dict(slug=SLUG, document=FILE, page=f['page'], scope='all funds', fund=fund, fiscal_year=yr,
                                version=ver, function_code=code, og=og,
                                object={'sal': '100', 'ben': '200', 'svc': '300', 'sup': '400'}.get(og, '500-700'),
                                amount=v * doc.get('unit', 1)))
    read.issues = notes
    return out


def check(rows, slug):
    """sal+ben+oth against or_budget_dollars.csv's L&M rows; prints every mismatch."""
    B = pd.read_csv(os.path.join(DERIVED, 'or_budget_dollars.csv'), dtype={'function_code': str})
    B = B[(B.slug == slug) & (B.ers_category == 'lm')]
    R = pd.DataFrame(rows)
    keys = ['document', 'scope', 'fund', 'fiscal_year', 'version', 'function_code']
    S = R.groupby(keys).amount.sum().rename('objects').reset_index()
    M = B.merge(S, on=keys, how='outer', indicator=True)
    M['diff'] = M.objects.fillna(0) - M.amount.fillna(0)
    for doc, g in M.groupby('document'):
        print(f'{slug} {doc}: {int(((g._merge == "both") & (g["diff"].abs() <= 1000)).sum())}/{len(g)} function-years match')
    bad = M[(M._merge != 'left_only') & ((M._merge != 'both') | (M['diff'].abs() > 1000))]
    if len(bad):
        print(bad[keys + ['amount', 'objects', 'diff', '_merge']].to_string())
    miss = M[M._merge == 'left_only']
    for (doc, fund), g in miss.groupby(['document', 'fund']):
        print(f'  no object split in the book: {doc} {fund}: {len(g)} function-years')
    return R


if __name__ == '__main__':
    rows = read()
    for s in read.issues:
        print('note:', s)
    R = check(rows, SLUG)
    for (doc, fund, yr), g in R.groupby(['document', 'fund', 'fiscal_year']):
        by = g.groupby('og').amount.sum()
        print(f'  {fund} {yr}: sal {by.get("sal", 0):,.0f} ben {by.get("ben", 0):,.0f} oth {by.get("oth", 0):,.0f}')
