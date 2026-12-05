"""Massachusetts: staff FTE by job class for every district, split into district office and schools (DESE's
"Staffing by job classification, race and gender", Education-to-Career open data portal, dataset j5ue-xkfn).

The dataset gives each job class for the whole district (org_type District) and for each school (org_type School);
the district office is the district total less its schools. The portal sums by district on its server, so no
individual records are involved (the dataset has none: it is FTE counts by group).

    python tools/fetch_state_staff_ma.py [--years 2026,2025]
writes data/derived/state_staff/MA.csv: state, school_year, state_dist_code, leaid, district, job_category,
job_class, fte_district_total, fte_schools, fte_district_office
"""
import argparse, json, os, sys, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
from common import RAW, DERIVED, get

API = 'https://educationtocareer.data.mass.gov/resource/j5ue-xkfn.json'
ap = argparse.ArgumentParser()
ap.add_argument('--years', default='')
ap.add_argument('--refresh', action='store_true')
a = ap.parse_args()
q = lambda **p: json.loads(get(API + '?' + urllib.parse.urlencode(p)))
years = [y for y in a.years.split(',') if y] or [r['sy'] for r in q(**{'$select': 'sy', '$group': 'sy', '$order': 'sy DESC', '$limit': 2})]

rows = []
for y in years:
    off = 0
    while True:
        part = json.loads(get(API + '?' + urllib.parse.urlencode({
            '$select': 'dist_code,dist_name,org_type,jobclass_cat,jobclass,sum(fte_total) as fte',
            '$where': f"sy='{y}' AND org_type in ('District','School') AND jobclass != 'All'",
            '$group': 'dist_code,dist_name,org_type,jobclass_cat,jobclass', '$order': 'dist_code', '$limit': 50000, '$offset': off}),
            os.path.join(RAW, 'state_staff', f'MA_{y}_{off}.json'), a.refresh))
        rows += [dict(r, sy=y) for r in part]
        if len(part) < 50000: break
        off += 50000
    print('MA', y, len(rows), 'rows so far')

R = pd.DataFrame(rows); R['fte'] = R.fte.astype(float)
W = R.pivot_table(index=['sy', 'dist_code', 'dist_name', 'jobclass_cat', 'jobclass'], columns='org_type', values='fte', aggfunc='sum', fill_value=0).reset_index()
W = W.rename(columns={'sy': 'school_year', 'dist_code': 'state_dist_code', 'dist_name': 'district', 'jobclass_cat': 'job_category',
                      'jobclass': 'job_class', 'District': 'fte_district_total', 'School': 'fte_schools'})
W['fte_district_office'] = (W.fte_district_total - W.fte_schools).clip(lower=0)
W.insert(0, 'state', 'MA')

# NCES LEAID through CCD's state district ID (MA-<4 digits> = the first 4 of DESE's 8-digit district code)
cc = max((f for f in os.listdir(RAW) if f.startswith('ccd_districts_')), key=lambda f: int(f[-9:-5]))
D = pd.DataFrame(json.load(open(os.path.join(RAW, cc), encoding='utf-8')))
D = D[D.state_leaid.astype(str).str.startswith('MA-')]
key = dict(zip(D.state_leaid.str[3:].str.zfill(4), D.leaid))
W.insert(4, 'leaid', W.state_dist_code.str[:4].map(key))
os.makedirs(os.path.join(DERIVED, 'state_staff'), exist_ok=True)
out = os.path.join(DERIVED, 'state_staff', 'MA.csv')
W.to_csv(out, index=False, lineterminator='\n', float_format='%.2f')
n = W.groupby('state_dist_code').leaid.first()
print(len(W), 'rows,', n.notna().sum(), 'of', len(n), 'districts matched to NCES ->', out)
if n.isna().any(): print('unmatched:', ', '.join(W[W.leaid.isna()].district.unique()[:15]))
