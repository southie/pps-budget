"""Shared reader for budget books laid out as function blocks with object lines (Salem-Keizer, Redmond).

Walks the same documents as tools/fetch_or_budget_dollars.py (its DDOCS entries for a slug, mode 'blocks', dagg
'first') with the same column and block logic, and inside each function's block sums the object-group lines into
the object groups of _og.py (sal, ben, svc, sup, cap, oth); `object` is the group's major object ('300'). The function's own total is found as that tool finds it
(the block's first "Total ..." line that is not an object group's subtotal), so each block also checks that its
groups add up to its total. Only lines above the function total count (district-wide totals follow it).

group(t) -> one of _og.OGS | None says whether a line is an object-group line and which group.
"""
import os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
sys.path.insert(0, TOOLS)
sys.path.insert(0, HERE)
from _og import OGS, MAJOR, og_of as og_digit
import pandas as pd
import pymupdf
from common import DERIVED
from fetch_or_budget_fte import DIR, ROOT, lines_of, category
from fetch_or_budget_dollars import DDOCS, OBJ_TOTAL, header, targets, values



def crosswalk():
    X = pd.read_csv(os.path.join(ROOT, 'data', 'ers', 'function_crosswalk_OR.csv'), dtype=str)
    return dict(zip(X.function_code, X.ers_category))


def read_doc(doc, group):
    """[(code, page, {(ver, yr): total}, {(ver, yr): {og: amount}})] for every function block of one document."""
    d = pymupdf.open(os.path.join(DIR, doc['slug'], doc['file']))
    tol = doc.get('tol', 45)
    lo, hi = doc.get('pages', (1, len(d)))
    out, head, tg = [], None, {}
    code, page_of, tot, grp = None, None, {}, {}
    in_table = False

    def close():
        nonlocal code, tot, grp
        if code:
            out.append((code, page_of, tot, grp))
        code, tot, grp = None, {}, {}

    for i in range(lo - 1, hi):
        lines = lines_of(d[i])
        text = d[i].get_text()
        if doc.get('title'):
            if any(re.search(doc['title'], ' '.join(w[4] for w in ws)) for _, ws in lines):
                in_table = True
            elif not (in_table and doc.get('cont') and re.search(doc['cont'], text)):
                in_table = False
                close()
                continue
        h = header(lines)
        if h:
            head, tg = h, targets(h, doc['dcols'])
        if not head or not tg:
            continue
        for y, ws in lines:
            t = ' '.join(w[4] for w in ws)
            m = re.search(doc.get('codepat', r'^(\d{4}) ?[-–] ?[A-Za-z]'), t)
            if m:
                close()
                code, page_of = m.group(1), i + 1
                continue
            if not code or tot:
                continue
            if re.match(r'Total ', t) and not re.match(OBJ_TOTAL, t):
                tot = values(ws, head, tg, tol)
                page_of = i + 1
                continue
            og = group(t)
            if og:
                for k, v in values(ws, head, tg, tol).items():
                    g = grp.setdefault(k, dict.fromkeys(OGS, 0.0))
                    g[og] += v
    close()
    return out


def read(slug, group):
    """Records (slug, document, page, scope, fund, fiscal_year, version, function_code, og, amount) for the L&M
    functions, and a list of blocks whose groups don't add up to their printed total."""
    cat = crosswalk()
    recs, bad = [], []
    for doc in DDOCS:
        if doc['slug'] != slug:
            continue
        for code, page, tot, grp in read_doc(doc, group):
            if category(code, cat) != 'lm':
                continue
            for k, total in tot.items():
                ver, yr = k
                g = grp.get(k, dict.fromkeys(OGS, 0.0))
                if abs(sum(g.values()) - total) > 0.5:
                    bad.append((doc['file'], code, yr, ver, total, sum(g.values())))
                for og in OGS:
                    recs.append(dict(slug=slug, document=doc['file'], page=page, scope=doc.get('scope', 'all funds'),
                                     fund=doc.get('fund', ''), fiscal_year=yr, version=ver, function_code=code, og=og,
                                     object=MAJOR[og], amount=round(g[og], 2)))
    return recs, bad


NARROW = ('231', '232', '251', '252', '261', '264', '267')


def check(slug, recs, bad, tol=1000):
    """Print each function-year's sal+ben+oth against data/derived/or_budget_dollars.csv, then the narrow L&M share."""
    for b in bad:
        print('object groups do not add to the printed function total:', b)
    R = pd.DataFrame(recs)
    D = pd.read_csv(os.path.join(DERIVED, 'or_budget_dollars.csv'), dtype={'function_code': str})
    D = D[(D.slug == slug) & (D.ers_category == 'lm')]
    key = ['document', 'scope', 'fund', 'fiscal_year', 'version', 'function_code']
    S = R.groupby(key).amount.sum().rename('objects').reset_index()
    M = D[key + ['amount']].merge(S, on=key, how='outer')
    M['diff'] = M.objects.fillna(0) - M.amount.fillna(0)
    miss = M[M['diff'].abs() > tol]
    print(f'{slug}: {len(M) - len(miss)}/{len(M)} function-years match or_budget_dollars.csv '
          f'({len(D)} csv rows, {len(S)} read here)')
    if len(miss):
        print(miss.to_string(index=False))
    P = R.pivot_table(index=key, columns='og', values='amount', aggfunc='sum').reset_index()
    P = P[P.function_code.str[:3].isin(NARROW) & (P.scope == 'general fund')]
    for doc, g in P.groupby('document'):
        yr = g.fiscal_year.max()
        g = g[g.fiscal_year == yr]
        for ver, h in g.groupby('version'):
            tot = h[list(OGS)].sum()
            print(f'  {doc} {yr} {ver} narrow L&M GF: ${tot.sum():,.0f}; salaries ${tot.sal:,.0f}, benefits ${tot.ben:,.0f}, '
                  f'other ${tot[["svc", "sup", "cap", "oth"]].sum():,.0f}; sal+ben share {(tot.sal + tot.ben) / tot.sum():.1%}')
