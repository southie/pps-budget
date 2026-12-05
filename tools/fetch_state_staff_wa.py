"""Washington: staff FTE by activity and duty for every district, split into district office and schools (OSPI's S-275
Personnel Database, https://ospi.k12.wa.us/safs-data-files).

The S-275 has one row per person and assignment: program, activity (the accounting manual's function, e.g. 13 Business
Office, 27 Teaching, 63 Operation of Buildings), duty root (e.g. 13 Other District Administrator, 94 Office/Clerical),
building and assignment FTE (`assfte`). Only base-contract and time-driven assignments (duty suffix 0) carry FTE;
supplemental contracts (suffixes 1-3) have none, so summing `assfte` counts each person's FTE once (the 2024-25 sum
is within 0.2% of the people's own certificated plus classified FTE). Building codes 1000-1367 are district central
offices, 1500 and up are schools (handbook, error 76): district office = building code under 1500. ESD staff
(area E) are left out.

job_class is "<activity> / <duty root>", e.g. "13 Business Office / 94 Office/Clerical", because the activity is what
separates central leadership from operations (a 99 Director/Supervisor in 13 Business Office is L&M; in 44 Food
Services it is operations). Assignments ERS excludes everywhere get their own scopes in place of the activity:
"Pre-K" (programs 09 Transition to Kindergarten, 22/25 Infants and Toddlers, 61 Head Start, 88 Child Care, or grade
group P preschool special education or T TK) and "Program <code> <name>" for programs 81, 89, 98, 99, CP and SB
(public radio, community services, food services, pupil transportation, capital projects, student body).
job_category is the handbook's duty-root group. This tool also writes data/ers/position_crosswalk_WA.csv from the
rules in `crosswalk()` below, one row per job_class found.

The database is a 300 MB Access file inside the zip and names every employee. It is read with the Access ODBC driver
(64-bit "Microsoft Access Driver (*.mdb, *.accdb)", and `pip install pyodbc`); the database engine sums FTE by
district, program, activity, duty, grade flag and office/school, so no person-level row reaches Python, and the
extracted .accdb is deleted afterwards (the zips stay in data/raw/state_staff/WA/). Run it with `python -I`.

    python -I tools/fetch_state_staff_wa.py [--years 2025,2026] [--refresh]
writes data/derived/state_staff/WA.csv: state, school_year, state_dist_code, leaid, district, job_category,
job_class, fte_district_total, fte_schools, fte_district_office (school_year 2025 = 2024-25 final, 2026 = 2025-26
preliminary)

    python -I tools/fetch_state_staff_wa.py --salaries [--years 2025,2026]
instead writes data/derived/state_salaries/WA.csv (tools/salaries_common.py) and leaves the staff file alone: by
district, office/school and the same job_class, the FTE-weighted average base salary (assignment salary `asssal` /
`assfte` over base-contract assignments) and total salary (each person's total final salary `tfinsal`, which adds
supplemental contracts and other pay, apportioned to their base assignments by `asssal`), with benefits (insurance
`cins` plus mandatory `cman`, apportioned the same way). People are matched across their rows inside the database
engine (district, name and certificate number); only the sums reach Python. People with no base salary are left out.
"""
import argparse, csv, json, os, shutil, sys, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
from common import ROOT, RAW, DERIVED, get

BASE = 'https://ospi.k12.wa.us/sites/default/files/'
SRC = {2025: ('safs/2024-2025_Final_S-275_Personnel_Database.zip', '2024-2025S-275FinalForPublic'),
       2026: ('2026-02/2025-2026_preliminary_s-275_personnel_database.zip', '2025-2026S-275PreliminaryForPublic')}
DIR = os.path.join(RAW, 'state_staff', 'WA')

