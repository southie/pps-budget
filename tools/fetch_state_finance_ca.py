"""California: every district's year-end spending by fund, goal, function and object, unaudited actuals, from CDE's
SACS (Standardized Account Code Structure) data files (Annual Financial Data, https://www.cde.ca.gov/ds/fd/fd/).

File: sacs<yy><yy>.exe on CDE's download server (www3.cde.ca.gov/fiscal-downloads/sacs_data/<year>/): a self-extracting
zip archive. It is never run: Python's zipfile reads it as a zip and extracts sacs<yy><yy>.mdb (a Microsoft Access
database, ~470 MB) and a readme. The database is read through the Microsoft Access ODBC driver (pyodbc; Windows).
Table UserGL: one row per LEA x school x fund x resource x project year x goal x function x object, Colcode 'BA'
(unaudited actual). LEAs: names and K-12 ADA. Function, Goal, Fund, Object: code descriptions.

Available (December 4, 2026): unaudited actuals through 2024-25 (FY2025). CDE posts each year's file about a year
after it closes, so 2025-26 is not out yet; CDE publishes no budget-year data file. (CDE's main site, www.cde.ca.gov,
now sends scripts to a bot check; the download server answers them.)

Rows kept:
- expenditures, objects 1000-7999, less 7300-7399 (indirect cost transfers between funds and programs: they move
  central costs onto programs and would count them twice, like Oregon's object 690) and function 7210 (indirect cost
  transfers);
- governmental funds: 01 General Fund ('general fund'); special revenue 08, 11-15, 17-20 ('special revenue funds');
  debt service 51-53, 56; capital projects 21, 25, 30, 35, 40, 49. Left out: 09 and 62 (charter schools' own funds),
  10 (special education pass-through to other LEAs), 61 and 63 (enterprise), 66 and 67 (internal service: warehouse,
  self-insurance; they charge the governmental funds), 7x and 95 (fiduciary, student body).
- charter schools that report inside their authorizer's General Fund carry their school code (Charters table): left
  out, as ERS leaves charters out.

function_code is the 4-digit SACS function, except 'PK' for pre-K and infant goals (0001 General Education Pre-K, 5710
special education infants, 5730 preschool, 8500 child care, CHLD) and 'AD' for adult education goals (4110, 4610-4630,
ADLT); ERS leaves both out. SACS has no building split for district staff (school codes are mostly charters), so
program_or_location is 'all'. The crosswalk is written to data/ers/function_crosswalk_CA.csv.

    python -I tools/fetch_state_finance_ca.py [--refresh]
"""
import argparse, os, sys, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
from common import RAW, get
from state_finance_common import write_outputs, summarize, leaid_map

BASE = 'https://www3.cde.ca.gov/fiscal-downloads/sacs_data/'
SRC = {('actual', 2025): '2024-25/sacs2425.exe'}
DIR = os.path.join(RAW, 'state_finance', 'CA')
FUND = {'01': 'general fund', **{f: 'special revenue funds' for f in ('08', '11', '12', '13', '14', '15', '17', '18', '19', '20')},
        **{f: 'debt service fund' for f in ('51', '52', '53', '56')},
        **{f: 'capital projects fund' for f in ('21', '25', '30', '35', '40', '49')}}
PK_GOALS = {'0001', '5710', '5730', '8500', 'CHLD'}
AD_GOALS = {'4110', '4610', '4620', '4630', 'ADLT'}
PEERS = ['0607440', '0622500', '0614550', '0634410', '0628050', '0634320']   # Capistrano (a C candidate), Long Beach,
#                                                                              Fresno, San Francisco, Oakland, San Diego

S, SS, L, O, X_ = 'school', 'shared_services', 'lm', 'operations', 'excluded'
RULES = [  # (function code prefix, ERS category, note); the longest matching prefix wins
    ('1', S, 'instruction, including special education classes, resource specialists and nonpublic schools'),
    ('2100', SS, 'instructional supervision and administration (curriculum, coaching; debatable as in Oregon 2210)'),
    ('2110', SS, 'instructional supervision'), ('2120', SS, 'instructional research'),
    ('2130', SS, 'curriculum development'), ('2140', SS, 'in-house instructional staff development'),
    ('2150', L, 'instructional administration of special projects (categorical program directors; debatable, like Oregon 2190)'),
    ('2200', X_, 'administrative unit of a multidistrict SELPA (regional special education administration)'),
    ('24', S, 'instructional library, media and technology; other instructional resources; parent participation'),
    ('2700', S, 'school administration (principals and their offices)'),
    ('31', S, 'pupil services: guidance, psychologists, attendance and social work, health, speech'),
    ('3160', SS, 'pupil testing'), ('3170', SS, 'assessment (obsolete code)'), ('3900', S, 'other pupil services'),
    ('3600', O, 'pupil transportation'), ('3700', O, 'food services'),
    ('4', X_, 'ancillary services: co-curricular, athletics (ERS excludes extracurriculars)'),
    ('5', X_, 'community services'), ('6', X_, 'enterprise'),
    ('71', L, 'board and superintendent: board, staff relations and negotiations, superintendent, public information, audits'),
    ('7200', L, 'other general administration'), ('7210', X_, 'indirect cost transfers (left out of the rows)'),
    ('73', L, 'fiscal services: budgeting, receivables, payables, payroll, accounting, internal audit'),
    ('74', L, 'personnel/human resources, credentials'),
    ('7410', SS, 'staff development (non-instructional; debatable)'),
    ('75', L, 'central support: planning, research and evaluation, purchasing, warehousing, printing'),
    ('7600', L, 'all other general administration'),
    ('7700', SS, 'centralized data processing (IT): ERS shared services'),
    ('81', O, 'plant maintenance and operations'), ('82', O, 'operations'), ('83', O, 'security'), ('84', O, 'other plant'),
    ('85', X_, 'facilities acquisition and construction'), ('87', X_, 'facilities rents and leases'),
    ('9', X_, 'debt service and transfers'), ('0000', X_, 'not applicable'),
    ('PK', X_, 'pre-K, infants and child care (by goal): ERS excludes pre-K'),
    ('AD', X_, 'adult education (by goal)'),
]


