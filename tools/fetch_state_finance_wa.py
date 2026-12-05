"""Washington: every district's general fund spending by activity (function), object and location, year-end actual
(F-196) and budget (F-195), from OSPI's SAFS data files (https://ospi.k12.wa.us/safs-data-files).

Files (CSV, one row per district x program x activity x object [x school]):
  actual  "Actuals Child General Fund Expenditures" 2024-25: adds the school code (building) to each row, and sums to
          the district-level "Actuals General Fund Expenditures" file. School codes under 1500 are district offices
          (the S-275's rule, as in tools/fetch_state_staff_wa.py): program_or_location 'central'; 1500 and up 'school'.
  budget  "Budget General Fund Expenditures" 2026-27 (F-195 as adopted, by district, program, activity and object;
          no location: 'all').
Codes from OSPI's "F-196 Codes" workbook: objects 2 certificated and 3 classified salaries (salaries), 4 benefits and
payroll taxes, 5 supplies, 7 purchased services, 8 travel, 9 capital outlay, 0/1 debit/credit transfers (8, 9, 0, 1
are 'other'; transfers move costs between activities, e.g. print shop charges back to users, and net to zero in a
district).

function_code is the 2-digit activity, except where the program says ERS excludes everything in it: 'PK' (programs
09 Transition to Kindergarten, 22/25 Infants and Toddlers, 61 Head Start, 88 Early Learning) and 'CS' (81 public radio,
86 community schools, 89 other community services). The crosswalk is written to data/ers/function_crosswalk_WA.csv.
fund_scope 'general fund' (WA's general fund includes food service and transportation; capital projects, debt service
and ASB funds are separate and not here).

    python -I tools/fetch_state_finance_wa.py [--refresh]
"""
import argparse, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
from common import RAW, DERIVED, get
from state_finance_common import write_outputs, summarize, leaid_map, _flag

BASE = 'https://ospi.k12.wa.us/sites/default/files/'
SRC = {('actual', 2025): '2025-12/24-25-actuals-child-general-fund-expenditures.csv',
       ('budget', 2027): '2026-10/26-27_budgetgeneralfundexpenditures.csv'}
CODES = '2025-12/24-25f196codes.xlsx'
DIR = os.path.join(RAW, 'state_finance', 'WA')
OBJ = {'2': 'salaries', '3': 'salaries', '4': 'benefits', '5': 'supplies', '7': 'purchased_services',
       '8': 'other', '9': 'other', '0': 'other', '1': 'other'}
PREK = {'09', '22', '25', '61', '88'}
COMM = {'81', '86', '89'}

# activity -> (ERS category, note). Location decides school vs central where the category depends on it; the summary
# counts L&M only at central offices.
XW = {
    '11': ('lm', 'board of directors: board, elections, audit and legal costs'),
    '12': ('lm', "superintendent's office"),
    '13': ('lm', 'business office: budget, accounting, payroll, purchasing, risk management'),
    '14': ('lm', 'human resources'),
    '15': ('lm', 'public relations / communications'),
    '21': ('lm', 'supervision of instruction: program directors and their staff (ERS: academic leadership is L&M); at schools it is school'),
    '22': ('shared_services', 'learning resources (libraries, media); at schools it is school'),
    '23': ('school', "principal's office; at the district office, school_on_central"),
    '24': ('school', 'guidance and counseling'),
    '25': ('school', 'pupil management'),
    '26': ('school', 'health and related services (nurses, therapists; ERS places psychologists and therapists in shared services)'),
    '27': ('school', 'teaching; at the district office, school_on_central (itinerant and special program teachers)'),
    '28': ('excluded', 'extracurricular: ERS excludes coaches and activities'),
    '29': ('excluded', 'payments to other school districts (tuition)'),
    '31': ('school_on_central', 'instructional professional development (coaches, trainers)'),
    '32': ('shared_services', 'instructional technology'),
    '33': ('school_on_central', 'curriculum development'),
    '34': ('school_on_central', 'state-funded professional learning days (mostly teachers)'),
    '35': ('operations', 'pupil safety (security, crossing guards)'),
    '58': ('shared_services', 'remote learning operations'),
    '66': ('operations', 'E-Rate (telecommunications)'),
    '72': ('shared_services', 'information systems (IT, data processing)'),
    '73': ('shared_services', 'printing'),
    '74': ('shared_services', 'warehousing and distribution'),
    '75': ('operations', 'motor pool'),
    '83': ('excluded', 'interest (debt)'), '84': ('excluded', 'principal (debt)'), '85': ('excluded', 'debt service'),
    '91': ('excluded', 'public activities (community)'),
    'PK': ('excluded', 'pre-K programs (09, 22, 25, 61, 88), all activities: ERS excludes pre-K'),
    'CS': ('excluded', 'community service programs (81, 86, 89), all activities'),
}
for a in ('41', '42', '44', '49'): XW[a] = ('operations', 'food service')
for a in ('51', '52', '53', '56', '59'): XW[a] = ('operations', 'pupil transportation')
for a in ('61', '62', '63', '64', '65', '67', '68', '69'): XW[a] = ('operations', 'maintenance, operations, utilities, security')

