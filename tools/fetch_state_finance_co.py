"""Colorado: every district's year-end actual spending by program (function), all funds, from CDE's "School District
Revenues and Expenditures" comparison workbooks (https://ed.cde.state.co.us/cdefinance/revexp; the latest year,
FY2024-25, is the page's first section, and the fetcher reads its links from the page).

Workbooks used (one block of rows per district; the "Amount" or "Total" row is taken):
  IVA  Instructional Expenditures by Object (All Funds): instruction (programs 0010-2099) by object: salaries (01xx),
       benefits (02xx), purchased services (03xx-05xx), supplies (06xx except 0632, 0633, plus 0735), capital outlay
       (07xx, part) and other (08xx-09xx). Capital and other are 'other' here.
  IIIA Instructional Expenditures by Location: instruction by type of location. Schools (elementary, middle, high,
       vocational, online, combination) are 'school'; centralized services, service centers, district-wide costs
       and other operational units are 'central'.
  IVB  Support Program Expenditures (All Funds): pupil support (2100), instructional staff (2200), general
       administration (2300), school administration (2400), operations and maintenance (2600), transportation (2700),
       food services (3100) and "Other Support" (taken here as 2500 business, 2800 central and 2900 other support,
       which the workbook doesn't separate). Totals only, no location.
  IVC  All Program Expenditures: community services (3300-3499) and other expenditures (facilities, debt, transfers
       and other uses), totals only.

Object groups exist for instruction only, and only for the district as a whole: instruction has 'total' rows by
location (school, central) and object rows at 'all' with no 'all' total, so its object rows sum to the sum of its two
location totals. Every other program has one 'total' row at 'all'. fund_scope is 'all funds'. Colorado's
district-authorized charter schools are reported within their districts (Denver had 20,316 charter K-12 students in
fall 2025), so per-student figures should use enrollment with charters (CDE's membership count is in the workbooks).
CDE publishes no statewide budget file; the Financial Transparency site (school and district by program and object)
is a browser application: docs/finance-browser-recipe.md.

    python -I tools/fetch_state_finance_co.py [--refresh]
"""
import argparse, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import openpyxl
import pandas as pd
from common import RAW, get
from state_finance_common import write_outputs, summarize, leaid_map

PAGE = 'https://ed.cde.state.co.us/cdefinance/revexp'
HOST = 'https://ed.cde.state.co.us'
DIR = os.path.join(RAW, 'state_finance', 'CO')
PEERS = ['0803360', '0802490']   # Denver, Boulder Valley
FALLBACK = (2025, {   # FY2024-25 links, if the page can't be read
    'IVA': '/fs/resource-manager/view/8028503f-03d7-4147-94f4-96bf41182dc3',
    'IIIA': '/fs/resource-manager/view/4b992569-fd5b-4e76-a09b-a64b8510822d',
    'IVB': '/fs/resource-manager/view/054baec5-0f52-4d41-9e0d-5ee6b1f4b0da',
    'IVC': '/fs/resource-manager/view/a0f30cf1-6e52-4e27-9a89-0c47995baa5f'})
TITLES = {'IVA': 'Comparison of Instructional Expenditures by Object', 'IIIA': 'Comparison of Instructional Expenditures by Location',
          'IVB': 'Comparison of Support Program Expenditures', 'IVC': 'Comparison of All Program Expenditures'}

FUNC = {  # code: (name, ERS category, note)
    '0010-2099': ('Instruction', 'school', 'all instructional programs (regular, special education, ELL, gifted, vocational); at centralized and district-wide locations, school_on_central'),
    '2100': ('Pupil support services', 'school', 'counselors, health, psychologists, speech, social work (no location split: counted as school)'),
    '2200': ('Instructional staff support services', 'shared_services', 'curriculum development, instructional coaching, staff training, libraries and media (debatable: curriculum directors are L&M in ERS)'),
    '2300': ('General administration', 'lm', 'board, superintendent and executive administration'),
    '2400': ('School administration', 'school', "principals' offices"),
    '2500/2800/2900': ('Other support services (business, central, other)', 'shared_services',
                       'fiscal, purchasing, HR, communications, planning (ERS L&M) mixed with IT and data processing (shared services); not separable in these workbooks, so counted in the summary\'s upper bound'),
    '2600': ('Operations and maintenance', 'operations', ''),
    '2700': ('Pupil transportation', 'operations', ''),
    '3100': ('Food services', 'operations', ''),
    '3300-3499': ('Community services', 'excluded', ''),
    'other': ('Other expenditures (facilities, debt, transfers and other uses)', 'excluded', ''),
}
SUPPORT_COLS = ['2100', '2200', '2300', '2400', '2600', '2700', '3100', '2500/2800/2900']   # IVB, in column order
OBJ_COLS = ['salaries', 'benefits', 'purchased_services', 'supplies', 'other', 'other']        # IVA: capital, other
LOC_COLS = ['school'] * 6 + ['central'] * 4                                                     # IIIA