def category(code):
    best = max((r for r in RULES if code.startswith(r[0])), key=lambda r: len(r[0]), default=(None, X_, 'not in the rules'))
    return best[1], best[2]


def obj_group(o):
    return {'1': 'salaries', '2': 'salaries', '3': 'benefits', '4': 'supplies', '5': 'purchased_services'}.get(o, 'other')


def read_mdb(mdb):
    import pyodbc, warnings
    warnings.filterwarnings('ignore', message='pandas only supports SQLAlchemy')
    c = pyodbc.connect(r'DRIVER={Microsoft Access Driver (*.mdb, *.accdb)};DBQ=' + os.path.abspath(mdb) + ';')
    q = ("SELECT Ccode, Dcode, SchoolCode, Fund, Goal, [Function] AS Fn, Left(Object, 1) AS Og, SUM([Value]) AS Amt "
         "FROM UserGL WHERE Object >= '1000' AND Object <= '7999' AND NOT (Object >= '7300' AND Object <= '7399') "
         "GROUP BY Ccode, Dcode, SchoolCode, Fund, Goal, [Function], Left(Object, 1)")
    R = pd.read_sql(q, c)
    L_ = pd.read_sql('SELECT Ccode, Dcode, Dname FROM LEAs', c)
    Ch = pd.read_sql('SELECT SchoolCode FROM Charters', c)
    Fn = pd.read_sql('SELECT Code, Title FROM [Function]', c)
    c.close()
    strip = lambda d: d.apply(lambda s: s.str.strip() if s.dtype == object else s)
    return strip(R), strip(L_), set(Ch.SchoolCode.str.strip()), dict(zip(Fn.Code.str.strip(), Fn.Title.str.strip()))


ap = argparse.ArgumentParser()
ap.add_argument('--refresh', action='store_true')
a = ap.parse_args()

frames, FNAME, NAMES = [], {'PK': 'Pre-K, infants and child care (by goal)', 'AD': 'Adult education (by goal)'}, {}
for (basis, fy), name in SRC.items():
    exe = os.path.join(DIR, os.path.basename(name))
    body = get(BASE + name, exe, a.refresh)
    if body[:2] != b'MZ':
        raise SystemExit('CA: not the self-extracting archive (CDE may have moved it)')
    out = os.path.join(DIR, os.path.basename(name)[:-4])
    with zipfile.ZipFile(exe) as z:   # a self-extracting zip: read as a zip, never executed
        mdb_name = next(n for n in z.namelist() if n.lower().endswith('.mdb'))
        if a.refresh or not os.path.exists(os.path.join(out, mdb_name)):
            z.extractall(out)
    R, LEAs, charters, fn = read_mdb(os.path.join(out, mdb_name))
    FNAME.update(fn)
    NAMES.update({c + d: n for c, d, n in LEAs.itertuples(index=False)})
    tot = R.Amt.sum()
    R = R[R.Fund.isin(FUND) & (R.Fn != '7210') & ~R.SchoolCode.isin(charters)]
    print(f'CA {basis} FY{fy}: ${tot / 1e9:,.1f}B of expenditures in the file (objects 1000-7999 less indirect cost transfers); '
          f'${R.Amt.sum() / 1e9:,.1f}B in governmental funds without charter schools; {(R.Ccode + R.Dcode).nunique()} LEAs')
    R['state_dist_code'] = R.Ccode + R.Dcode
    R['fund_scope'] = R.Fund.map(FUND)
    R['function_code'] = R.Fn.where(~R.Goal.isin(PK_GOALS), 'PK').where(~R.Goal.isin(AD_GOALS), 'AD')
    R['object_group'] = R.Og.map(obj_group)
    R['program_or_location'] = 'all'
    k = ['state_dist_code', 'fund_scope', 'function_code', 'program_or_location']
    g = R.groupby(k + ['object_group']).Amt.sum().rename('amount').reset_index()
    t = g.groupby(k).amount.sum().reset_index().assign(object_group='total')
    g = pd.concat([g, t])
    g['fiscal_year'], g['basis'] = fy, basis
    frames.append(g)

F = pd.concat(frames)
M = leaid_map('CA')
F['leaid'] = F.state_dist_code.map(lambda c: M.get(c, (None, None))[0])
F['district'] = F.state_dist_code.map(NAMES)
F['state'] = 'CA'
F['function_name'] = F.function_code.map(FNAME)
X = pd.DataFrame([dict(state='CA', function_code=c, function_name=FNAME.get(c, ''), ers_category=category(c)[0], note=category(c)[1])
                  for c in sorted(set(F.function_code))])
F = write_outputs(F, X, 'CA')

print('\nPriority districts (CCD 2024-25 enrollment); L&M = L&M functions (no building split in SACS); upper bound adds '
      '2100-2140 (instructional supervision, research, curriculum, staff development) and 7700 (IT):')
summarize(F, X, 'CA', lm_high=('2100', '2110', '2120', '2130', '2140', '7700'), leaids=PEERS)