ACT = {'11': 'Board of Directors', '12': "Superintendent's Office", '13': 'Business Office', '14': 'Human Resources',
       '15': 'Public Relations', '21': 'Supervision (Instruction)', '22': 'Learning Resources', '23': "Principal's Office",
       '24': 'Guidance and Counseling', '25': 'Pupil Management', '26': 'Health/Related Services', '27': 'Teaching',
       '28': 'Extracurricular', '31': 'Instructional Professional Development', '32': 'Instructional Technology',
       '33': 'Curriculum', '34': 'Professional Learning (State)', '35': 'Pupil Safety', '41': 'Supervision (Food Services)',
       '44': 'Operations (Food Services)', '51': 'Supervision (Pupil Transportation)', '52': 'Operations (Pupil Transportation)',
       '53': 'Maintenance (Pupil Transportation)', '58': 'Remote Learning Operations', '61': 'Supervision (Maintenance and Operation)',
       '62': 'Grounds Maintenance', '63': 'Operation of Buildings', '64': 'Maintenance', '65': 'Utilities',
       '67': 'Building and Property Security', '69': 'Depreciation Sub-Fund Facility Maintenance', '72': 'Information Systems',
       '73': 'Printing', '74': 'Warehousing and Distribution', '75': 'Motor Pool', '91': 'Public Activities'}
DUTY = {'11': 'Superintendent', '12': 'Deputy/Assistant Superintendent', '13': 'Other District Administrator',
        '21': 'Elementary Principal', '22': 'Elementary Vice Principal', '23': 'Secondary Principal',
        '24': 'Secondary Vice Principal', '25': 'Other School Administrator', '31': 'Elementary Homeroom Teacher',
        '32': 'Secondary Teacher', '33': 'Other Teacher', '34': 'Elementary Specialist Teacher',
        '39': 'Orientation and Mobility Specialist', '40': 'Other Support Personnel', '41': 'Library Media Specialist',
        '42': 'Counselor', '43': 'Occupational Therapist', '44': 'Social Worker', '45': 'Speech-Language Pathologist/Audiologist',
        '46': 'Psychologist', '47': 'Nurse', '48': 'Physical Therapist', '49': 'Behavior Analyst',
        '51': 'Extracurricular', '52': 'Substitute Teacher', '61': 'Certificated on Leave/Leave Buy Back',
        '63': 'Contractor Teacher', '64': 'Contractor Educational Staff Associate', '90': 'Classified on Leave/Leave Buy Back',
        '91': 'Aide', '92': 'Crafts/Trades', '93': 'Laborer', '94': 'Office/Clerical', '95': 'Operator', '96': 'Professional',
        '97': 'Service Worker', '98': 'Technical', '99': 'Director/Supervisor'}
PREK_PROG = {'09', '22', '25', '61', '88'}
EXCL_PROG = {'81': 'Public Radio/Television', '89': 'Other Community Services', '98': 'School Food Services',
             '99': 'Pupil Transportation', 'CP': 'Capital Projects Funds', 'SB': 'Associated Student Body'}


def category(d):
    d = int(d)
    return ('Certificated administrators' if d <= 25 else 'Teachers' if d <= 34 else 'Educational staff associates' if d <= 49
            else 'Other certificated' if d <= 64 else 'Classified')


# ---------- crosswalk to ERS's categories (applies to district-office FTE; "excluded" also drops school FTE) ----------
OPS_ACT = {'28', '35', '41', '44', '51', '52', '53', '61', '62', '63', '64', '65', '67', '69', '75', '91'}
LM_ACT = {'11', '12', '13', '14', '15', '21', '31', '33', '34'}
SS_ACT = {'22', '32', '72', '73', '74'}


