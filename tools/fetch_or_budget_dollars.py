"""Oregon: budgeted dollars by function from district budget books (the same books as tools/fetch_or_budget_fte.py).

For the comparison page's "budgeted L&M by function" section: each district's budgeted requirements in the L&M
functions for 2024-25, 2025-26 and 2026-27, as the books print them (no object split).

How a book is read (word positions, pymupdf, with the FTE tool's helpers):
- Columns: on each page, the header line is the line with the most column words (Actual, Adopted, Proposed,
  Approved, Budget, FTE, ...). Every dollar figure on a data line goes to the nearest header word (within tol); a
  document's dcols names which header words are wanted, as (word, k-th occurrence on the line, version, fiscal year),
  e.g. ('adopted', 1, 'adopted', 2027) for the second "Adopted" ('#', k: the k-th header word, for misprinted labels). Pages of one book can sit at different offsets, so
  the columns are found again on every page.
- Dollar figures are numbers with a thousands comma, whole numbers, or dashes (0); FTE figures (a decimal point and no
  comma) are skipped. A leading "$" is dropped. unit scales the figures (PPS prints thousands).
- Rows, by mode:
    table   a line starting with a function code (its figures, or the next line's when the code line wraps);
    rows    a line matching rowpat, group 1 the function code (e.g. Hillsboro's 100.2320.0000);
    blocks  a heading (codepat) opens a function's block; the function's figure is the last line matching dtotal in
            the block (dagg 'last', e.g. Salem-Keizer's "Total Executive Administration Services") or the sum of the
            lines matching it (dagg 'sum', e.g. Tigard-Tualatin's object-group totals).
- fiscal_year is the spring year (2026 = 2025-26). Function codes are kept as printed (sub-functions such as 2321);
  ers_category comes from data/ers/function_crosswalk_OR.csv as in the FTE tool.

Not read: Bend-La Pine and Corvallis (their FTE tables carry no dollars), Medford (dollars only on per-function detail
pages, not parsed yet), Lake Oswego (salary objects only).

Output: data/derived/or_budget_dollars.csv
    slug, district, leaid, document, page, scope, fund, fiscal_year, version, function_code, amount, ers_category

    python -I tools/fetch_or_budget_dollars.py [--only slug,...]
"""
import argparse, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
import pymupdf
from common import DERIVED
from fetch_or_budget_fte import DISTRICTS, DIR, ROOT, lines_of, xc, category, DASH

OBJ_TOTAL = (r'Total (Salaries and Wages|Associated Payroll Costs|Purchased Services|Supplies and Materials|Capital Outlay|'
             r'Other Objects|Other Uses|Transfers|Other)\b(?![A-Za-z ]*(Services|Programs|Support|Administration))')
HEADW = {'actual', 'actuals', 'adopted', 'proposed', 'approved', 'budget', 'fte', 'amended', 'estimated'}
DOLLAR = re.compile(r'^\(?\$?-?\d{1,3}(?:,\d{3})+(?:\.\d+)?\)?$|^\(?\$?-?\d+\)?$')

