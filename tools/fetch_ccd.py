"""NCES Common Core of Data, through the Urban Institute's Education Data Portal.

Downloads, for the latest year available (or --year):
  - every school district's directory record: enrollment, schools, staff FTE by CCD category (data/raw/ccd_districts_<y>.json);
  - the latest year with English learner and special education counts (CCD stopped publishing them in the portal
    after 2021-22), as district shares (data/raw/ccd_districts_<y2>.json);
  - with --all-schools, every school's directory record, state by state (data/raw/ccd_schools_<y>/<fips>.json);
  - with --prek, every school's pre-K enrollment for the latest year published (data/raw/ccd_prek_<y>/<fips>.json;
    some states, Oregon among them, report none);
  - with --history YEAR, every district's directory record for each year from YEAR (data/raw/ccd_districts_<y>.json);
  - with --schools LEAID[,LEAID...] or --schools-from FILE, the school directory for those districts: enrollment,
    level, type, charter flag, free/reduced lunch and direct certification (data/raw/ccd_schools_<y>_<leaid>.json).

    python tools/fetch_ccd.py [--year 2024] [--schools 4110040,5307710] [--refresh]
"""
import argparse, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script's folder
from common import RAW, PPS_LEAID, urban, latest_urban_year

ap = argparse.ArgumentParser()
ap.add_argument('--year', type=int)
ap.add_argument('--schools', default='')
ap.add_argument('--schools-from')
ap.add_argument('--all-schools', action='store_true', help='every school in the country, state by state')
ap.add_argument('--prek', action='store_true', help="every school's pre-K enrollment (latest year), state by state")
ap.add_argument('--history', type=int, help='also every district for each year from this one (enrollment and staff trends)')
ap.add_argument('--refresh', action='store_true')
a = ap.parse_args()

y = a.year or latest_urban_year('school-districts/ccd/directory/{year}', {'leaid': PPS_LEAID})
print('district directory year', y, f'({y}-{(y + 1) % 100:02d})')
D = urban(f'school-districts/ccd/directory/{y}', dest=os.path.join(RAW, f'ccd_districts_{y}.json'), refresh=a.refresh)
print(len(D), 'districts')

# English learner and special education counts: the latest year where PPS has them
for y2 in range(y, 2014, -1):
    p = os.path.join(RAW, f'ccd_districts_{y2}.json')
    rows = D if y2 == y else urban(f'school-districts/ccd/directory/{y2}', {'leaid': PPS_LEAID})
    pps = next((r for r in rows if r['leaid'] == PPS_LEAID), None)
    if pps and pps.get('english_language_learners') and pps.get('spec_ed_students'):
        if y2 != y:
            urban(f'school-districts/ccd/directory/{y2}', dest=p, refresh=a.refresh)
        print('English learner and special education counts:', y2)
        break

leaids = [x for x in a.schools.split(',') if x]
if a.schools_from:
    leaids += [l.strip() for l in open(a.schools_from) if l.strip()]
for l in dict.fromkeys(leaids):
    S = urban(f'schools/ccd/directory/{y}', {'leaid': l}, dest=os.path.join(RAW, f'ccd_schools_{y}_{l}.json'), refresh=a.refresh)
    if not S:  # the school file can lag the district file by a year
        S = urban(f'schools/ccd/directory/{y - 1}', {'leaid': l}, dest=os.path.join(RAW, f'ccd_schools_{y - 1}_{l}.json'), refresh=a.refresh)
    print(l, len(S), 'schools')

if a.all_schools:
    ys = latest_urban_year('schools/ccd/directory/{year}', {'leaid': PPS_LEAID}, years=range(y, y - 4, -1))
    print('school directory year', ys)
    fips = sorted({r['fips'] for r in D if r.get('fips') and r['fips'] <= 56})
    n = 0
    for f in fips:
        S = urban(f'schools/ccd/directory/{ys}', {'fips': f}, dest=os.path.join(RAW, f'ccd_schools_{ys}', f'{f:02d}.json'), refresh=a.refresh)
        n += len(S)
    print(n, 'schools in', len(fips), 'states')

if a.history:
    for yh in range(a.history, y):
        H = urban(f'school-districts/ccd/directory/{yh}', dest=os.path.join(RAW, f'ccd_districts_{yh}.json'), refresh=a.refresh)
        print('history', yh, len(H), 'districts')

if a.prek:
    yp = latest_urban_year('schools/ccd/enrollment/{year}/grade-pk', {'fips': 51, 'race': 99, 'sex': 99}, years=range(y, y - 4, -1))
    fips = sorted({r['fips'] for r in D if r.get('fips') and r['fips'] <= 56})
    n = 0
    for f in fips:
        R = urban(f'schools/ccd/enrollment/{yp}/grade-pk', {'fips': f, 'race': 99, 'sex': 99},
                  dest=os.path.join(RAW, f'ccd_prek_{yp}', f'{f:02d}.json'), refresh=a.refresh)
        n += sum(max(r.get('enrollment') or 0, 0) for r in R)
    print('pre-K', yp, f'{n:,} students')
