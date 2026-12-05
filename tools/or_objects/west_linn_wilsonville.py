"""West Linn-Wilsonville: General Fund L&M dollars by major object, from each book's "General Fund Requirements by
Function/Object" pages (landscape tables on rotated pages; lines_of turns the word boxes).

Layout: each function's block opens with "<code> - <name>", then major-object headings ("100 - Salaries", "200 -
Associated Payroll Costs", ...), each with its object lines and a "Total Object:" line, and closes with "Total
Function:" (the line tools/fetch_or_budget_dollars.py reads). Columns: Actuals, Actuals, Adopted, Proposed, Approved,
Adopted (with FTE columns between); the first "Adopted" is the prior year's adopted budget and the second this year's.
Each major object's figure is its "Total Object:" line, or, for a major object with a single object line (no
"Total Object:" line), that line. The "Total Function:" line is kept as a check.

    python -I tools/or_objects/west_linn_wilsonville.py
"""
import os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from _og import og_of as og_digit
import pymupdf
from fetch_or_budget_fte import DIR, lines_of
from fetch_or_budget_dollars import header, targets, values

SLUG = 'west_linn_wilsonville'
DOCS = [   # pages as in fetch_or_budget_dollars.py
    dict(file='adopted_2025_26.pdf', pages=(55, 111), dcols=[('adopted', 0, 'adopted', 2025), ('adopted', 1, 'adopted', 2026)]),
    dict(file='adopted_2026_27.pdf', pages=(44, 99), dcols=[('adopted', 0, 'adopted', 2026), ('adopted', 1, 'adopted', 2027)]),
]
FUNC = re.compile(r'^([1-5]\d{3}) -')
MAJOR = re.compile(r'^([1-9])00 - [A-Za-z]')
LM = {'2190', '2310', '2320', '2510', '2520', '2570', '2610', '2620', '2630', '2640', '2670', '2690'}
NARROW = {'2310', '2320', '2510', '2520', '2610', '2640', '2670'}


def og_of(major):
    return og_digit(major)


def is_lm(c, s=LM):
    return c in s or c[:3] + '0' in s


def read_doc(doc, checks):
    d = pymupdf.open(os.path.join(DIR, SLUG, doc['file']))
    acc, code, major, head, tg = {}, None, None, None, {}
    mvals, has_total = {}, False
    lo, hi = doc['pages']

    def flush(page):
        nonlocal mvals, has_total
        if code and major:
            for (ver, yr), x in mvals.items():
                k = (code, major, ver, yr)
                acc.setdefault(k, [page, 0.0])[1] += x
        mvals, has_total = {}, False

    for i in range(lo - 1, hi):
        lines = lines_of(d[i])
        h = header(lines)
        if h:
            head, tg = h, targets(h, doc['dcols'])
        if not head:
            continue
        for y, ws in lines:
            t = ' '.join(w[4] for w in ws)
            m = FUNC.match(t)
            if m:
                flush(i + 1)
                code, major = m.group(1), None
                continue
            if code is None:
                continue
            m = MAJOR.match(t)
            if m:
                flush(i + 1)
                major = m.group(1)
            elif t.startswith('Total Object:'):
                mvals, has_total = values(ws, head, tg, 45), True
            elif t.startswith('Total Function:'):
                flush(i + 1)
                for k, x in values(ws, head, tg, 45).items():
                    checks[(doc['file'], code) + k] = x
                code, major = None, None
            elif major and not has_total and re.match(r'^\d{3} - ', t):
                # an object line; a major object with a single object line has no "Total Object:" line
                for k, x in values(ws, head, tg, 45).items():
                    mvals[k] = mvals.get(k, 0.0) + x
    return [dict(slug=SLUG, document=doc['file'], page=pg, scope='general fund', fund='General Fund', fiscal_year=yr,
                 version=ver, function_code=c, og=og_of(m), object=m + '00', amount=v)
            for (c, m, ver, yr), (pg, v) in acc.items() if is_lm(c)]


def read(checks=None):
    checks = {} if checks is None else checks
    out = []
    for doc in DOCS:
        out += read_doc(doc, checks)
    return out


def check(slug, read):
    """Compare sal+ben+oth with or_budget_dollars.csv, function by function, rolling a sub-function up to its parent
    when the CSV has only the parent."""
    import pandas as pd
    from common import DERIVED
    checks = {}
    R = pd.DataFrame(read(checks))
    B = pd.read_csv(os.path.join(DERIVED, 'or_budget_dollars.csv'), dtype={'function_code': str})
    B = B[(B.slug == slug) & (B.ers_category == 'lm')]
    ok = n = 0
    for (doc, sc, fy, ver), b in B.groupby(['document', 'scope', 'fiscal_year', 'version']):
        r = R[(R.document == doc) & (R.scope == sc) & (R.fiscal_year == fy) & (R.version == ver)] if len(R) else R
        codes = set(b.function_code)
        tgt = {c: (c if c in codes else c[:3] + '0') for c in set(r.function_code)} if len(r) else {}
        for c in sorted(set(tgt) - codes):
            if tgt[c] not in codes:
                print(f'  {doc} {fy} {ver}: object detail for {c} has no function row')
        for _, row in b.iterrows():
            got = r[r.function_code.map(tgt) == row.function_code] if len(r) else r
            s = got.amount.sum() if len(got) else 0.0
            n += 1
            if abs(s - row.amount) <= 1000 and (len(got) or row.amount == 0):
                ok += 1
            else:
                print(f'  MISMATCH {doc} {fy} {ver} {row.function_code}: objects {s:,.0f} vs function {row.amount:,.0f}'
                      + ('' if len(got) else ' (no object detail)'))
    print(f'{slug}: {ok}/{n} function-years match')
    bad = [(k, v) for k, v in checks.items() if k[1] in set(R.function_code) and abs(
        R[(R.document == k[0]) & (R.function_code == k[1]) & (R.version == k[2]) & (R.fiscal_year == k[3])].amount.sum() - v) > 1]
    for k, v in bad:
        print('  function total line differs from its objects:', k, v)
    if len(R):
        last = R.fiscal_year.max()
        L = R[(R.fiscal_year == last) & R.function_code.map(lambda c: is_lm(c, NARROW)) & (R.scope == 'general fund')]
        L = L[L.document == sorted(L.document.unique())[-1]]
        g = L.groupby('og').amount.sum()
        tot = g.sum()
        print(f'narrow L&M, General Fund, {last} ({L.document.iloc[0]}): ' + ', '.join(f'{k} {v:,.0f}' for k, v in g.items())
              + f'; salaries+benefits {(g.get("sal", 0) + g.get("ben", 0)) / tot:.1%} of {tot:,.0f}')
        print(R.groupby(['document', 'fiscal_year', 'function_code', 'og']).amount.sum().unstack().fillna(0).round(0).to_string())


if __name__ == '__main__':
    check(SLUG, read)
