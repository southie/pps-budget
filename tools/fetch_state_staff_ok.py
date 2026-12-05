"""Oklahoma: staff FTE by job code for every district, split into district office and schools (OSDE's School Personnel
Records, the Certified and Support salary reports: one row per person and assignment, without names, with site, job
code, fraction-of-day FTE and pay). https://oklahoma.gov/education/services/school-personnel-records.html, under
"School personnel salary information".

Choices:
- Years: 2024-25 and 2025-26 end of year (final; school_year 2025, 2026) and 2026-27 initial (preliminary, as of
  Oct-Nov 2026; school_year 2027).
- District office = site 050, OSDE's "districtwide" site code: staff whose primary office is the central office or
  another service center, and itinerant staff (OSDE's reporting guide gives speech-language pathologists and directors
  as examples; teachers, principals, assistant principals, counselors and librarians may not be coded 050). Every
  other site is a school (in traditional districts the 9xx sites are only Mid-Del's technology center; charter
  schools are their own districts, Z/G/E/J/T codes, kept here as separate rows).
- Several assignments per person: OSDE requires a full-time employee's fractions of day to total at most 1.000, but
  many support staff (and a few certified) are reported at 1.0 in each of several jobs (a clerk also paid a stipend
  as minutes clerk, etc). A person's assignments in a district are summed across both reports (support rows are
  joined to certified rows by the OECS teacher number) and, where they exceed 1.0, scaled down to 1.0 in proportion
  to each assignment's base salary (its FTE if no base salary).
- job_class = job code and OSDE's description ("108 INST PROG DIRECTOR"); certified and support reports share one code
  list. Teachers (210) with a prekindergarten subject (1012, 1013) are a separate class so they can be excluded.
  job_category groups codes by their first digit (EEO-5 style: 100 administrators, 200 professional educational,
  300 professional other, 400 aides, 500 technicians, 600 clerical, 700 crafts, 800 operatives, 900 service).
- Only aggregates are written; the person-level files stay in data/raw/state_staff/OK/ (gitignored).

    python tools/fetch_state_staff_ok.py [--years 2025,2026,2027] [--refresh]
writes data/derived/state_staff/OK.csv: state, school_year, state_dist_code, leaid, district, job_category,
job_class, fte_district_total, fte_schools, fte_district_office

    python -I tools/fetch_state_staff_ok.py --salaries [--years ...]
instead writes data/derived/state_salaries/OK.csv (tools/salaries_common.py) and leaves the staff file alone: by
district, office (site 050) or school and the same job_class, the average base salary (base salary / FTE after the
1.0 cap above), total salary (base plus the person's extra duty and other pay, which OSDE reports on separate rows
without a job code, apportioned to the person's assignments by base salary) and benefits (total fringe on the
assignment rows; the small fringe amounts on the separate pay rows are left out).
"""
import argparse, os, sys, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
from common import RAW, DERIVED, get, ccd_districts

DAM = 'https://oklahoma.gov/content/dam/ok/en/osde/documents/services/school-personnel-records/'
FILES = {  # school_year (spring) -> (certified, support) file paths under DAM
    '2025': ('FY25 EOY CertifiedSalary for Website.xlsx', 'FY25 EOY Support Salary for Website.xlsx'),
    '2026': ('FY26 EOY Certified Salary.xlsx', 'FY26 EOY Support Salary.xlsx'),
    '2027': ('fy27-initial-reports/FY27 Initial Certified Salary Report.xlsx', 'fy27-initial-reports/FY27 Initial Support Salary Report.xlsx'),
}
CATS = {'1': 'Administrators', '2': 'Professional - educational', '3': 'Professional - other', '4': 'Aides',
        '5': 'Technicians', '6': 'Clerical', '7': 'Crafts and trades', '8': 'Operatives (drivers)', '9': 'Service workers'}
PREK = {'1012', '1013'}
DIR = os.path.join(RAW, 'state_staff', 'OK')

