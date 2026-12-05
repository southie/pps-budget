"""California: K-12 enrollment by district for 2025-26 from CDE's Census Day enrollment file (DataQuest download
"cdenroll2526.txt", first Wednesday in October 2025), by grade with a charter flag.

The file has rows by aggregate level (T state, C county, D district, S school), charter status (ALL, Y, N) and
reporting category (TA = all students). CDE reports every charter school, dependent or independent, under the
district that authorized it (its CDS code carries the authorizer's district code), so the district rows with
Charter=ALL include them and the Charter=Y rows give charter_k12. The census covers transitional kindergarten
through grade 12 (TK counted as K here) and no preschool, so prek is 0: CDE does not report pre-K in this file.

    python -I tools/state_enrollment/fetch_ca.py [--refresh]
writes data/derived/state_enrollment/CA.csv
"""
import argparse, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pandas as pd
from common import RAW, get, ccd_districts, write_state_enrollment

YEAR = '2025-26'
URL = 'https://www3.cde.ca.gov/demo-downloads/census/cdenroll2526.txt'
ap = argparse.ArgumentParser()
ap.add_argument('--refresh', action='store_true')
a = ap.parse_args()
dest = os.path.join(RAW, 'state_enrollment', 'CA', os.path.basename(URL))
try:
    get(URL, dest, a.refresh)
except Exception as e:
    sys.exit(f'CA: could not download {URL} ({e}). CDE sometimes blocks scripts: download it in a browser '
             f'(DataQuest > Downloadable data files > Census Day enrollment) and save it as {dest}.')
d = pd.read_csv(dest, sep='\t', dtype=str, encoding='latin-1', quoting=3)
assert set(d.AcademicYear) == {YEAR}, set(d.AcademicYear)
G = ['GR_TK', 'GR_KN'] + [f'GR_{g:02d}' for g in range(1, 13)]
d = d[(d.ReportingCategory == 'TA') & d.AggregateLevel.isin(['D', 'T'])].copy()
for c in G + ['TOTAL_ENR']:
    d[c] = pd.to_numeric(d[c], errors='coerce').fillna(0)
d['k12'] = d[G].sum(axis=1)
st = d[(d.AggregateLevel == 'T') & (d.Charter == 'ALL')].iloc[0]
print(f'CA statewide {YEAR}: TOTAL_ENR {st.TOTAL_ENR:,.0f}, TK-12 by grade {st.k12:,.0f} (charter Y {d[(d.AggregateLevel == "T") & (d.Charter == "Y")].k12.iloc[0]:,.0f})')

D = d[d.AggregateLevel == 'D']
D = D.assign(code=D.CountyCode.str.zfill(2) + D.DistrictCode.str.zfill(5))
W = D.pivot_table(index='code', columns='Charter', values='k12', aggfunc='sum', fill_value=0)
names = D.drop_duplicates('code').set_index('code').DistrictName
out = pd.DataFrame({'state': 'CA', 'school_year': YEAR, 'state_dist_code': W.index, 'district': names.reindex(W.index).values,
                    'k12_total': W['ALL'].values, 'prek': 0, 'charter_k12': W.get('Y', 0).values})
out['k12_district_managed'] = out.k12_total - out.charter_k12
out['source_url'] = URL
out = out[out.k12_total > 0]

C = ccd_districts('CA')
key = dict(zip(C.state_leaid.str.zfill(7), C.leaid))
out['leaid'] = out.state_dist_code.map(key)
miss = out[out.leaid.isna() & (out.k12_total > 5000)]
for _, r in miss.iterrows():
    print(f'  unmatched over 5,000: {r.state_dist_code} {r.district} {r.k12_total:,.0f}')
write_state_enrollment(out, 'CA')
