"""Oregon: every district's and ESD's year-end actual spending by fund, function, object and school, from ODE's
"Actual Revenue and Expenditures" data (Detailed District Revenue and Expenditure Dashboard page,
https://www.oregon.gov/ode/schools-and-districts/FiscalTransparency/Pages/District%20Detailed%20Revenue.aspx).

File: "2024-25 Actual Expenditure Data.csv" (one row per institution x school x fund x function x object x area of
responsibility). Codes are the Program Budgeting and Accounting Manual's (PBAM): 4-digit functions (1111 elementary
... 2320 executive administration, 2540 operations and maintenance, 2640 staff services, 2660 technology, 3100 food,
4xxx facilities, 5xxx debt and transfers); 3-digit objects 1xx salaries, 2xx benefits (associated payroll costs),
3xx purchased services, 4xx supplies, 5xx capital outlay, 6xx other, 7xx transfers. Objects 360 (charter school
payments) and 37x (tuition) are payments to other schools: 'other' here, not purchased services.

Location: a row whose school is the district itself (School_InstID == Institution_ID) is 'central'; a row with a
school's ID is 'school'. ODE's institution IDs are the district IDs CCD lists as state_leaid (PPS is 2180; 1924 is
North Clackamas).

Funds kept: 100 general fund; 200-299 special revenue (federal, state grants, Student Investment Account, food
service 299); 300 debt service; 400 capital projects. Left out: 500 enterprise, 600 internal service (it charges
the governmental funds for insurance and similar costs, so keeping it would count them twice) and 700 trust and
agency funds. Object 690 (grant indirect charges) is left out too: it moves the general fund's central costs onto
grants and would count them twice.

fund_scope is 'general fund', 'special revenue funds', 'debt service fund' or 'capital projects fund'; summed they
are all governmental funds. ODE publishes no statewide budget file (its "Budget and Actuals Report" is a dashboard).

    python -I tools/fetch_state_finance_or.py [--refresh]
"""
import argparse, os, sys, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
from common import RAW, DERIVED, PPS_LEAID, get
from state_finance_common import write_outputs, summarize, leaid_map

BASE = 'https://www.oregon.gov/ode/schools-and-districts/FiscalTransparency/Documents/Act%20Rev%20%26%20Act%20Exp/'
SRC = {('actual', 2025): '2024-25 Actual Expenditure Data.csv'}
DIR = os.path.join(RAW, 'state_finance', 'OR')
PEERS = [PPS_LEAID, '4110820', '4101920']   # Portland, Salem-Keizer, Beaverton
FUND = {'1': 'general fund', '2': 'special revenue funds', '3': 'debt service fund', '4': 'capital projects fund'}

S, SS, SOC, L, O, X_ = 'school', 'shared_services', 'school_on_central', 'lm', 'operations', 'excluded'
RULES = [  # (function code prefix, ERS category, note); the longest matching prefix wins
    ('1', S, 'instruction; at the district office, school_on_central (itinerant and special program teachers)'),
    ('1113', X_, 'extracurricular: ERS excludes it'), ('1122', X_, 'extracurricular'), ('1132', X_, 'extracurricular'),
    ('1140', X_, 'pre-kindergarten: ERS excludes pre-K'), ('1300', X_, 'adult and continuing education'),
    ('21', S, 'student support (attendance, guidance, health, psychologists, speech): at the district office, school_on_central'),
    ('2190', L, 'service direction, student support services: directors of student services and special education (ERS academic leadership)'),
    ('2210', SS, 'improvement of instruction (curriculum, coaches; debatable: curriculum directors are L&M in ERS); in the summary\'s upper bound'),
    ('2220', S, 'educational media (libraries); at the district office, school_on_central'),
    ('2230', SS, 'assessment and testing'),
    ('2240', SS, 'instructional staff development (debatable, as 2210); in the summary\'s upper bound'),
    ('2310', L, 'board of education'), ('2320', L, 'executive administration (superintendent and deputies)'),
    ('24', S, "school administration (principal's office); at the district office, school_on_central"),
    ('2510', L, 'direction of business support services'), ('2520', L, 'fiscal services (budget, accounting, payroll)'),
    ('2540', O, 'operation and maintenance of plant (includes security)'), ('2550', O, 'student transportation'),
    ('2570', L, 'internal services (purchasing, warehousing, printing): central business'),
    ('2610', L, 'direction of central support services'),
    ('2620', L, 'planning, research, development, evaluation, grant writing'),
    ('2630', L, 'information services (public information, communications)'), ('2640', L, 'staff services (HR)'),
    ('2660', SS, 'technology services (IT): ERS shared services; in the summary\'s upper bound'),
    ('2670', L, 'records management'), ('2680', SS, 'interpretation and translation services'),
    ('2690', L, 'other central support services'),
    ('2700', X_, 'supplemental retirement program (retiree costs, no current staff)'),
    ('3100', O, 'food services'), ('3200', X_, 'other enterprise services'), ('3300', X_, 'community services'),
    ('3500', X_, 'custody and care of children (child care)'),
    ('4', X_, 'facilities acquisition and construction'), ('5', X_, 'debt service, transfers, apportionment'),
]