def crosswalk(scope, act, d):
    """(office_category, position_type, note) for one job_class: scope 'prek', 'prog' or 'act'."""
    if scope == 'prek': return 'excluded', '', 'ERS excludes pre-K'
    if scope == 'prog': return 'excluded', '', 'ERS excludes operations (food, transportation), community services and capital projects'
    if act in OPS_ACT: return 'excluded', '', 'ERS excludes operations, security, extracurricular coaches and community activities'
    if d in ('51', '52'): return 'excluded', '', 'ERS excludes after-school coaches and substitutes'
    if d in ('61', '90'): return 'excluded', '', 'paid leave and leave buy back, not a working assignment'
    if d in ('92', '93'): return 'excluded', '', 'crafts, trades and laborers: maintenance (operations)'
    if d == '95': return ('shared_services', '', 'machine operators in IT or printing') if act in ('72', '73') else \
        ('excluded', '', 'operators: bus drivers, vehicle operators, dispatchers (operations)')
    if d == '97':
        if act in SS_ACT: return 'shared_services', '', 'warehouse, delivery and print workers'
        if act in ('23', '24', '25', '26', '27'): return 'school_on_central', '', 'service workers serving students (e.g. pupil management)'
        return 'excluded', '', 'service workers: custodians, food service, security (operations)'
    if d in ('11', '12'): return 'lm', 'exec_director', 'superintendent and deputy/assistant superintendents'
    if d in ('13', '99'): return 'lm', 'coordinator_manager', ('directors, supervisors and coordinators of districtwide programs; the state code '
                                                             "can't separate ERS's next layer under the superintendent's direct reports (exec) "
                                                             'or principal supervisors')
    if d in ('21', '22', '23', '24', '25'): return 'school_on_central', '', 'school administrators assigned to the district office'
    if d in ('39', '43', '45', '46', '48', '64'): return 'shared_services', '', 'ERS places psychologists and therapists (and contracted ESAs) in Shared Services'
    if act in SS_ACT: return 'shared_services', '', 'IT, instructional technology, printing, warehousing, library services: as-needed support'
    if d == '94': return 'lm', 'sec_clerk', 'secretaries and clerks at the district office'
    if d in ('96', '98') and act in LM_ACT: return 'lm', 'individual_contributor', 'analysts, accountants, specialists in central functions'
    if d == '40' and act in ('11', '12', '13', '14', '15'): return 'lm', 'individual_contributor', 'support staff in central administration'
    return 'school_on_central', '', 'teachers, coaches, counselors, nurses, aides and other staff serving schools from the district office'


def query(year, sql, cols):
    """Run one aggregate query on a year's database ({t} = its table) and delete the extracted database afterwards."""
    rel, table = SRC[year]
    z = os.path.join(DIR, os.path.basename(rel))
    get(BASE + rel, z, a.refresh)
    tmp = os.path.join(DIR, f'_x{year}')
    with zipfile.ZipFile(z) as f:
        name = next(n for n in f.namelist() if n.lower().endswith('.accdb'))
        f.extract(name, tmp)
    try:
        import pyodbc
        con = pyodbc.connect(r'DRIVER={Microsoft Access Driver (*.mdb, *.accdb)};DBQ=' + os.path.join(tmp, name) + ';ReadOnly=1')
        R = pd.DataFrame([tuple(r) for r in con.cursor().execute(sql.format(t=f'[{table}]')).fetchall()], columns=cols)
        con.close()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)  # the extracted database names every employee
    return R


def label(R, year):
    """scope, job_class and school_year for aggregated rows (codist, prog, act, droot, prek)."""
    for c in ('codist', 'prog', 'act', 'droot'):
        R[c] = R[c].fillna('').str.strip()
    R['scope'] = ['prek' if (p in PREK_PROG or k) else 'prog' if p in EXCL_PROG else 'act' for p, k in zip(R.prog, R.prek)]
    R['scope_name'] = [('Pre-K' if s == 'prek' else f'Program {p} {EXCL_PROG[p]}' if s == 'prog' else f'{c} {ACT.get(c, "Unknown activity")}')
                       for s, p, c in zip(R.scope, R.prog, R.act)]
    R['job_class'] = R.scope_name + ' / ' + R.droot + ' ' + R.droot.map(DUTY).fillna('Unknown duty')
    R['school_year'] = year
    return R