ap = argparse.ArgumentParser()
ap.add_argument('--refresh', action='store_true')
a = ap.parse_args()

cz = os.path.join(DIR, os.path.basename(CODES))
get(BASE + CODES, cz, a.refresh)
acts = pd.read_excel(cz, sheet_name='Activities', header=1, dtype=str).dropna(subset=['Activity Code'])
ANAME = dict(zip(acts['Activity Code'].str.strip(), acts['Description'].str.strip()))
ANAME.update({'PK': 'Pre-K programs (all activities)', 'CS': 'Community service programs (all activities)'})

frames = []
for (basis, fy), rel in SRC.items():
    p = os.path.join(DIR, os.path.basename(rel))
    get(BASE + rel, p, a.refresh)
    R = pd.read_csv(p, dtype=str, encoding='utf-8-sig')
    dist = 'County District Code' if 'County District Code' in R else 'OSPI Legacy Code'
    R = R.rename(columns={dist: 'state_dist_code', 'Activity Code': 'act', 'Object Code': 'obj', 'Program Code': 'prog'})
    if 'Fund Code' in R:
        assert set(R['Fund Code']) == {'1'}, 'general fund only expected'
    R['amount'] = pd.to_numeric(R.Amount, errors='coerce').fillna(0.0)
    for c in ('state_dist_code', 'act', 'obj', 'prog'):
        R[c] = R[c].str.strip()
    R['state_dist_code'] = R.state_dist_code.str.zfill(5)
    R['prog'] = R.prog.str.zfill(2)
    R['act'] = R.act.str.zfill(2)
    R = R[R.state_dist_code.str.fullmatch(r'\d{5}')]
    R['function_code'] = R.act.where(~R.prog.isin(PREK), 'PK').where(~R.prog.isin(COMM), 'CS')
    if 'School Code' in R:
        R['program_or_location'] = (pd.to_numeric(R['School Code'], errors='coerce').fillna(0) >= 1500).map({True: 'school', False: 'central'})
    else:
        R['program_or_location'] = 'all'
    R['object_group'] = R.obj.map(OBJ)
    assert R.object_group.notna().all(), R.obj[R.object_group.isna()].unique()
    g = R.groupby(['state_dist_code', 'function_code', 'program_or_location', 'object_group']).amount.sum().reset_index()
    t = g.groupby(['state_dist_code', 'function_code', 'program_or_location']).amount.sum().reset_index().assign(object_group='total')
    g = pd.concat([g, t])
    g['fiscal_year'], g['basis'] = fy, basis
    print(f'WA {basis} FY{fy}: ${R.amount.sum() / 1e9:,.2f}B in {R.state_dist_code.nunique()} districts')
    frames.append(g)

F = pd.concat(frames)
M = leaid_map('WA')
names = pd.read_excel(cz, sheet_name='Districts', header=1, dtype=str).dropna(subset=['CCDDD'])
WNAME = dict(zip(names.CCDDD.str.strip(), names['District Name'].str.strip()))
F['leaid'] = F.state_dist_code.map(lambda c: M.get(c, (None, None))[0])
F['district'] = F.state_dist_code.map(lambda c: M.get(c, (None, WNAME.get(c, 'OSPI district ' + c)))[1])
F['state'] = 'WA'
F['fund_scope'] = 'general fund'
F['function_name'] = F.function_code.map(ANAME).fillna('Unknown activity')
for c in set(F.function_code) - set(XW):
    XW[c] = ('excluded', 'activity not in the crosswalk rules')
X = pd.DataFrame([dict(state='WA', function_code=c, function_name=ANAME.get(c, ''), ers_category=v[0], note=v[1])
                  for c, v in XW.items() if c in set(F.function_code)])
F = write_outputs(F, X, 'WA')

# checks against the S-275 (data/derived/state_staff/WA.csv): salary dollars in activities 11-15 / S-275 FTE there
S = pd.read_csv(os.path.join(DERIVED, 'state_staff', 'WA.csv'), dtype={'leaid': str, 'state_dist_code': str})
S['act'] = S.job_class.str[:2]


def s275(g, lea):
    fy = g.fiscal_year.iloc[0]
    s = S[(S.leaid == lea) & S.act.isin(['11', '12', '13', '14', '15'])]
    if not len(s): return
    yr = min(s.school_year.unique(), key=lambda y: abs(y - fy))
    fte = s[s.school_year == yr].fte_district_total.sum()
    sal = g[(g.object_group == 'salaries') & g.function_code.isin(['11', '12', '13', '14', '15'])].amount.sum()
    ben = g[(g.object_group == 'benefits') & g.function_code.isin(['11', '12', '13', '14', '15'])].amount.sum()
    v = sal / fte
    print(f'      activities 11-15 (all locations): salaries ${sal / 1e6:,.1f}M + benefits ${ben / 1e6:,.1f}M; S-275 {yr} FTE '
          f'{fte:,.1f}: ${v:,.0f} salary per FTE' + _flag(v, 'salaries'))


print('\nPriority districts (CCD 2024-25 enrollment):')
summarize(F, X, 'WA', extra=s275)
