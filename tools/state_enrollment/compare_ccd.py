"""Print a state's largest districts from data/derived/state_enrollment/<ST>.csv beside CCD 2024-25 membership.

    python -I tools/state_enrollment/compare_ccd.py TX [n]
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pandas as pd
from common import DERIVED, ccd_districts

st, n = sys.argv[1].upper(), int(sys.argv[2]) if len(sys.argv) > 2 else 15
d = pd.read_csv(os.path.join(DERIVED, 'state_enrollment', f'{st}.csv'), dtype={'leaid': str, 'state_dist_code': str})
C = ccd_districts(st).assign(leaid=lambda x: x.leaid.astype(str))
m = d.merge(C[['leaid', 'ccd_enrollment']], on='leaid', how='left')
m['dm/ccd'] = (m.k12_district_managed / m.ccd_enrollment).round(3)
m['(k12+pk)/ccd'] = ((m.k12_total + m.prek) / m.ccd_enrollment).round(3)
cols = ['district', 'k12_total', 'prek', 'charter_k12', 'k12_district_managed', 'ccd_enrollment', 'dm/ccd', '(k12+pk)/ccd']
pd.set_option('display.width', 200)
print(m.sort_values('k12_total', ascending=False).head(n)[cols].to_string(index=False))
print('charter_k12 > 0:'); print(m[m.charter_k12 > 0].sort_values('charter_k12', ascending=False).head(n)[cols].to_string(index=False))