ap = argparse.ArgumentParser()
ap.add_argument('--years', default='2025,2026,2027')
ap.add_argument('--refresh', action='store_true')
ap.add_argument('--salaries', action='store_true', help='write data/derived/state_salaries/OK.csv instead of the staff file')
a = ap.parse_args()


def load(path, refresh):
    """One report as a DataFrame of strings (cached as CSV beside the workbook: reading the workbook takes a minute)."""
    dest = os.path.join(DIR, os.path.basename(path).replace(' ', '_'))
    csv = dest[:-5] + '.csv'
    if refresh or not os.path.exists(csv):
        get(DAM + urllib.parse.quote(path), dest, refresh)
        pd.read_excel(dest, header=1, dtype=str).to_csv(csv, index=False, lineterminator='\n')
    d = pd.read_csv(csv, dtype=str, keep_default_na=False)
    d.columns = [c.strip().lower() for c in d.columns]
    num = lambda c: pd.to_numeric(d[c].str.replace(',', ''), errors='coerce').fillna(0) if c in d else 0
    pkey = d['county'].str.strip().str.zfill(2) + d['district'].str.strip() + '|' + d['staff id' if 'staff id' in d else 'support id'].str.strip()
    blank = d.jobcode.str.strip() == ''
    extra = (num('extra duty pay') + num('other pay') + num('tot other salary'))[blank].groupby(pkey[blank]).sum()   # for --salaries
    d['fringe'] = num('total fringe')
    d['extra'] = pkey.map(extra).fillna(0)   # the person's extra pay, apportioned below by base salary
    d = d[d.jobcode.str.strip() != ''].copy()  # drops the per-person extra duty / other pay total rows
    d['fte'] = pd.to_numeric(d.fte); d['base'] = pd.to_numeric(d['base salary']).fillna(0)
    d['dist'] = d['county'].str.strip().str.zfill(2) + d['district'].str.strip()
    d['jobcode'] = d.jobcode.str.strip(); d['jobdesc'] = d.jobdesc.str.strip()
    d['site'] = d.site.str.strip()
    pb = d.groupby(pkey[d.index]).base.transform('sum')
    d['extra'] = (d.extra * (d.base / pb)).where(pb > 0, 0)
    return d


rows = []
for y in [y for y in a.years.split(',') if y]:
    c = load(FILES[y][0], a.refresh); s = load(FILES[y][1], a.refresh)
    c['pid'] = 'C' + c['staff id'].str.strip()
    tn = dict(zip(c.dist + '|' + c.teachernumber.str.strip(), c.pid))
    s_tn = s.dist + '|' + s['oecs teacher number'].str.strip()
    s['pid'] = s_tn.map(tn).fillna('S' + s['support id'].str.strip())
    print('OK', y, f'{len(c):,} certified and {len(s):,} support assignments; {s_tn.isin(tn.keys()).sum():,} support rows joined to a certified person')
    c['cls_sfx'] = ''
    c.loc[(c.jobcode == '210') & c.subject.str.strip().isin(PREK), 'cls_sfx'] = ' (PREKINDERGARTEN)'
    s['cls_sfx'] = ''
    cols = ['dist', 'district name', 'site', 'jobcode', 'jobdesc', 'cls_sfx', 'pid', 'fte', 'base', 'fringe', 'extra']
    d = pd.concat([c[cols], s[cols]], ignore_index=True)
    # cap each person at 1.0 FTE in a district, apportioned by base salary
    g = d.groupby(['dist', 'pid'])
    tot, btot = g.fte.transform('sum'), g.base.transform('sum')
    w = (d.base / btot).where(btot > 0, d.fte / tot)
    over = tot > 1.0005
    print(f'  {g.ngroups:,} people; {over.groupby([d.dist, d.pid]).any().sum():,} over 1.0 FTE in total, '
          f'{(tot - 1)[over].groupby([d.dist[over], d.pid[over]]).first().sum():,.0f} FTE removed by capping them at 1.0')
    d['fte'] = d.fte.where(~over, w)
    d['year'] = y
    rows.append(d.drop(columns=['pid']))

