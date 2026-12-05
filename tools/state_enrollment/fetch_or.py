"""Oregon: K-12 enrollment by district for 2025-26 (October 1, 2025 count) from ODE's Fall Membership Report
(fallmembershipreport_20252026.xlsx, School and District sheets).

Definitions
- ODE's fall membership counts kindergarten through grade 12 only: pre-K is not reported (prek is left blank).
- ODE lists under each district every site where the district enrolls students. This table counts the district's
  public schools only: School Type "Regular School", "Alternative School", "Special Education School",
  "Recovery School", "CTE Site" and the charter types. It leaves out students ODE reports at the district level with no
  school (School Type "District"), in private schools and community colleges the district contracts with ("Private",
  "Community College"), and in care, treatment, hospital, juvenile-detention and ESD programs. This is the set NCES's
  CCD lists as the district's schools: for Portland Public Schools, Regular + Alternative in 2024-25 is 40,589, CCD's
  2024-25 non-charter membership exactly. Each district's excluded counts by type are written beside the main file
  (OR_excluded_by_type.csv) for anyone who wants to add them back.
- charter_k12: schools of type "Charter School" (and "Recovery School/Charter School"). Oregon's charters are sponsored
  by a district (a few by the state or an ESD) and reported under that district.

    python -I tools/state_enrollment/fetch_or.py [--refresh]
writes data/derived/state_enrollment/OR.csv
"""
import argparse, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
from se_util import raw
from common import DERIVED, ccd_districts, get, write_state_enrollment

YEAR, FY = '2025-26', '20252026'
URL = f'https://www.oregon.gov/ode/reports-and-data/students/Documents/fallmembershipreport_{FY}.xlsx'
OWN = {'Regular School', 'Alternative School', 'Special Education School', 'Recovery School', 'CTE Site',
       'Charter School', 'Recovery School/Charter School'}
CHARTER = {'Charter School', 'Recovery School/Charter School'}
ap = argparse.ArgumentParser()
ap.add_argument('--refresh', action='store_true')
a = ap.parse_args()

f = raw('OR', os.path.basename(URL))
get(URL, f, a.refresh)
S = pd.read_excel(f, sheet_name=f'School {FY}', dtype={'School Institution ID': str})
D = pd.read_excel(f, sheet_name=f'District {FY}', dtype={'District Institution ID': str})
GR = ['Kindergarten'] + [f'Grade {g}' for g in ['One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine',
                                                 'Ten', 'Eleven', 'Twelve']]
GR = [f'{YEAR} {g}' for g in GR]
for X in (S, D):
    for c in GR:
        X[c] = pd.to_numeric(X[c], errors='coerce').fillna(0)  # '-' (no students) and 'Closed' rows are 0
    X['k12'] = X[GR].sum(axis=1)
unknown = set(S['School Type'].dropna()) - OWN - {'District', 'Private', 'Community College', 'Long Term Care and Treatment',
                                                   'Pediatric Nursing Facility', 'Hospital program', 'ESD program', 'JDEP', 'YCEP'}
assert not unknown, f'new ODE school types, decide whether they are district schools: {unknown}'
assert not D['District Name'].duplicated().any()
code = dict(zip(D['District Name'], D['District Institution ID']))
S['code'] = S['District Name'].map(code)
# schools sponsored by the state (ODE: state-sponsored charters, Oregon School for the Deaf) belong to no district
nod = S[S.code.isna()]
assert set(nod['District Name']) <= {'Oregon Department of Education'}, set(nod['District Name'])
print(f'  left out: {len(nod)} state-run or state-sponsored schools under ODE ({nod.k12.sum():,.0f} K-12)')
S = S[S.code.notna()].copy()
# the school rows add up to the district rows
chk = S.groupby('code').k12.sum().reindex(D['District Institution ID']).fillna(0).values - D.k12.values
assert abs(chk).max() < 1, 'school rows do not sum to district totals'

S['own'] = S['School Type'].isin(OWN)
S['charter'] = S['School Type'].isin(CHARTER)
k12 = S[S.own].groupby('code').k12.sum()
ch = S[S.charter].groupby('code').k12.sum()
out = pd.DataFrame({'state': 'OR', 'school_year': YEAR, 'state_dist_code': D['District Institution ID'].values,
                    'district': D['District Name'].values})
out['k12_total'] = out.state_dist_code.map(k12).fillna(0)
out['prek'] = float('nan')  # not in ODE's fall membership
out['charter_k12'] = out.state_dist_code.map(ch).fillna(0)
out['k12_district_managed'] = out.k12_total - out.charter_k12
out['source_url'] = URL
print(f'OR statewide {YEAR}: K-12 fall membership {D.k12.sum():,.0f} (all sites); in district public schools '
      f'{out.k12_total.sum():,.0f}; charter {out.charter_k12.sum():,.0f}')

# students reported under a district outside its own schools, by type (for reference)
E = S[~S.own].pivot_table(index='code', columns='School Type', values='k12', aggfunc='sum', fill_value=0)
E.insert(0, 'district', E.index.map(dict(zip(D['District Institution ID'], D['District Name']))))
E = E[E.drop(columns='district').sum(axis=1) > 0]
p = os.path.join(DERIVED, 'state_enrollment', 'OR_excluded_by_type.csv')
os.makedirs(os.path.dirname(p), exist_ok=True)
E.reset_index().rename(columns={'code': 'state_dist_code'}).to_csv(p, index=False, lineterminator='\n')

pps = S[S.code == '2180'].groupby('School Type').k12.sum()
print('  Portland SD 1J by school type:', ', '.join(f'{k} {v:,.0f}' for k, v in pps.items()))
# NCES LEAID through CCD's state_leaid (OR-00000000002180 for district 2180). Not _helpers.finish: CCD calls some
# small districts whose schools are all or mostly charters "charter agencies", but ODE's school types already say
# which of a district's schools are charters.
C = ccd_districts('OR')
out['leaid'] = out.state_dist_code.str.lstrip('0').map(dict(zip(C.state_leaid.str.lstrip('0'), C.leaid)))
for _, r in out[out.leaid.isna() & (out.k12_total > 5000)].iterrows():
    print(f'  UNMATCHED over 5,000: {r.state_dist_code} {r.district} {r.k12_total:,.0f}')
write_state_enrollment(out, 'OR')
