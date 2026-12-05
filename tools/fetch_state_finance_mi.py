"""Michigan: every district's spending by function, year-end actual, from MDE's Bulletin 1011 data export ("Analysis
of Michigan Public Schools Revenues and Expenditures", one row per district and fund, from the districts' audited
Form B (FID) reports;
https://www.michigan.gov/mde/services/financial-management/state-aid/publications/bulletin-1011-analysis-of-michigan-public-schools-revenue-and-expenditures).
Bulletin 1014 (the same data ranked per pupil) is downloaded too, for its pupil FTE.

Bulletin 1011 fields (layout file b1011fields.xlsx) give each function group's total and salaries (object 1xxx):
  11x basic, 12x added needs (special education, compensatory, CTE), 13x adult education; 21x pupil services,
  22x instructional staff support, 23x general administration, 24x school administration, 25x business
  administration, 26x operations and maintenance (salaries not published), 27x transportation, 28x-29x central and
  other support services, of which 293 athletics and 297 food service are given separately; 3xx community services,
  45x facilities acquisition, capital outlay (object 6xxx), debt (51x).
Benefits (object 2xxx) are given only for instruction (1xx) and support services (2xx, 45x) as a whole: they are
written as memo rows (function_code 'BEN-1xx', 'BEN-2xx', object_group 'benefits', no 'total' row) and are already
inside the function totals: don't add them.
Function '28x-29x' is 28x central support (281 planning/research, 282 communications, 283 personnel/HR, 284 data
processing/IT, 285 pupil accounting) plus 29x other support, less 293 and 297. It mixes L&M (HR, communications,
planning) with shared services (IT), so it is 'shared_services' in the crosswalk and an upper bound for L&M in the
summary. Its salaries are written only where the fund has no athletics or food spending (the published salaries
for 28x-29x include those).

program_or_location 'all' (no building split). fund_scope 'general fund' (fund 11, B1011 fund 1) and 'special
revenue funds' (food service, athletics: B1011 fund 2). Debt service and capital project funds are left out.

    python -I tools/fetch_state_finance_mi.py [--refresh] [--year 2025]
"""
import argparse, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
from common import RAW, get
from state_finance_common import write_outputs, summarize, leaid_map

BASE = 'https://mdoe.state.mi.us/SAMSPublic/Reports/others/'
DIR = os.path.join(RAW, 'state_finance', 'MI')
FUNDS = {1: 'general fund', 2: 'special revenue funds (food service, athletics)'}
# function_code: (name, total field, salaries field, ERS category, note)
FN = {
    '11x': ('Basic programs (instruction)', 'BASINS', 'SALBASINS', 'school', 'K-12 classroom instruction'),
    '12x': ('Added needs (special education, compensatory, CTE)', 'ADDINS', 'SALADDINS', 'school', 'includes center-based special education'),
    '13x': ('Adult education', 'AEINS', 'SALAEINS', 'excluded', 'ERS covers K-12'),
    '21x': ('Pupil services', 'TOTPUPSVC', 'SALPUPSVC', 'school', 'counselors, social workers, nurses, psychologists, speech (ERS places psychologists and therapists in shared services)'),
    '22x': ('Instructional staff support', 'TOTINSSTF', 'SALINSSTF', 'school_on_central', 'curriculum, instructional improvement, libraries, instruction-related technology: mostly central staff serving schools'),
    '23x': ('General administration', 'TOTGENADM', 'SALGENADM', 'lm', 'board (231) and executive administration (232: superintendent, deputies)'),
    '24x': ('School administration', 'TOTSCHADM', 'SALSCHADM', 'school', "principals' offices"),
    '25x': ('Business administration', 'TOTBUSADM', 'SALBUSADM', 'lm', 'fiscal services, purchasing, internal services'),
    '26x': ('Operations and maintenance', 'TOTOPNMNT', None, 'operations', 'salaries not published'),
    '27x': ('Pupil transportation', 'TOTTRANS', 'SALTRANS', 'operations', ''),
    '28x-29x': ('Central and other support services (less athletics and food)', None, None, 'shared_services',
                'mixed: 283 HR, 282 communications, 281 planning are L&M; 284 data processing is shared services. Upper bound for L&M'),
    '293': ('Athletics', 'SCHATH', None, 'excluded', 'ERS excludes extracurricular'),
    '297': ('Food service', 'SCHLUNCH', None, 'operations', ''),
    '3xx': ('Community services', 'COMMSVC', None, 'excluded', ''),
    '45x': ('Facilities acquisition', 'TOTFACACQ', 'SALFACACQ', 'excluded', 'capital'),
    'CAP': ('Capital outlay (object 6xxx)', 'CAPOUTLAY', None, 'excluded', 'capital'),
    'BEN-1xx': ('Employee benefits, instruction (memo: inside function totals)', None, None, 'excluded', 'memo row, already in 11x-13x'),
    'BEN-2xx': ('Employee benefits, support services (memo: inside function totals)', None, None, 'excluded', 'memo row, already in 2xx and 45x'),
}

