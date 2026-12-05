"""Beaverton: L&M functions' budgeted dollars by object group, for the same years, versions and fund scopes as
tools/fetch_or_budget_dollars.py reads from the books' positions tables.

Each fund's "<fund> - BUDGET ESTIMATES - EXPENDITURES BY OBJECT" pages (Local Budget Law detail, function x major
object) print, under each function, one line per major object ("2320 0100 Salaries", "2320 0200 Associated Payroll
Costs", "2320 0300 Purchased Services", ... 0600 Other Objects) and a "Total 2320" line, with columns 2021-22 to 2024-25
(or 2022-23 to 2025-26) actual/budget, then Proposed, Approved, Adopted. The column read is the one
fetch_or_budget_dollars.py reads for the document (proposed_2025_26.pdf: Proposed, 2025-26; adopted_2026_27.pdf:
Adopted, 2026-27).
- general fund: the 100 - General Fund pages (proposed_2025_26.pdf pp. 116-120; adopted_2026_27.pdf pp. 122-126).
- all funds: the sum over every fund's pages (General, Grant, Student Body & Special Purpose, Equipment Replacement,
  Scholarship, Long-Term Planning, Nutrition Services, Debt Service, Capital Projects, Insurance Reserve, Workers'
  Compensation).
og by major object (_og.py: 0100 sal ... 0600 oth); `object` the major object.

    python -I tools/or_objects/beaverton.py     (prints the check against data/derived/or_budget_dollars.csv)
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

SLUG = 'beaverton'
TITLE = r'BUDGET ESTIMATES - EXPENDITURES BY OBJECT'
FUND = re.compile(r'^(\d{3}) - (.*FUND)$')


def lm_codes():
    X = pd.read_csv(os.path.join(ROOT, 'data', 'ers', 'function_crosswalk_OR.csv'), dtype=str)
    return dict(zip(X.function_code, X.ers_category))


def read_doc(file, dcols, cat):
    """{(scope, fund label, version, year, function, og): amount} and the internal check's issues."""
    d = pymupdf.open(os.path.join(DIR, SLUG, file))
    rec, issues, totals = {}, [], {}
    for i in range(len(d)):
        lines = lines_of(d[i])
        texts = [' '.join(w[4] for w in ws) for _, ws in lines]
        if not any(TITLE in t for t in texts[:6]):
            continue
        fund = next((m.group(1) for m in map(FUND.match, texts[:6]) if m), None)
        h = header(lines)
        tg = targets(h, dcols) if h else {}
        if not fund or not tg:
            issues.append(f'{file} p{i + 1}: no fund or columns'); continue
        for (y, ws), t in zip(lines, texts):
            m = re.match(r'^(\d{4}) 0(\d)00 [A-Z]', t)
            mt = re.match(r'^Total (\d{4})\b', t)
            if not (m or mt):
                continue
            code = (m or mt).group(1)
            if code.endswith('000') or category(code, cat) != 'lm':
                continue
            vals = values(ws[2:], h, tg, 45)   # after "<code> 0X00" or "Total <code>"
            for (ver, yr), v in vals.items():
                if mt:
                    totals[(fund, code, ver, yr)] = totals.get((fund, code, ver, yr), 0.0) + v
                    continue
                og = og_digit(m.group(2))
                for scope, flabel in (('all funds', 'ALL FUNDS'),) + ((('general fund', 'GENERAL FUND'),) if fund == '100' else ()):
                    k = (scope, flabel, ver, yr, code, og)
                    r = rec.setdefault(k, dict(slug=SLUG, document=file, page=i + 1, scope=scope, fund=flabel, fiscal_year=yr,
                                               version=ver, function_code=code, og=og, object=m.group(2) + '00', amount=0.0))
                    r['amount'] += v
                totals.setdefault(('obj', fund, code, ver, yr), 0.0)
                totals[('obj', fund, code, ver, yr)] += v
    for k, v in totals.items():
        if k[0] != 'obj' and abs(totals.get(('obj',) + k, 0.0) - v) > 1:
            issues.append(f'{file} fund {k[0]} {k[1]} {k[3]}: object lines {totals.get(("obj",) + k, 0.0):,.0f} vs Total line {v:,.0f}')
    return list(rec.values()), issues


def read():
    cat = lm_codes()
    out, issues, seen = [], [], set()
    for doc in DDOCS:
        if doc['slug'] == SLUG and doc['file'] not in seen:   # one entry per book: the all-funds and GF tables share columns
            seen.add(doc['file'])
            r, iss = read_doc(doc['file'], doc['dcols'], cat)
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
    share(R, fund='GENERAL FUND')