DDOCS = [
    # PPS (thousands): the 2026-27 book's all-funds and General Fund tables (2025-26 adopted; 2026-27 proposed, adopted
    # unchanged on June 23, 2026), and the 2025-26 book's per-fund tables (2024-25 adopted as "Budget"; 2025-26 proposed).
    dict(slug='pps', file='proposed_2026_27_vol1.pdf', mode='table', unit=1000, title=r'Requirements by Function - All Funds',
         cont=r'Description by Function', fund='All Funds', dcols=[('adopted', 0, 'adopted', 2026), ('proposed', 0, 'adopted', 2027)]),
    dict(slug='pps', file='proposed_2026_27_vol1.pdf', mode='table', unit=1000, title=r'Requirements by Function - 100 - General Funds',
         cont=r'Description by Function', fund='100 - General Funds', scope='general fund',
         dcols=[('adopted', 0, 'adopted', 2026), ('proposed', 0, 'adopted', 2027)]),
    dict(slug='pps', file='proposed_2025_26_vol1_amended.pdf', mode='table', unit=1000,
         title=r'Requirements by Function - \d{3} - .*\(in thousands\)', fund_re=r'- (\d{3} - [^(]*)', cont=r'Description by Function',
         dcols=[('budget', 0, 'adopted', 2025), ('proposed', 0, 'proposed', 2026)]),
    # Salem-Keizer: General Fund requirements detail, function total = the block's last "Total ..." line.
    dict(slug='salem_keizer', file='adopted_2025_26.pdf', mode='blocks', scope='general fund', fund='General Fund',
         title=r'Requirements Detail . General Fund', dtotal=r'^Total ', dagg='first',
         dcols=[('adopted', 0, 'adopted', 2025), ('adopted', 1, 'adopted', 2026)]),
    dict(slug='salem_keizer', file='adopted_2026_27.pdf', mode='blocks', scope='general fund', fund='General Fund',
         title=r'Requirements Detail . General Fund', dtotal=r'^Total ', dagg='first',
         dcols=[('adopted', 0, 'adopted', 2026), ('adopted', 1, 'adopted', 2027)]),
    # Beaverton: the positions tables' budget column (this book's own year only).
    dict(slug='beaverton', file='proposed_2025_26.pdf', mode='table', title=r'ALL FUNDS BUDGETED POSITIONS', fund='ALL FUNDS',
         dcols=[('proposed', 0, 'proposed', 2026)]),
    dict(slug='beaverton', file='proposed_2025_26.pdf', mode='table', title=r'GENERAL FUND BUDGETED POSITIONS', fund='GENERAL FUND',
         scope='general fund', dcols=[('proposed', 0, 'proposed', 2026)]),
    dict(slug='beaverton', file='adopted_2026_27.pdf', mode='table', title=r'ALL FUNDS BUDGETED POSITIONS', fund='ALL FUNDS',
         dcols=[('adopted', 0, 'adopted', 2027)]),
    dict(slug='beaverton', file='adopted_2026_27.pdf', mode='table', title=r'GENERAL FUND BUDGETED POSITIONS', fund='GENERAL FUND',
         scope='general fund', dcols=[('adopted', 0, 'adopted', 2027)]),
    # Hillsboro: General Fund expenditures by function (accounts 100.<function>.0000).
    dict(slug='hillsboro', file='adopted_2025_26.pdf', mode='rows', rowpat=r'^100\.(\d{4})\.', pages=(74, 76), scope='general fund',
         fund='General Fund', dcols=[('budget', 0, 'adopted', 2025), ('adopted', 0, 'adopted', 2026)]),
    dict(slug='hillsboro', file='adopted_2026_27.pdf', mode='rows', rowpat=r'^100\.(\d{4})\.', pages=(75, 77), scope='general fund',
         fund='General Fund', dcols=[('budget', 0, 'adopted', 2026), ('adopted', 0, 'adopted', 2027)]),
    # North Clackamas: General Fund by program, each block's "Total Major Function" line.
    dict(slug='north_clackamas', file='adopted_2025_26.pdf', mode='blocks', pages=(30, 53), scope='general fund', fund='General Fund',
         codepat=r'^([1-5]\d{3}) -', dtotal=r'Total Major Function', dagg='last',
         dcols=[('adopted', 0, 'adopted', 2025), ('adopted', 1, 'adopted', 2026)]),
    dict(slug='north_clackamas', file='adopted_2026_27.pdf', mode='blocks', pages=(31, 53), scope='general fund', fund='General Fund',
         codepat=r'^([1-5]\d{3}) -', dtotal=r'Total Major Function', dagg='last',
         dcols=[('adopted', 0, 'adopted', 2026), ('proposed', 0, 'adopted', 2027)]),
    # Tigard-Tualatin: General Fund requirements report, the sum of each block's object-group totals.
    dict(slug='tigard_tualatin', file='adopted_2025_26.pdf', mode='blocks', pages=(165, 186), scope='general fund', fund='General Fund',
         codepat=r'^([1-5]\d{3}) -', dtotal=r'^\d{3} - (?!.*Total:)', dagg='sum',   # this year's book has no group totals
         dcols=[('adopted', 0, 'adopted', 2025), ('adopted', 1, 'adopted', 2026)]),
    dict(slug='tigard_tualatin', file='adopted_2026_27.pdf', mode='blocks', pages=(158, 185), scope='general fund', fund='General Fund',
         codepat=r'^([1-5]\d{3}) -', dtotal=r'^\d{3} - .*Total:', dagg='sum',
         dcols=[('adopted', 0, 'adopted', 2026), ('adopted', 1, 'adopted', 2027)]),
    # Greater Albany: General Fund expenditures by function.
    dict(slug='greater_albany', file='adopted_2025_26.pdf', mode='rows', rowpat=r'\b(\d{4}) - ', pages=(31, 32), scope='general fund',
         fund='General Fund', dcols=[('#', 2, 'adopted', 2025), ('#', 7, 'adopted', 2026)]),
    # (the 2026-27 book's second page labels its adopted column "Approved": columns by position, the 3rd and 8th
    # header words: Actuals, Actuals, Adopted, FTE, Proposed, FTE, Approved, Adopted)
    dict(slug='greater_albany', file='adopted_2026_27.pdf', mode='rows', rowpat=r'\b(\d{4}) - ', pages=(32, 33), scope='general fund',
         fund='General Fund', dcols=[('#', 2, 'adopted', 2026), ('#', 7, 'adopted', 2027)]),
    # West Linn-Wilsonville: General Fund requirements by function/object, each block's "Total Function:" line.
    dict(slug='west_linn_wilsonville', file='adopted_2025_26.pdf', mode='blocks', pages=(55, 111), scope='general fund', fund='General Fund',
         codepat=r'^([1-5]\d{3}) -', dtotal=r'Total Function:', dagg='last',
         dcols=[('adopted', 0, 'adopted', 2025), ('adopted', 1, 'adopted', 2026)]),
    dict(slug='west_linn_wilsonville', file='adopted_2026_27.pdf', mode='blocks', pages=(44, 99), scope='general fund', fund='General Fund',
         codepat=r'^([1-5]\d{3}) -', dtotal=r'Total Function:', dagg='last',
         dcols=[('adopted', 0, 'adopted', 2026), ('adopted', 1, 'adopted', 2027)]),
    # Springfield: General Fund function detail.
    dict(slug='springfield', file='adopted_2025_26.pdf', mode='table', title=r'GENERAL FUND FUNCTION DETAIL', scope='general fund',
         fund='GENERAL FUND', dcols=[('adopted', 0, 'adopted', 2025), ('adopted', 1, 'adopted', 2026)]),
    dict(slug='springfield', file='adopted_2026_27.pdf', mode='table', title=r'GENERAL FUND FUNCTION DETAIL', scope='general fund',
         fund='GENERAL FUND', dcols=[('adopted', 0, 'adopted', 2026), ('adopted', 1, 'adopted', 2027)]),
    # Reynolds: each function's "TOTAL FUNCTION" line, General Fund until its fund total.
    dict(slug='reynolds', file='adopted_2025_26.pdf', mode='rows', rowpat=r'\b(\d{4}) TOTAL FUNCTION', gf_end=r'FUND 100 TOTAL',
         dcols=[('adopted', 0, 'adopted', 2025), ('adopted', 1, 'adopted', 2026)]),
    dict(slug='reynolds', file='adopted_2026_27.pdf', mode='rows', rowpat=r'^(\d{4}) TOTAL FUNCTION', pages=(17, 40), gf_end=r'FUND 200 REQUIREMENTS',
         dcols=[('adopted', 0, 'adopted', 2026), ('adopted', 1, 'adopted', 2027)]),
    # Oregon City: General Fund function x object, each function's "Total Function <code>:" line.
    dict(slug='oregon_city', file='adopted_2024_25.pdf', mode='rows', rowpat=r'Total Function (\d{4}):', pages=(58, 83), scope='general fund',
         fund='General Fund', dcols=[('budget', 0, 'adopted', 2024), ('adopted', 0, 'adopted', 2025)]),
    dict(slug='oregon_city', file='adopted_2025_26.pdf', mode='rows', rowpat=r'Total Function (\d{4}):', pages=(66, 91), scope='general fund',
         fund='General Fund', dcols=[('budget', 0, 'adopted', 2025), ('adopted', 0, 'adopted', 2026)]),
    dict(slug='oregon_city', file='adopted_2026_27.pdf', mode='rows', rowpat=r'Total Function (\d{4}):', pages=(66, 90), scope='general fund',
         fund='General Fund', dcols=[('budget', 0, 'adopted', 2026), ('adopted', 0, 'adopted', 2027)]),
    # Redmond: General Fund requirements by function x object, each block's last "Total ...:" line.
    dict(slug='redmond', file='adopted_2025_26.pdf', mode='blocks', title=r'General Fund Requirements By Function', scope='general fund',
         fund='General Fund', codepat=r'^(\d{4}) - ?[A-Za-z]', dtotal=r'^Total .*:', dagg='first',
         dcols=[('adopted', 0, 'adopted', 2025), ('adopted', 1, 'adopted', 2026)]),
    dict(slug='redmond', file='adopted_2026_27.pdf', mode='blocks', title=r'General Fund Requirements By Function', scope='general fund',
         fund='General Fund', codepat=r'^(\d{4}) - ?[A-Za-z]', dtotal=r'^Total .*:', dagg='first',
         dcols=[('adopted', 0, 'adopted', 2026), ('adopted', 1, 'adopted', 2027)]),
]


