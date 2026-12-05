"""Massachusetts: K-12 and pre-K enrollment by district for 2025-26 (October 1, 2025 count) from DESE's
"Enrollment: Grade, Race/Ethnicity, Gender, and Selected Populations" (Education-to-Career open data portal,
dataset t8td-gens; sy 2026 = school year 2025-26).

DESE reports every charter school, Commonwealth and Horace Mann alike, as its own district ("... (District)"), so a
traditional district's rows include no charter students (charter_k12 0); charter districts are kept with all their
students counted as charter. Pre-K is the pk_cnt column. The "SP" column (special education students beyond grade 12)
is left out of K-12.

    python -I tools/state_enrollment/fetch_ma.py [--refresh]
writes data/derived/state_enrollment/MA.csv
"""
import argparse, json, os, sys, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
from _helpers import finish
from common import RAW, get

SY, YEAR = '2026', '2025-26'
API = 'https://educationtocareer.data.mass.gov/resource/t8td-gens.json'
ap = argparse.ArgumentParser()
ap.add_argument('--refresh', action='store_true')
a = ap.parse_args()
G = ['k_cnt'] + [f'g{g}_cnt' for g in range(1, 13)]
url = API + '?' + urllib.parse.urlencode({'$select': ','.join(['sy', 'org_type', 'dist_code', 'dist_name', 'total_cnt', 'pk_cnt', 'sp_cnt'] + G),
                                          '$where': f"sy='{SY}' AND org_type in ('District','State')", '$limit': 5000})
R = pd.DataFrame(json.loads(get(url, os.path.join(RAW, 'state_enrollment', 'MA', f'MA_enrollment_{SY}.json'), a.refresh)))
assert len(R) and len(R) < 5000
for c in G + ['total_cnt', 'pk_cnt', 'sp_cnt']:
    R[c] = pd.to_numeric(R[c]).fillna(0)
R['k12'] = R[G].sum(axis=1)
s = R[R.dist_code == '00000000'].iloc[0]
print(f'MA statewide {YEAR}: total {s.total_cnt:,.0f}, pre-K {s.pk_cnt:,.0f}, K-12 {s.k12:,.0f}, SP {s.sp_cnt:,.0f}')
D = R[R.org_type == 'District']
out = pd.DataFrame({'state': 'MA', 'school_year': YEAR, 'state_dist_code': D.dist_code, 'district': D.dist_name,
                    'k12_total': D.k12, 'prek': D.pk_cnt, 'charter_k12': 0, 'source_url': API + f"?sy={SY}"})
out['k12_district_managed'] = out.k12_total
# DESE's 8-digit district code; CCD's state_leaid is its first 4 digits
finish(out, 'MA', lambda c: str(c)[:4].zfill(4) if len(str(c)) == 8 else str(c).zfill(4), charter_lea_by_name=r'Charter')
