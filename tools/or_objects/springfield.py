"""Springfield: General Fund L&M dollars by object, from each book's "General Fund Object Detail by Function" pages.

Layout: each function's table opens with a line "<function code> <name>" (no figures), lists one line per object
("111 Licensed Salaries", "210 PERS", "355 Printing", ...) and closes with "<function code> <name> Total". The columns
are the ones tools/fetch_or_budget_dollars.py reads from the book's function detail: Actual, Actual, FTE, Adopted, FTE,
Proposed, Approved, Adopted; the first "Adopted" is the prior year's adopted budget and the second this year's. Objects
are grouped by their first digit (_og.py), and each keeps its code in `object`. The function's "Total"
line is kept as a check.

    python -I tools/or_objects/springfield.py
"""
import os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from _og import og_of as og_digit
import pymupdf
from fetch_or_budget_fte import DIR, lines_of
from fetch_or_budget_dollars import header, targets, values

SLUG = 'springfield'
DOCS = [
    dict(file='adopted_2025_26.pdf', dcols=[('adopted', 0, 'adopted', 2025), ('adopted', 1, 'adopted', 2026)]),
    dict(file='adopted_2026_27.pdf', dcols=[('adopted', 0, 'adopted', 2026), ('adopted', 1, 'adopted', 2027)]),
]
TITLE = re.compile(r'GENERAL FUND OBJECT DETAIL BY FUNCTION')
LM = {'2190', '2310', '2320', '2510', '2520', '2570', '2610', '2620', '2630', '2640', '2670', '2690'}
NARROW = {'2310', '2320', '2510', '2520', '2610', '2640', '2670'}


def og_of(obj):
    return og_digit(obj)


def is_lm(c, s=LM):
    return c in s or c[:3] + '0' in s


def read_doc(doc, checks):
    d = pymupdf.open(os.path.join(DIR, SLUG, doc['file']))
    acc, code = {}, None
    for i in range(len(d)):
        lines = lines_of(d[i])
        if not any(TITLE.search(' '.join(w[4] for w in ws)) for _, ws in lines[:3]):
            continue
        h = header(lines)
        if not h:
            continue
        tg = targets(h, doc['dcols'])
        for y, ws in lines:
            lead = ws[0][4]
            if ws[0][0] > 60:
                continue
            words = [w[4] for w in ws]
            if re.fullmatch(r'\d{4}', lead):
                v = values(ws[1:], h, tg, 45)
                if 'Total' in words:
                    if lead == code:
                        for k, x in v.items():
                            checks[(doc['file'], code) + k] = x
                    code = None
                elif not v:
                    code = lead
            elif re.fullmatch(r'\d{3}', lead) and code:
                for (ver, yr), x in values(ws[1:], h, tg, 45).items():
                    k = (code, lead, ver, yr)
                    acc.setdefault(k, [i + 1, 0.0])[1] += x
    return [dict(slug=SLUG, document=doc['file'], page=pg, scope='general fund', fund='GENERAL FUND', fiscal_year=yr,
                 version=ver, function_code=c, og=og_of(obj), object=obj, amount=v)
            for (c, obj, ver, yr), (pg, v) in acc.items() if is_lm(c)]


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
