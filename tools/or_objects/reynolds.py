"""Reynolds: L&M functions' budgeted dollars by object group, from the same pages and columns as
tools/fetch_or_budget_dollars.py reads for its function totals.

Both books print one block per function (General Fund first, then each grant fund), ending in "<code> TOTAL FUNCTION":
- adopted_2025_26.pdf: object lines ("111 Licensed Salaries", "211 PERS Employer Contribution", ...) with a major-object
  line after each group ("100 Salaries Regular", "200 Associated Payroll Costs", "300 Purchased Services", ...), and an
  "200 Fixed Costs" line in some blocks (an object line: usually empty, once budgeted). The object code sits after the actual-year columns.
- adopted_2026_27.pdf: major-object lines only ("100 Salaries Regular", "200 Associated Payroll Costs", ...).
Each object group is the sum of its object lines where the block has them, else its major-object line. og: by
major object (_og.py); `object` the major object. Funds as in fetch_or_budget_dollars.py: 'General Fund' until the book's gf_end
line, then 'other funds' (grant funds summed), scope 'all funds'.

    python -I tools/or_objects/reynolds.py     (prints the check against data/derived/or_budget_dollars.csv)
"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _og import og_of as og_digit, OGS as OG6, MAJOR as OGMAJOR
import pandas as pd
import pymupdf
from common import DERIVED
from fetch_or_budget_fte import DIR, ROOT, lines_of, category
from fetch_or_budget_dollars import DDOCS, header, targets, values

SLUG = 'reynolds'


def lm_codes():
    X = pd.read_csv(os.path.join(ROOT, 'data', 'ers', 'function_crosswalk_OR.csv'), dtype=str)
    return dict(zip(X.function_code, X.ers_category))


def read_doc(doc, cat):
    d = pymupdf.open(os.path.join(DIR, SLUG, doc['file']))
    tol = doc.get('tol', 45)
    lo, hi = doc.get('pages', (1, len(d)))
    rec, gf, head, tg = {}, True, None, {}
    detail, major = {}, {}   # (version, year) -> {og: amount}
    issues = []
    for i in range(lo - 1, hi):
        lines = lines_of(d[i])
        h = header(lines)
        if h:
            head, tg = h, targets(h, doc['dcols'])
        if not head or not tg:
            continue
        for y, ws in lines:
            t = ' '.join(w[4] for w in ws)
            if re.search(doc['gf_end'], t):
                gf = False
            if re.match(r'^(FUNCTION \d{4}:|\d{4} - )', t):   # a block's heading
                detail, major = {}, {}
                continue
            m = re.search(doc['rowpat'], t)
            if m:
                code = m.group(1)
                tot = values(ws, head, tg, tol)
                if not code.endswith('000') and category(code, cat) == 'lm':
                    fund = 'General Fund' if gf else 'other funds'
                    for key, total in tot.items():
                        ver, yr = key
                        split = {og: (detail.get(key, {}).get(og) if og in detail.get(key, {}) else major.get(key, {}).get(og, 0.0))
                                 for og in OG6}
                        for og in detail.get(key, {}):
                            if og in major.get(key, {}) and abs(detail[key][og] - major[key][og]) > 1:
                                issues.append(f'{doc["file"]} p{i + 1} {code} {yr} {ver} {og}: object lines {detail[key][og]:,.0f} '
                                              f'vs major-object line {major[key][og]:,.0f}')
                        if abs(sum(split.values()) - total) > 1:
                            issues.append(f'{doc["file"]} p{i + 1} {fund} {code} {yr} {ver}: objects {sum(split.values()):,.0f} vs total {total:,.0f}')
                        for og, v in split.items():
                            k = (code, ver, yr, fund, og)
                            r = rec.setdefault(k, dict(slug=SLUG, document=doc['file'], page=i + 1, scope='all funds', fund=fund,
                                                       fiscal_year=yr, version=ver, function_code=code, og=og, object=OGMAJOR[og], amount=0.0))
                            r['amount'] += v
                detail, major = {}, {}
                continue
            # an object line: a 3-digit code followed by its name
            j = next((j for j in range(len(ws) - 1) if re.match(r'^\d{3}$', ws[j][4]) and re.match(r'^[A-Za-z]', ws[j + 1][4])), None)
            if j is None:
                continue
            obj = ws[j][4]
            og = og_digit(obj)
            vals = values(ws[:j] + ws[j + 1:], head, tg, tol)
            # "200 Fixed Costs" is an object line budgeted at the 200 level itself (e.g. 2649's 2024-25 $9,300), not the
            # group's total ("200 Associated Payroll Costs")
            target = major if obj.endswith('00') and not (obj == '200' and 'Fixed' in t) else detail
            for key, v in vals.items():
                g = target.setdefault(key, {})
                g[og] = g.get(og, 0.0) + v
    return list(rec.values()), issues


def read():
    cat = lm_codes()
    out, issues = [], []
    for doc in DDOCS:
        if doc['slug'] == SLUG:
            r, iss = read_doc(doc, cat)
            out += r
            issues += iss
    read.issues = issues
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
    bad = M[(M._merge != 'both') | (M['diff'].abs() > 1000)]
    for doc, g in M.groupby('document'):
        print(f'{slug} {doc}: {int(((g._merge == "both") & (g["diff"].abs() <= 1000)).sum())}/{len(g)} function-years match')
    if len(bad):
        print(bad[keys + ['amount', 'objects', 'diff', '_merge']].to_string())
    return R


def share(R, narrow=('231', '232', '251', '252', '261', '264', '267'), fund='General Fund'):
    """Salaries+benefits share of the narrow L&M set in the latest year's General Fund."""
    yr = R.fiscal_year.max()
    G = R[(R.fiscal_year == yr) & (R.fund == fund) & R.function_code.str[:3].isin(narrow)]
    G = G[G.document == G.document.max()]
    by = G.groupby('og').amount.sum()
    tot = by.sum()
    print(f'narrow L&M, {fund}, {yr}: total {tot:,.0f}; sal {by.get("sal", 0):,.0f} ben {by.get("ben", 0):,.0f} '
          f'oth {by.get("oth", 0):,.0f}; staff share {(by.get("sal", 0) + by.get("ben", 0)) / tot:.1%}')


if __name__ == '__main__':
    rows = read()
    for s in read.issues:
        print('object lines vs function total:', s)
    R = check(rows, SLUG)
    share(R)