def aggregate(year):
    sql = ("SELECT codist, prog, act, droot, IIF(grade IN ('P','T'),1,0) AS prek, IIF(VAL(bldgn)<1500,1,0) AS office, SUM(assfte) "
           "FROM {t} WHERE area='L' AND dsufx='0' GROUP BY codist, prog, act, droot, IIF(grade IN ('P','T'),1,0), IIF(VAL(bldgn)<1500,1,0)")
    R = query(year, sql, ['codist', 'prog', 'act', 'droot', 'prek', 'office', 'fte'])
    R = R[R.fte > 0].copy()
    return label(R, year)


# ---------- salary pass (--salaries) ----------
PKEY = "codist & '|' & LastName & '|' & FirstName & '|' & MiddleName & '|' & cert"   # & treats Null as ''
SAL_SQL = ("SELECT A.codist, A.prog, A.act, A.droot, A.prek, A.office, SUM(A.assfte), SUM(A.asssal), "
           "SUM(A.asssal * P.tf / P.bs), SUM(A.asssal * P.ben / P.bs) FROM "
           "(SELECT codist, prog, act, droot, IIF(grade IN ('P','T'),1,0) AS prek, IIF(VAL(bldgn)<1500,1,0) AS office, "
           f"assfte, asssal, {PKEY} AS k FROM {{t}} WHERE area='L' AND dsufx='0') AS A INNER JOIN "
           f"(SELECT {PKEY} AS k, MAX(tfinsal) AS tf, MAX(cins) + MAX(cman) AS ben, SUM(asssal) AS bs "
           f"FROM {{t}} WHERE area='L' AND dsufx='0' GROUP BY {PKEY}) AS P ON A.k = P.k "
           "WHERE P.bs > 0 GROUP BY A.codist, A.prog, A.act, A.droot, A.prek, A.office")


def wa_school_rule(job_class):
    d = job_class.rsplit(' / ', 1)[-1][:2]
    return 'school_admin' if d in ('11', '12', '21', '22', '23', '24', '25') else 'teacher' if d in ('31', '32', '33', '34') else 'school_support'


def salaries(years):
    from salaries_common import crosswalk as sal_xw, group_from_crosswalk, write_salaries
    R = pd.concat([label(query(y, SAL_SQL, ['codist', 'prog', 'act', 'droot', 'prek', 'office', 'fte', 'base', 'total', 'ben']), y)
                   for y in years])
    R = R[R.fte > 0]
    G = R.groupby(['school_year', 'codist', 'office', 'job_class'], as_index=False)[['fte', 'base', 'total', 'ben']].sum()
    cc = max((f for f in os.listdir(RAW) if f.startswith('ccd_districts_')), key=lambda f: int(f[-9:-5]))
    D = pd.DataFrame(json.load(open(os.path.join(RAW, cc), encoding='utf-8')))
    D = D[D.state_leaid.astype(str).str.startswith('WA-')]
    xw = sal_xw('WA')
    G['location'] = G.office.map({1: 'office', 0: 'school'})
    G['salary_group'] = [group_from_crosswalk(xw, j, l, wa_school_rule) for j, l in zip(G.job_class, G.location)]
    base = dict(state='WA', leaid=G.codist.map(dict(zip(D.state_leaid.str[3:], D.leaid))), state_dist_code=G.codist,
                district=G.codist.map(dict(zip(D.state_leaid.str[3:], D.lea_name))).fillna('S-275 district ' + G.codist),
                school_year=G.school_year, location=G.location, job_class=G.job_class, salary_group=G.salary_group,
                fte=G.fte, benefits_avg=G.ben / G.fte)
    src = 'OSPI S-275 Personnel Database (final 2024-25, preliminary 2025-26)'
    O = pd.concat([pd.DataFrame(dict(base, avg_salary=G.base / G.fte, salary_basis='base', source=src)),
                   pd.DataFrame(dict(base, avg_salary=G.total / G.fte, salary_basis='total', source=src))])
    for y, g in G.groupby('school_year'):
        print('WA', y, f'{g.fte.sum():,.0f} FTE with salary; base ${g.base.sum() / g.fte.sum():,.0f}, total ${g.total.sum() / g.fte.sum():,.0f}, '
              f'benefits ${g.ben.sum() / g.fte.sum():,.0f} per FTE')
    write_salaries(O, 'WA')