def links():
    """(fiscal year, {workbook: link}) from the revenue and expenditure page's first (latest) section."""
    try:
        t = get(PAGE).decode('utf-8', 'replace')
        i = t.index('Fiscal Year 20')
        fy = 2000 + int(t[i + 12:i + 16][2:]) + 1
        sec = t[i:t.index('Prior Years', i) if 'Prior Years' in t[i:] else i + 20000]
        L = {}
        for href, txt in re.findall(r'href="(/fs/resource-manager/view/[0-9a-f-]+)"[^>]*>(.*?)</a>', sec, re.S):
            txt = re.sub(r'<[^>]+>|&nbsp;|\s+', ' ', txt).strip()
            for k, title in TITLES.items():
                if txt.startswith(title) and k not in L:
                    L[k] = href
        if len(L) == 4:
            return fy, L
        print('  CO: the page has', sorted(L), '- using the FY2024-25 links')
    except Exception as e:
        print('  CO: could not read', PAGE, e)
    return FALLBACK


def rows(path, label, sheet):
    """{district code: [values after the label columns]} for each district's row whose 4th cell is label, from the
    first sheet whose name contains sheet; '_names' maps codes to CDE's district names."""
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    out = {}
    for ws in wb.worksheets:
        if sheet not in ws.title:
            continue
        for r in ws.iter_rows(values_only=True):
            if r and isinstance(r[0], str) and re.fullmatch(r'\d{4}', r[0].strip()) and isinstance(r[3], str) and r[3].strip() == label:
                out[r[0].strip()] = list(r[6:])
            elif r and isinstance(r[0], str) and re.fullmatch(r'\d{4}', r[0].strip()) and r[2] is None and isinstance(r[4], str):
                out.setdefault('_names', {})[r[0].strip()] = r[4].strip()
        if out:
            return out, ws.title
    return out, None


ap = argparse.ArgumentParser()
ap.add_argument('--refresh', action='store_true')
a = ap.parse_args()

fy, L = links()
P = {}
for k, href in L.items():
    P[k] = os.path.join(DIR, f'fy{fy}_{k}.xlsx')
    body = get(HOST + href, P[k], a.refresh)
    if body[:2] != b'PK':
        raise SystemExit(f'CO {k}: not an Excel file ({HOST + href})')

recs = []
A, sh = rows(P['IVA'], 'Amount', 'Object'); names = A.pop('_names')
assert 'Object' in sh, sh
for d, v in A.items():
    for g, x in zip(OBJ_COLS, v[:6]):
        recs.append((d, '0010-2099', g, 'all', x or 0.0))
    instr_total = v[6] or 0.0
    A[d] = instr_total
B, sh = rows(P['IIIA'], 'Total', 'Location'); B.pop('_names', None)
assert 'Location' in sh, sh
for d, v in B.items():
    for loc in ('school', 'central'):
        recs.append((d, '0010-2099', 'total', loc, sum((x or 0.0) for x, l in zip(v[:10], LOC_COLS) if l == loc)))
    assert abs((v[10] or 0) - A.get(d, 0)) < 2, f'{d}: instruction by location {v[10]} vs by object {A.get(d)}'
C, sh = rows(P['IVB'], 'Amount', 'Support'); C.pop('_names', None)
assert 'Support' in sh, sh
for d, v in C.items():
    for code, x in zip(SUPPORT_COLS, v[:8]):
        recs.append((d, code, 'total', 'all', x or 0.0))
    assert abs(sum((x or 0) for x in v[:8]) - (v[8] or 0)) < 2, d
Dd, sh = rows(P['IVC'], 'Amount', 'All Prog'); Dd.pop('_names', None)
assert 'All Prog' in sh, sh
for d, v in Dd.items():
    recs.append((d, '3300-3499', 'total', 'all', v[2] or 0.0))
    recs.append((d, 'other', 'total', 'all', v[3] or 0.0))
    assert abs((v[0] or 0) - A.get(d, 0)) < 2 and abs((v[1] or 0) - (C.get(d, [0] * 9)[8] or 0)) < 2, d

F = pd.DataFrame(recs, columns=['state_dist_code', 'function_code', 'object_group', 'program_or_location', 'amount'])
F['amount'] = pd.to_numeric(F.amount, errors='coerce').fillna(0.0)
F = F[F.state_dist_code != '0000']
print(f'CO actual FY{fy}: ${F[F.object_group == "total"].amount.sum() / 1e9:,.2f}B (all funds, all programs) in '
      f'{F.state_dist_code.nunique()} districts and BOCES')
M = leaid_map('CO')
F['leaid'] = F.state_dist_code.map(lambda c: M.get(c, (None, None))[0])
F['district'] = F.state_dist_code.map(lambda c: M.get(c, (None, names.get(c, 'CDE ' + c)))[1])
F['state'], F['fiscal_year'], F['basis'], F['fund_scope'] = 'CO', fy, 'actual', 'all funds'
F['function_name'] = F.function_code.map(lambda c: FUNC[c][0])
X = pd.DataFrame([dict(state='CO', function_code=c, function_name=v[0], ers_category=v[1], note=v[2]) for c, v in FUNC.items()])
F = write_outputs(F, X, 'CO')

print('\nPriority districts (CCD 2024-25 enrollment, charters included); L&M = general administration (2300) only;'
      ' upper bound adds other support (2500/2800/2900); no salaries outside instruction:')
summarize(F, X, 'CO', lm_high=('2500/2800/2900',), leaids=PEERS)