def header(lines):
    """The page's column words, as [(x, word)] left to right: the line with the most header words (the lowest such
    line at a tie, as titles sit above tables), with the header words of lines within 12 points of it (headers set
    on two lines)."""
    best, by, score = [], None, 0
    for y, ws in lines:
        h = [(xc(w), w[4].lower().strip(',')) for w in ws if w[4].lower().strip(',') in HEADW]
        sc = sum(1 for _, w in h if w != 'fte')   # column names count; a line of FTE labels alone is not the header
        if sc >= 2 and sc >= score:
            best, by, score = h, y, sc
    if not best:
        return None
    for y, ws in lines:
        if y != by and abs(y - by) <= 12:
            best += [(xc(w), w[4].lower().strip(',')) for w in ws if w[4].lower().strip(',') in HEADW]
    return sorted(best)


def targets(head, dcols):
    """Map each header word index to (version, year) for the dollar columns wanted."""
    out = {}
    for word, k, ver, yr in dcols:
        if word == '#':   # by position among the header words (for a book whose labels are misprinted)
            if len(head) > k:
                out[k] = (ver, yr)
            continue
        idx = [i for i, (x, w) in enumerate(head) if w == word]
        if len(idx) > k:
            out[idx[k]] = (ver, yr)
    return out


def values(ws, head, tg, tol):
    """{(version, year): amount} for one line's dollar figures."""
    out = {}
    for w in ws:
        t = w[4]
        if t in DASH:
            v = 0.0
        elif DOLLAR.match(t) and not (re.search(r'\.\d', t) and ',' not in t):
            s = t.replace('$', '').replace(',', '')
            v = -float(s.strip('()')) if s.startswith('(') else float(s)
        else:
            continue
        x = xc(w)
        i = min(range(len(head)), key=lambda j: abs(head[j][0] - x))
        if abs(head[i][0] - x) <= tol and i in tg:
            out[tg[i]] = out.get(tg[i], 0.0) + v
    return out