ap = argparse.ArgumentParser()
ap.add_argument('--refresh', action='store_true')
ap.add_argument('--year', type=int, default=2025, help='fiscal (spring) year, 2025 = 2024-25')
a = ap.parse_args()
yy = f'{a.year % 100:02d}'
p11 = os.path.join(DIR, f'{yy}_Bulletin1011Export.xlsx'); get(BASE + f'{yy}_Bulletin1011Export.xlsx', p11, a.refresh)
p14 = os.path.join(DIR, f'{yy}_Bulletin1014Export.xlsx'); get(BASE + f'{yy}_Bulletin1014Export.xlsx', p14, a.refresh)

B = pd.read_excel(p11, header=1, dtype={'DCode': str})
B = B[B.DCode.notna() & B.DCode.str.fullmatch(r'\d{5}') & B.Fund.isin(FUNDS)].copy()
num = [c for c in B.columns if c not in ('DCode', 'District Name', 'Fund')]
B[num] = B[num].apply(pd.to_numeric, errors='coerce')
# the published totals add up: functions to support services, instruction + support to current operating
assert ((B[['TOTPUPSVC', 'TOTINSSTF', 'TOTSCHADM', 'TOTGENADM', 'TOTBUSADM', 'TOTFACACQ', 'TOTOPNMNT', 'TOTTRANS', 'SSOTOT']].fillna(0).sum(axis=1)
         - B.TOTSS.fillna(0)).abs() < 1).all()
assert ((B.ITOT + B.TOTSS - B.TOTCUROPEX).abs() < 1).all()

rows = []
for _, r in B.iterrows():
    base = dict(state_dist_code=r.DCode, district_b=r['District Name'], fund_scope=FUNDS[r.Fund])

    def add(code, obj, v):
        if pd.notna(v) and abs(v) > 0.004:
            rows.append(dict(base, function_code=code, object_group=obj, amount=float(v)))
    for code, (name, tf, sf, cat, note) in FN.items():
        if tf:
            add(code, 'total', r[tf])
            if sf: add(code, 'salaries', r[sf])
    other = r.SSOTOT - r.SCHATH - r.SCHLUNCH
    add('28x-29x', 'total', other)
    if (r.SCHATH or 0) == 0 and (r.SCHLUNCH or 0) == 0:
        add('28x-29x', 'salaries', r.SSOSAL)
    add('BEN-1xx', 'benefits', r.EMPBENINS)
    add('BEN-2xx', 'benefits', r.TOTEBSUP)
F = pd.DataFrame(rows)
F['state'], F['fiscal_year'], F['basis'], F['program_or_location'] = 'MI', a.year, 'actual', 'all'
M = leaid_map('MI')
F['leaid'] = F.state_dist_code.map(lambda c: M.get(c, (None, None))[0])
F['district'] = F.district_b
F['function_name'] = F.function_code.map(lambda c: FN[c][0])
X = pd.DataFrame([dict(state='MI', function_code=c, function_name=v[0], ers_category=v[3], note=v[4]) for c, v in FN.items()])
print(f'MI actual FY{a.year}: general fund current operating ${B[B.Fund == 1].TOTCUROPEX.sum() / 1e9:,.2f}B in {B.DCode.nunique()} districts and PSAs')
F = write_outputs(F, X, 'MI')

P = pd.read_excel(p14, header=1, dtype={'DCode': str}).set_index('DCode')


def b1014(g, lea):
    code = g.state_dist_code.iloc[0]
    if code not in P.index: return
    r = B[(B.DCode == code) & (B.Fund == 1)].iloc[0]
    print(f'      Bulletin 1014: pupil FTE {P.loc[code, "AVG FTE"]:,.0f}, administration (23x-25x and central) ${P.loc[code, "AVG ADM"]:,.0f}'
          f' per pupil. General fund 28x-29x salaries (incl. athletics) ${r.SSOSAL / 1e6:,.1f}M; all general fund salaries ${r.TOTSALCOE / 1e6:,.0f}M')


print('\nPriority districts (CCD 2024-25 enrollment):')
summarize(F, X, 'MI', lm_high=('28x-29x',), extra=b1014)