R = pd.concat(rows, ignore_index=True)
# one stable description per code: the most common one, latest year first
desc = R.sort_values('year', ascending=False).groupby('jobcode').jobdesc.agg(lambda x: x.str.upper().mode().iloc[0])
R['job_class'] = R.jobcode + ' ' + R.jobcode.map(desc) + R.cls_sfx
R['job_category'] = R.jobcode.str[0].map(CATS)
R['office'] = R.site == '050'
names = R.sort_values('year').groupby('dist')['district name'].last().str.strip()


def ok_school_rule(job_class):
    c = job_class[:3]
    return ('school_admin' if c[0] == '1' else 'teacher' if c in ('210', '212', '213', '218', '219') else 'school_support')


if a.salaries:
    from salaries_common import crosswalk as sal_xw, group_from_crosswalk, write_salaries
    R['total'] = R.base + R.extra
    G = R[R.fte > 0].groupby(['year', 'dist', 'office', 'job_class'], as_index=False)[['fte', 'base', 'total', 'fringe']].sum()
    C = ccd_districts('OK')
    xw = sal_xw('OK')
    G['location'] = G.office.map({True: 'office', False: 'school'})
    b = dict(state='OK', school_year=G.year.astype(int), leaid=G.dist.map(dict(zip(C.state_leaid.str.replace('-', ''), C.leaid))),
             state_dist_code=G.dist, district=G.dist.map(names), location=G.location, job_class=G.job_class,
             salary_group=[group_from_crosswalk(xw, j, l, ok_school_rule) for j, l in zip(G.job_class, G.location)],
             fte=G.fte, benefits_avg=G.fringe / G.fte)
    src = 'OSDE School Personnel Records, certified and support salary reports (end of year; 2026-27 initial)'
    O = pd.concat([pd.DataFrame(dict(b, avg_salary=G.base / G.fte, salary_basis='base', source=src)),
                   pd.DataFrame(dict(b, avg_salary=G.total / G.fte, salary_basis='total', source=src))])
    for y, g in G.groupby('year'):
        print('OK', y, f'{g.fte.sum():,.0f} FTE; base ${g.base.sum() / g.fte.sum():,.0f}, total ${g.total.sum() / g.fte.sum():,.0f}, '
              f'fringe ${g.fringe.sum() / g.fte.sum():,.0f} per FTE')
    write_salaries(O, 'OK')
    sys.exit()
W = R.assign(fo=R.fte.where(R.office, 0), fs=R.fte.where(~R.office, 0)).groupby(
    ['year', 'dist', 'job_category', 'job_class'], as_index=False).agg(
    fte_district_total=('fte', 'sum'), fte_schools=('fs', 'sum'), fte_district_office=('fo', 'sum'))
W = W.rename(columns={'year': 'school_year', 'dist': 'state_dist_code'})
W.insert(0, 'state', 'OK')
W.insert(3, 'district', W.state_dist_code.map(names))

# NCES LEAID through CCD's state district ID (OK-<county>-<district>, e.g. OK-72-I001 = Tulsa)
C = ccd_districts('OK')
W.insert(3, 'leaid', W.state_dist_code.map(dict(zip(C.state_leaid.str.replace('-', ''), C.leaid))))
W = W[['state', 'school_year', 'state_dist_code', 'leaid', 'district', 'job_category', 'job_class',
       'fte_district_total', 'fte_schools', 'fte_district_office']].sort_values(['school_year', 'state_dist_code', 'job_class'])
os.makedirs(os.path.join(DERIVED, 'state_staff'), exist_ok=True)
out = os.path.join(DERIVED, 'state_staff', 'OK.csv')
W.to_csv(out, index=False, lineterminator='\n', float_format='%.3f')
n = W.groupby('state_dist_code').leaid.first()
print(len(W), 'rows,', n.notna().sum(), 'of', len(n), 'districts matched to NCES ->', out)
if n.isna().any(): print('unmatched:', ', '.join(f'{k} {names[k]}' for k in n[n.isna()].index[:20]))
print(W.groupby('school_year')[['fte_district_total', 'fte_district_office']].sum().round(0).to_string())
