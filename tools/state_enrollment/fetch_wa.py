"""Washington: K-12 and pre-K enrollment by district for 2025-26 (October 1, 2025 count) from OSPI's "Report Card
Enrollment 2025-26 School Year - Final" (data.wa.gov dataset wvqy-yp3m), district rows by grade.

Definitions
- k12_total: Transition to Kindergarten, Half-Day Kindergarten, Kindergarten and grades 1-12 (TK counts as K);
  prek: "Pre-Kindergarten".
- Washington's charter schools are their own LEAs (whether the Charter School Commission or a district such as
  Spokane authorized them), so a district's rows include no charter students (charter_k12 0). Charter LEAs (CCD
  agency type 7, or "Charter" / known charter names) are kept with all their students counted as charter. ESDs and
  tribal compact schools are kept as OSPI reports them.
- OSPI suppresses small cells (N < 10) and near-100% groups. If any K-12 grade of a district is suppressed, k12_total
  is "All Grades" less pre-K; prek is 0 where suppressed. Only very small districts are affected.

The query sums nothing itself: it reads OSPI's district rows (aggregate counts) through the Socrata API.

    python -I tools/state_enrollment/fetch_wa.py [--refresh]
writes data/derived/state_enrollment/WA.csv
"""
import argparse, json, os, sys, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
from _helpers import finish
from se_util import raw
from common import get

YEAR, DS = '2025-26', 'wvqy-yp3m'
API = f'https://data.wa.gov/resource/{DS}.json'
PAGE = f'https://data.wa.gov/d/{DS}'
ap = argparse.ArgumentParser()
ap.add_argument('--refresh', action='store_true')
a = ap.parse_args()

q = {'$select': 'schoolyear,organizationlevel,districtcode,districtname,gradelevel,all_students,dat',
     '$where': "organizationlevel in ('District','State')", '$order': 'districtcode,gradelevel', '$limit': 50000}
R = pd.DataFrame(json.loads(get(API + '?' + urllib.parse.urlencode(q), raw('WA', f'WA_enrollment_{DS}.json'), a.refresh)))
assert 0 < len(R) < 50000 and (R.schoolyear == YEAR).all()
R['n'] = pd.to_numeric(R.all_students, errors='coerce')
R[['districtcode', 'districtname']] = R.reindex(columns=['districtcode', 'districtname']).fillna('')  # the State row has none
K12 = ['Transition to Kindergarten', 'Half-Day Kindergarten', 'Kindergarten'] + \
      ['1st Grade', '2nd Grade', '3rd Grade'] + [f'{g}th Grade' for g in range(4, 13)]
known = set(K12) | {'Pre-Kindergarten', 'All Grades'}
assert set(R.gradelevel) <= known, set(R.gradelevel) - known
IDX = ['organizationlevel', 'districtcode', 'districtname']
W = R.pivot_table(index=IDX, columns='gradelevel', values='n', aggfunc='sum').reset_index()
for c in known - set(W.columns):
    W[c] = float('nan')
# a grade row absent from the file means no students; a row present but blank is suppressed
k12rows = R[R.gradelevel.isin(K12)]
supp = set(map(tuple, k12rows[k12rows.n.isna()][IDX].values))
sup = pd.Series([tuple(v) in supp for v in W[IDX].values], index=W.index)
W['k12'] = W[K12].fillna(0).sum(axis=1)
W['pk'] = W['Pre-Kindergarten'].fillna(0)
W.loc[sup, 'k12'] = W.loc[sup, 'All Grades'] - W.loc[sup, 'pk']
st = W[W.organizationlevel == 'State'].iloc[0]
D = W[W.organizationlevel == 'District'].copy()
if sup.any():
    print(f'  {sup.sum()} districts with a suppressed grade: K-12 = All Grades - pre-K '
          f'({W[sup].k12.sum():,.0f} students)')
out = pd.DataFrame({'state': 'WA', 'school_year': YEAR, 'state_dist_code': D.districtcode, 'district': D.districtname,
                    'k12_total': D.k12.fillna(0), 'prek': D.pk, 'charter_k12': 0})
out['k12_district_managed'] = out.k12_total
out['source_url'] = PAGE
print(f'WA statewide {YEAR} (OSPI State row): All Grades {st["All Grades"]:,.0f}, pre-K {st.pk:,.0f}, K-12 {st.k12:,.0f}; '
      f'district rows K-12 {out.k12_total.sum():,.0f}')
CHARTERS = (r'Charter|Summit Public School|Pride Prep|Spokane International Academy|Rainier Prep|Rainier Valley Leadership'
            r'|Impact.*Public School|Lumen|Catalyst Public|Whatcom Intergenerational|Innovation Academy|Willow Public'
            r'|Pinnacles Prep|Cascade Public|Ashe Preparatory|Destiny Charter')
finish(out, 'WA', lambda c: str(c).zfill(5), charter_lea_by_name=CHARTERS)  # CCD: WA-17001
