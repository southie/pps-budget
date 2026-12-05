"""Shared reader for books that print a General Fund "function x object" detail as blocks: a function heading
("<code> - <name>") followed by one line per object ("<object> - <name>" with its figures), with major-object and
function totals in between. Used by north_clackamas.py, tigard_tualatin.py and oregon_city.py.

Each document reuses tools/fetch_or_budget_dollars.py's DDOCS entry (pages, columns, scope, fund), so the columns
read here are exactly the ones or_budget_dollars.csv has for that document. Columns are found again on every page with
that script's header() / targets() / values() helpers.

An object line is a line holding a word that is an object code (3 digits, or 4 with a leading 0 as Oregon City prints
them) followed by "-" and a word starting with a letter; its figures are the line's other words. Lines with "Total"
(major-object, function or fund totals) are skipped, so each function's amount by object group is the sum of its
object lines: og by the object's first digit (_og.py), and each object's own code in `object`.

check(slug, read) compares sal+ben+oth with or_budget_dollars.csv for every L&M function and year.
"""
import os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from _og import og_of as og_digit
import pandas as pd
import pymupdf
from common import DERIVED
from fetch_or_budget_fte import DIR, lines_of
from fetch_or_budget_dollars import DDOCS, header, targets, values

LM = ('2190', '2310', '2320', '2510', '2520', '2570', '2610', '2620', '2630', '2640', '2670', '2690')
NARROW = ('2310', '2320', '2510', '2520', '2610', '2640', '2670')
OBJ = re.compile(r'^0?([1-9]\d\d)$')


def is_lm(code, fams=LM):
    return code[:3] + '0' in fams


def og_of(obj):
    return og_digit(obj)


def object_word(ws):
    """Index of the object code word on a line, or None."""
    for j in range(len(ws) - 2):
        if OBJ.match(ws[j][4]) and ws[j + 1][4] == '-' and re.match(r'[A-Za-z]', ws[j + 2][4]):
            return j
    return None


def read_doc(slug, doc):
    d = pymupdf.open(os.path.join(DIR, slug, doc['file']))
    tol = doc.get('tol', 45)
    lo, hi = doc.get('pages', (1, len(d)))
    codepat = re.compile(doc.get('codepat', r'^([1-5]\d{3}) -'))
    acc, code = {}, None
    for i in range(lo - 1, hi):
        lines = lines_of(d[i])
        h = header(lines)
        if not h:
            continue
        tg = targets(h, doc['dcols'])
        if not tg:
            continue
        for y, ws in lines:
            t = ' '.join(w[4] for w in ws)
            if 'Total' in t:
                continue
            m = codepat.search(t)
            if m:
                code = m.group(1)
                continue
            if code is None or not is_lm(code):
                continue
            j = object_word(ws)
            if j is None:
                continue
            obj = OBJ.match(ws[j][4]).group(1)
            og = og_of(obj)
            for (ver, yr), v in values(ws[:j] + ws[j + 1:], h, tg, tol).items():
                r = acc.setdefault((code, obj, ver, yr), dict(
                    slug=slug, document=doc['file'], page=i + 1, scope=doc.get('scope', 'all funds'), fund=doc.get('fund', ''),
                    fiscal_year=yr, version=ver, function_code=code, og=og, object=obj, amount=0.0))
                r['amount'] += v
    return list(acc.values())


def read_slug(slug):
    out = []
    for doc in DDOCS:
        if doc['slug'] == slug:
            out += read_doc(slug, doc)
    for r in out:
        r['amount'] = round(r['amount'], 2)
    return out


def check(slug, read):
    R = pd.DataFrame(read())
    D = pd.read_csv(os.path.join(DERIVED, 'or_budget_dollars.csv'), dtype={'function_code': str, 'leaid': str})
    D = D[(D.slug == slug) & (D.ers_category == 'lm')]
    keys = ['document', 'scope', 'fund', 'fiscal_year', 'version', 'function_code']
    S = R.groupby(keys).amount.sum().rename('objects').reset_index()
    M = D[keys + ['amount']].merge(S, on=keys, how='outer')
    M['diff'] = M.objects.fillna(0) - M.amount.fillna(0)
    bad = M[M['diff'].abs() > 1000]
    print(f'{slug}: {len(M) - len(bad)} of {len(M)} function-years match or_budget_dollars.csv (within $1,000)')
    if len(bad):
        print('mismatches:'); print(bad.to_string(index=False))
    W = R.pivot_table(index=['document', 'fiscal_year', 'version'], columns='og', values='amount', aggfunc='sum', fill_value=0)
    print('L&M (all functions) by object group, $M:'); print((W / 1e6).round(3).to_string())
    N = R[R.function_code.map(lambda c: is_lm(c, NARROW))]
    W = N.pivot_table(index=['document', 'fiscal_year', 'version'], columns='og', values='amount', aggfunc='sum', fill_value=0)
    W['total'] = W.sum(axis=1)
    W['sal_ben_share'] = (W.get('sal', 0) + W.get('ben', 0)) / W.total
    print('narrow L&M (' + ','.join(NARROW) + '), $M and salaries+benefits share:')
    print(W.assign(**{c: W[c] / 1e6 for c in W.columns if c != 'sal_ben_share'}).round(3).to_string())
    return M