def read(d, doc):
    tol = doc.get('tol', 45)
    lo, hi = doc.get('pages', (1, len(d)))
    rec, gf, head, tg = {}, True, None, {}
    code, block_vals, fund, name = None, {}, doc.get('fund', ''), ''

    def add(c, vals, page):
        if c is None or c.endswith('000'):
            return
        for (ver, yr), v in vals.items():
            k = (c, ver, yr, gf, fund)
            r = rec.setdefault(k, dict(page=page, function_code=c, version=ver, fiscal_year=yr, amount=0.0,
                                       fund=fund if not doc.get('gf_end') else ('General Fund' if gf else 'other funds')))
            r['amount'] += v * doc.get('unit', 1)

    def close(page):
        nonlocal block_vals
        if code and block_vals:
            add(code, block_vals, page)
        block_vals = {}

    in_table = False
    for i in range(lo - 1, hi):
        page = d[i]
        text = page.get_text()
        lines = lines_of(page)
        if doc.get('title'):
            tl = [(y, ' '.join(w[4] for w in ws)) for y, ws in lines if re.search(doc['title'], ' '.join(w[4] for w in ws))]
            if tl:
                in_table = True
                if doc.get('fund_re'):
                    m = re.search(doc['fund_re'], tl[0][1])
                    fund = m.group(1).strip() if m else fund
            elif not (in_table and doc.get('cont') and re.search(doc['cont'], text)):
                in_table = False
                if doc['mode'] == 'blocks':
                    close(i + 1); code = None
                continue
        h = header(lines)
        if h:
            head, tg = h, targets(h, doc['dcols'])
        if not head or not tg:
            continue
        pending = None
        for y, ws in lines:
            t = ' '.join(w[4] for w in ws)
            if doc.get('gf_end') and re.search(doc['gf_end'], t):
                if doc['mode'] == 'blocks':
                    close(i + 1); code = None
                gf = False
            if doc['mode'] == 'rows':
                m = re.search(doc['rowpat'], t)
                if m:
                    add(m.group(1), values(ws, head, tg, tol), i + 1)
            elif doc['mode'] == 'table':
                lead = ws[0][4]
                if re.match(r'^\d{4}$', lead) and ws[0][0] < 130:
                    v = values(ws[1:], head, tg, tol)
                    if v:
                        add(lead, v, i + 1); pending = None
                    else:
                        pending = (lead, y)
                elif pending and y - pending[1] < 22 and not re.search(r'(?i)total', t):
                    v = values(ws, head, tg, tol)
                    if v:
                        add(pending[0], v, i + 1); pending = None
            else:   # blocks
                m = re.search(doc.get('codepat', r'^(\d{4}) ?[-–] ?[A-Za-z]'), t)
                if m:
                    close(i + 1)
                    code = m.group(1)
                    name = re.sub(r'[^a-z]', '', t[m.end(1):].lower())[:14]
                    continue
                if code and doc.get('dagg') == 'first':
                    # the function's own total: the first "Total ..." line in its block that is not an object group's
                    # subtotal (Salaries and Wages, Associated Payroll Costs, ...); district-wide totals come after it
                    if not block_vals and re.match(r'Total ', t) and not re.match(OBJ_TOTAL, t):
                        block_vals = values(ws, head, tg, tol)
                    continue
                if code and doc.get('dagg') == 'name':
                    # the function's own total: "Total <the heading's name>"
                    if t.lower().startswith('total') and name and re.sub(r'[^a-z]', '', t[5:].lower()).startswith(name):
                        block_vals = values(ws, head, tg, tol)
                    continue
                if code and re.search(doc['dtotal'], t):
                    v = values(ws, head, tg, tol)
                    if doc.get('dagg') == 'sum':
                        for k, x in v.items():
                            block_vals[k] = block_vals.get(k, 0.0) + x
                    else:
                        block_vals = v
    if doc['mode'] == 'blocks':
        close(hi)
    return list(rec.values())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', default='')
    a = ap.parse_args()
    only = set(filter(None, a.only.split(',')))
    X = pd.read_csv(os.path.join(ROOT, 'data', 'ers', 'function_crosswalk_OR.csv'), dtype=str)
    cat = dict(zip(X.function_code, X.ers_category))
    recs = []
    for doc in DDOCS:
        if only and doc['slug'] not in only:
            continue
        path = os.path.join(DIR, doc['slug'], doc['file'])
        if not os.path.exists(path):
            print('missing', path); continue
        district, leaid = DISTRICTS[doc['slug']]
        got = read(pymupdf.open(path), doc)
        for r in got:
            recs.append(dict(slug=doc['slug'], district=district, leaid=leaid, document=doc['file'], scope=doc.get('scope', 'all funds'),
                             **r, ers_category=category(r['function_code'], cat)))
        print(f"{doc['slug']:<22} {doc['file']:<34} {len(got):4} values")
    R = pd.DataFrame(recs)
    out = os.path.join(DERIVED, 'or_budget_dollars.csv')
    if only and os.path.exists(out):
        old = pd.read_csv(out, dtype={'leaid': str, 'function_code': str})
        R = pd.concat([old[~old.slug.isin(only)], R])
    R = R[['slug', 'district', 'leaid', 'document', 'page', 'scope', 'fund', 'fiscal_year', 'version', 'function_code', 'amount', 'ers_category']]
    R['amount'] = R.amount.round(0)
    R.to_csv(out, index=False, lineterminator='\n')
    print('wrote', out, len(R), 'rows')
    S = R.assign(lm=R.amount.where(R.ers_category == 'lm', 0)).groupby(['slug', 'document', 'scope', 'fund', 'version', 'fiscal_year'])[['amount', 'lm']].sum()
    print((S / 1e6).round(2).to_string())


if __name__ == '__main__':
    main()