ap = argparse.ArgumentParser()
ap.add_argument('--years', default='2025,2026')
ap.add_argument('--refresh', action='store_true')
ap.add_argument('--salaries', action='store_true', help='write data/derived/state_salaries/WA.csv instead of the staff file')
a = ap.parse_args()
if a.salaries:
    salaries([int(y) for y in a.years.split(',') if y])
    sys.exit()
R = pd.concat([aggregate(int(y)) for y in a.years.split(',') if y])
for y, g in R.groupby('school_year'):
    print('WA', y, f'{g.fte.sum():,.0f} FTE in', g.codist.nunique(), 'districts')

W = R.pivot_table(index=['school_year', 'codist', 'droot', 'job_class'], columns='office', values='fte', aggfunc='sum', fill_value=0).reset_index()
W = W.rename(columns={'codist': 'state_dist_code', 1: 'fte_district_office', 0: 'fte_schools'})
for c in ('fte_district_office', 'fte_schools'):
    if c not in W: W[c] = 0.0
W['fte_district_total'] = W.fte_schools + W.fte_district_office
W['job_category'] = W.droot.map(lambda d: category(d) if d.isdigit() else 'Unknown')

# NCES LEAID and name through CCD's state district ID (WA-<county><district>, the S-275's codist)
cc = max((f for f in os.listdir(RAW) if f.startswith('ccd_districts_')), key=lambda f: int(f[-9:-5]))
D = pd.DataFrame(json.load(open(os.path.join(RAW, cc), encoding='utf-8')))
D = D[D.state_leaid.astype(str).str.startswith('WA-')]
W['leaid'] = W.state_dist_code.map(dict(zip(D.state_leaid.str[3:], D.leaid)))
W['district'] = W.state_dist_code.map(dict(zip(D.state_leaid.str[3:], D.lea_name))).fillna('S-275 district ' + W.state_dist_code)
W.insert(0, 'state', 'WA')
cols = ['state', 'school_year', 'state_dist_code', 'leaid', 'district', 'job_category', 'job_class', 'fte_district_total', 'fte_schools', 'fte_district_office']
W = W[cols].sort_values(['school_year', 'state_dist_code', 'job_class'])
os.makedirs(os.path.join(DERIVED, 'state_staff'), exist_ok=True)
out = os.path.join(DERIVED, 'state_staff', 'WA.csv')
W.to_csv(out, index=False, lineterminator='\n', float_format='%.3f')
n = W.groupby('state_dist_code').leaid.first()
print(len(W), 'rows,', n.notna().sum(), 'of', len(n), 'districts matched to NCES ->', out)
if n.isna().any(): print('unmatched:', ', '.join(n[n.isna()].index[:20]))

# the crosswalk, one row per job_class found
J = R.drop_duplicates('job_class').sort_values('job_class')
xw = os.path.join(ROOT, 'data', 'ers', 'position_crosswalk_WA.csv')
with open(xw, 'w', encoding='utf-8', newline='') as f:
    w = csv.writer(f, lineterminator='\n')
    w.writerow(['state', 'job_class', 'office_category', 'position_type', 'note'])
    for _, r in J.iterrows():
        w.writerow(['WA', r.job_class, *crosswalk(r.scope, r.act, r.droot)])
    w.writerow(['WA', '*', 'school_on_central', '', 'any class not listed'])
print(len(J), 'job classes ->', xw)
