"""Comparable districts: every district within a size band around PPS, with all profile measures, the candidate
letter(s) each might be in ERS's A-H, the estimated Leadership & Management share, and enrollment and staff trends
from every CCD year downloaded (tools/fetch_ccd.py --history).

    python analysis/comparables.py [--min 20000] [--max 100000]
writes data/derived/comparables.csv (one row per district) and data/derived/comparables_history.csv (district x year)
"""
import argparse, glob, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools'))
import pandas as pd
from common import RAW, DERIVED

ap = argparse.ArgumentParser()
ap.add_argument('--min', type=int, default=20000)
ap.add_argument('--max', type=int, default=100000)
a = ap.parse_args()

P = pd.read_csv(os.path.join(DERIVED, 'district_profiles.csv'), dtype={'leaid': str})
C = P[(P.enrollment >= a.min) & (P.enrollment <= a.max)].copy()
M = pd.read_csv(os.path.join(DERIVED, 'ers_match_candidates.csv'), dtype={'leaid': str})
lab = M[M['rank'] <= 6].groupby('leaid').apply(lambda g: '; '.join(f"{r.letter}#{r['rank']} ({r.score:.1f})" for _, r in g.sort_values('score').iterrows()))
C['ers_letter_candidate'] = C.leaid.map(lab).fillna('')
L = os.path.join(DERIVED, 'lm_estimates.csv')
if os.path.exists(L):
    E = pd.read_csv(L, dtype={'leaid': str})
    C = C.merge(E[['leaid', 'lm_estimate', 'lm_estimate_rmse']], on='leaid', how='left')

H = []
for f in sorted(glob.glob(os.path.join(RAW, 'ccd_districts_*.json'))):
    y = int(f[-9:-5])
    for r in json.load(open(f, encoding='utf-8')):
        if r['leaid'] in set(C.leaid):
            H.append(dict(leaid=r['leaid'], year=y, enrollment=r.get('enrollment'), schools=r.get('number_of_schools'),
                          teachers=r.get('teachers_total_fte'), staff_total=r.get('staff_total_fte'), lea_admin=r.get('lea_administrators_fte'),
                          lea_admin_support=r.get('lea_admin_support_staff_fte'), school_admin=r.get('school_administrators_fte'),
                          aides=r.get('instructional_aides_fte'), counselors=r.get('guidance_counselors_total_fte')))
H = pd.DataFrame(H)
# Census fiscal year N is school year N-1 to N, which CCD labels N-1
F = pd.concat([pd.read_csv(f, dtype={'leaid': str}) for f in glob.glob(os.path.join(DERIVED, 'census_finance_*.csv'))], ignore_index=True)
F = F[F.leaid.isin(C.leaid)].assign(year=lambda d: d.fiscal_year - 1)
H = H.merge(F[['leaid', 'year', 'exp_current', 'sal_total', 'sal_general_admin', 'sal_business_central_other', 'ben_total']],
            on=['leaid', 'year'], how='left')
if len(H):
    first, last = H.year.min(), H.year.max()
    ch = H.pivot_table(index='leaid', columns='year', values='enrollment')
    if first in ch and last in ch:
        C[f'enrollment_change_{first}_{last}'] = C.leaid.map(ch[last] / ch[first] - 1)
    H.sort_values(['leaid', 'year']).to_csv(os.path.join(DERIVED, 'comparables_history.csv'), index=False, lineterminator='\n')
C.sort_values('enrollment', ascending=False).to_csv(os.path.join(DERIVED, 'comparables.csv'), index=False, lineterminator='\n', float_format='%.4f')
print(len(C), 'comparable districts,', len(H), 'district-years')