def category(code):
    best = max((r for r in RULES if code.startswith(r[0])), key=lambda r: len(r[0]), default=(None, X_, 'not in the rules'))
    return best[1], best[2]


def obj_group(o):
    if o in ('360', '371', '372', '373', '374'):
        return 'other'
    return {'1': 'salaries', '2': 'benefits', '3': 'purchased_services', '4': 'supplies'}.get(o[0], 'other')


ap = argparse.ArgumentParser()
ap.add_argument('--refresh', action='store_true')
a = ap.parse_args()

frames, FNAME = [], {}
for (basis, fy), name in SRC.items():
    p = os.path.join(DIR, name)
    body = get(BASE + urllib.parse.quote(name), p, a.refresh)
    if body[:15].lower().startswith((b'<!doctype', b'<html')):
        raise SystemExit('OR: got a web page, not the CSV (ODE may have moved it)')
    R = pd.read_csv(p, dtype=str, encoding='latin-1')
    R['amount'] = pd.to_numeric(R.ActualExpAmt, errors='coerce').fillna(0.0)
    tot = R.amount.sum()
    R = R[R.FundCd.str[0].isin(list(FUND)) & (R.ObjectCd != '690')]
    print(f'OR {basis} FY{fy}: ${tot / 1e9:,.2f}B in the file; ${R.amount.sum() / 1e9:,.2f}B in governmental funds '
          f'without grant indirect charges; {R.Institution_ID.nunique()} institutions')
    R['state_dist_code'] = R.Institution_ID.str.strip()
    R['fund_scope'] = R.FundCd.str[0].map(FUND)
    R['function_code'] = R.FunctionCd.str.strip()
    R['object_group'] = R.ObjectCd.str.strip().map(obj_group)
    R['program_or_location'] = (R.School_InstID.str.strip() == R.state_dist_code).map({True: 'central', False: 'school'})
    FNAME.update(dict(zip(R.function_code, R.FunctionDesc.str.strip())))
    k = ['state_dist_code', 'fund_scope', 'function_code', 'program_or_location']
    g = R.groupby(k + ['object_group']).amount.sum().reset_index()
    t = g.groupby(k).amount.sum().reset_index().assign(object_group='total')
    g = pd.concat([g, t])
    g['fiscal_year'], g['basis'] = fy, basis
    g = g.merge(R.groupby('state_dist_code').Institution_Name.first().str.strip().rename('ode_name').reset_index())
    frames.append(g)

F = pd.concat(frames)
M = {k.lstrip('0'): v for k, v in leaid_map('OR').items()}
F['leaid'] = F.state_dist_code.map(lambda c: M.get(c, (None, None))[0])
F['district'] = F.ode_name
F['state'] = 'OR'
F['function_name'] = F.function_code.map(FNAME)
X = pd.DataFrame([dict(state='OR', function_code=c, function_name=FNAME[c], ers_category=category(c)[0], note=category(c)[1])
                  for c in sorted(set(F.function_code))])
F = write_outputs(F, X, 'OR')

E = pd.read_csv(os.path.join(DERIVED, 'state_enrollment', 'OR.csv'), dtype={'leaid': str})
ENR = dict(zip(E.leaid, E.k12_district_managed))
LM = set(X.function_code[X.ers_category == 'lm'])


def detail(g, lea):
    """L&M by function (central, salaries) and per student in the district's own schools (ODE fall 2025)."""
    s = g[(g.object_group == 'salaries') & g.function_code.isin(LM) & (g.program_or_location == 'central')]
    t = g[(g.object_group == 'total') & g.function_code.isin(LM) & (g.program_or_location == 'central')]
    by = s.groupby('function_code').amount.sum().div(1e6).round(2)
    n = ENR.get(lea)
    print('      L&M salaries by function ($M): ' + ', '.join(f'{c} {v}' for c, v in by.items() if v)
          + (f'; L&M ${t.amount.sum() / n:,.0f} and salaries ${s.amount.sum() / n:,.0f} per student in its own schools'
             f' (ODE fall 2025: {n:,.0f})' if n else ''))
    d2190 = t[t.function_code == '2190'].amount.sum()
    base = g[(g.object_group == 'total') & g.function_code.map(dict(zip(X.function_code, X.ers_category)))
             .isin(['lm', 'shared_services', 'school_on_central', 'school'])].amount.sum()
    print(f'      without 2190 (student services direction, which may hold special education coordinators ERS would put in'
          f' School on Central): ${(t.amount.sum() - d2190) / 1e6:,.1f}M, {(t.amount.sum() - d2190) / base:.1%}')
    sc = g[(g.object_group == 'total') & g.function_code.isin(LM) & (g.program_or_location == 'school')].amount.sum()
    if sc:
        print(f'      L&M functions charged to schools (not counted): ${sc / 1e6:,.1f}M')


print('\nPriority districts (CCD 2024-25 enrollment); L&M = L&M functions at the district office; upper bound adds 2210, 2240, 2660:')
summarize(F, X, 'OR', lm_high=('2210', '2240', '2660'), extra=detail, leaids=PEERS)
