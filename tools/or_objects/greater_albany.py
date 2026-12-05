"""Greater Albany: General Fund L&M dollars by major object, from each book's "General Fund Requirements by Function &
Object" pages.

Layout: each function block opens with a heading "<code> - <name>" (a line with no figures), then major-object
headings ("100 - Salaries", "200 - Associated Payroll Costs", ...), their object lines and a "Total:" line per major
object, and closes with "Total <name>:". Columns are the same as the book's function summary that
tools/fetch_or_budget_dollars.py reads, taken by position among the header words (Actuals, Actuals, Adopted, FTE,
Proposed, FTE, Approved, Adopted; the 2026-27 book misprints the last as "Approved"): the 3rd (the prior year's
adopted) and the 8th (this year's adopted). Each major object's figure is its "Total:" line; a major object whose block
has no "Total:" line (a single object line) is the sum of its object lines. The function's "Total <name>:" line is
kept as a check.

    python -I tools/or_objects/greater_albany.py
"""
import os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from _og import og_of as og_digit
import pymupdf
from fetch_or_budget_fte import DIR, lines_of
from fetch_or_budget_dollars import header, targets, values

SLUG = 'greater_albany'
DOCS = [
    dict(file='adopted_2025_26.pdf', dcols=[('#', 2, 'adopted', 2025), ('#', 7, 'adopted', 2026)]),
    dict(file='adopted_2026_27.pdf', dcols=[('#', 2, 'adopted', 2026), ('#', 7, 'adopted', 2027)]),
]
TITLE = re.compile(r'BY FUNCTION & OBJECT')
FUNC = re.compile(r'^(\d{4}) - [A-Za-z]')
MAJOR = re.compile(r'^([1-9])00 - [A-Za-z]')


def label(ws):
    """A line's text without its figures (the left columns' figures print before the label, the right columns' after
    it): figures and dashes well left of the first word with a letter, or right of the last, are dropped."""
    al = [w for w in ws if re.search('[A-Za-z]', w[4])]
    if not al:
        return ''
    lo, hi = al[0][0] - 40, al[-1][2]
    return ' '.join(w[4] for w in ws if lo <= w[0] and w[2] <= hi + 1 or re.search('[A-Za-z]', w[4]))


def read_doc(doc, checks):
    d = pymupdf.open(os.path.join(DIR, SLUG, doc['file']))
    out, code, major, mvals, tot = [], None, None, {}, {}
    acc, has_total = {}, False

    def flush_major(page):
        nonlocal mvals, has_total
        has_total = False
        if code and major and mvals:
            for (ver, yr), v in mvals.items():
                k = (code, major, ver, yr)
                acc.setdefault(k, [page, 0.0])[1] += v
        mvals = {}

    for i in range(len(d)):
        page = d[i]
        lines = lines_of(page)
        if not any(TITLE.search(' '.join(w[4] for w in ws)) for _, ws in lines):
            continue
        h = header(lines)
        if not h:
            continue
        tg = targets(h, doc['dcols'])
        for y, ws in lines:
            t = label(ws)
            m = FUNC.match(t)
            if m and not values(ws, h, tg, 45):
                flush_major(i + 1)
                code, major = m.group(1), None
                continue
            if code is None:
                continue
            m = MAJOR.match(t)
            if m and not values(ws, h, tg, 45):
                flush_major(i + 1)
                major = m.group(1) + '00'
                continue
            if t == 'Total:':
                mvals = values(ws, h, tg, 45)   # the major object's total replaces its lines' sum
                has_total = True
                continue
            if re.match(r'^Total .*:', t) or re.search(r'\botal .*:', t):
                flush_major(i + 1)
                for k, v in values(ws, h, tg, 45).items():
                    tot[(code,) + k] = v
                code, major = None, None
                continue
            if major:
                # an object line (its object code sits under the FTE column, which is not read)
                if not has_total:
                    for k, v in values(ws, h, tg, 45).items():
                        mvals[k] = mvals.get(k, 0.0) + v
    for (c, major, ver, yr), (pg, v) in acc.items():
        if c in LM or c[:3] + '0' in LM:
            out.append(dict(slug=SLUG, document=doc['file'], page=pg, scope='general fund', fund='General Fund',
                            fiscal_year=yr, version=ver, function_code=c, og=og_of(major), object=major, amount=v))
    checks.update({(doc['file'],) + k: v for k, v in tot.items()})
    return out


def read(checks=None):
    checks = {} if checks is None else checks
    out = []
    for doc in DOCS:
        out += read_doc(doc, checks)
    return out


LM = {'2190', '2310', '2320', '2510', '2520', '2570', '2610', '2620', '2630', '2640', '2670', '2690'}
NARROW = {'2310', '2320', '2510', '2520', '2610', '2640', '2670'}


def og_of(major):
    return og_digit(major)


def is_lm(c, s=LM):
    return c in s or c[:3] + '0' in s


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
