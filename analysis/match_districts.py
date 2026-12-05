"""Candidate districts for ERS's anonymous comparison districts A-H (deck slide 5), from public data.

For each letter, every district between --min and --max students is scored by a weighted squared distance over the
slide's measures (each difference divided by the tolerance below, which allows for the years differing: ERS uses
2025-26 budgets, CCD's latest is 2024-25, and its English learner and special education counts are older; and for
states defining "economically disadvantaged" differently):

  enrollment         log ratio against ERS's district-managed K-12 figure, tolerance 7%: the state's own
                     2025-26 count where tools/state_enrollment has fetched one, otherwise CCD 2024-25 students in
                     non-charter schools less pre-K, x (1 + --trend)
  econ dis           direct certification share, tolerance 6 points (letters marked 100% by a CEP district: skipped)
  FRL (adjusted)     tolerance 8 points, where ERS gives one (100%^^: CEP share over 90% instead)
  English learners   tolerance 3 points
  special education  tolerance 2.5 points
  avg school size    log ratio, tolerance 12%

ERS chose the eight from "30+ districts ERS has partnered with", so each letter is also ranked among districts within
--km of a dot on ERS's partner map (current or past; the map's dots are placed by hand, so the radius is generous),
and the letters are jointly assigned to distinct districts (Hungarian algorithm) both ways.

    python analysis/match_districts.py [--top 8] [--km 60] [--min 15000] [--max 120000] [--trend -0.02]
writes data/derived/ers_match_candidates.csv and data/derived/ers_match_assignment.json
"""
import argparse, json, math, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools'))
import numpy as np, pandas as pd
from scipy.optimize import linear_sum_assignment
from common import ROOT, DERIVED, wjson

ap = argparse.ArgumentParser()
ap.add_argument('--top', type=int, default=8)
ap.add_argument('--km', type=float, default=60)
ap.add_argument('--min', type=int, default=15000)
ap.add_argument('--max', type=int, default=120000)
ap.add_argument('--trend', type=float, default=-0.01, help='enrollment change from CCD year to ERS year')
a = ap.parse_args()

E = json.load(open(os.path.join(ROOT, 'data', 'ers', 'ers_budget_benchmarking_fall_2026.json'), encoding='utf-8'))
s5 = E['slide5_selection']; cols = E['columns']
P = pd.read_csv(os.path.join(DERIVED, 'district_profiles.csv'), dtype={'leaid': str})
P = P[(P.enrollment >= a.min) & (P.enrollment <= a.max)].reset_index(drop=True)
# enrollment to compare with ERS's: the state's 2025-26 district-managed K-12 count where fetched, otherwise CCD's
# 2024-25 non-charter, non-pre-K count carried forward by --trend
st = P['state_k12_district_managed'] if 'state_k12_district_managed' in P else pd.Series(np.nan, index=P.index)
yr = P['state_enrollment_year'].astype(str) if 'state_enrollment_year' in P else pd.Series('', index=P.index)
st = st.where(yr == '2025-26', st * (1 + a.trend))  # a state file for an earlier year is carried forward too
P['enroll_measure'] = st.where(st > 0, P.enrollment_k12_district_managed * (1 + a.trend))
P['enroll_source'] = np.where(st > 0, 'state ' + P.get('state_enrollment_year', pd.Series('', index=P.index)).astype(str), 'CCD 2024-25 less pre-K')
P['near_partner_km'] = P[['km_current_partner_dot', 'km_past_partner_dot']].min(axis=1)

TOL = dict(enroll=0.07, econ=0.06, frl=0.08, ell=0.03, swd=0.025, size=0.12)
def score(i):
    e = s5['enrollment_district_managed'][i]; flags = s5['pct_frl_adjusted_flags'][i]
    t = {}
    t['enroll'] = (np.log(P.enroll_measure / e) / TOL['enroll']) ** 2
    econ, frl = s5['pct_econ_dis_unadjusted'][i], s5['pct_frl_adjusted'][i]
    if '100%' in flags:  # district reports everyone eligible under CEP
        t['frl'] = (np.clip(0.9 - P.cep_share, 0, None) / 0.1) ** 2
    else:
        t['econ'] = ((P.econ_dis - econ) / TOL['econ']) ** 2
        if frl is not None:
            t['frl'] = ((P.frl_adjusted - frl) / TOL['frl']) ** 2
    t['ell'] = ((P.ell - s5['pct_ell'][i]) / TOL['ell']) ** 2
    t['swd'] = ((P.swd - s5['pct_swd'][i]) / TOL['swd']) ** 2
    t['size'] = (np.log(P.avg_school_size / s5['avg_school_size'][i]) / TOL['size']) ** 2
    T = pd.DataFrame(t).fillna(9.0)  # a missing measure counts as 3 tolerances off
    return T.sum(axis=1), T

letters = [c for c in cols if len(c) == 1]
rows, S = [], {}
for L in letters:
    i = cols.index(L)
    tot, T = score(i)
    S[L] = tot.values
    for j in np.argsort(tot.values)[:a.top * 4]:
        p = P.iloc[j]
        rows.append(dict(letter=L, rank=0, score=round(float(tot.iloc[j]), 2), near_partner=bool(p.near_partner_km <= a.km),
                         partner_km=round(float(p.near_partner_km), 0), leaid=p.leaid, district=p.lea_name, state=p.state_location,
                         enrollment=int(p.enrollment), enrollment_district_managed=int(p.enroll_measure) if p.enroll_measure == p.enroll_measure else 0, enroll_source=p.enroll_source, econ_dis=round(p.econ_dis, 3), frl_adjusted=round(p.frl_adjusted, 3),
                         cep_share=round(p.cep_share, 2), ell=round(p.ell, 3), swd=round(p.swd, 3), avg_school_size=round(p.avg_school_size) if p.avg_school_size == p.avg_school_size else None,
                         **{f'z_{k}': round(float(v), 1) for k, v in T.iloc[j].items()}))
C = pd.DataFrame(rows)
C['rank'] = C.groupby('letter').score.rank(method='first').astype(int)
C['rank_near_partner'] = C[C.near_partner].groupby('letter').score.rank(method='first')
C.to_csv(os.path.join(DERIVED, 'ers_match_candidates.csv'), index=False, lineterminator='\n')

def assign(mask):
    M = np.vstack([np.where(mask, S[L], 1e6) for L in letters])
    r, c = linear_sum_assignment(M)
    return {letters[i]: dict(leaid=P.leaid[j], district=P.lea_name[j], state=P.state_location[j], enrollment=int(P.enroll_measure[j]), enroll_source=P.enroll_source[j],
                             score=round(float(M[i, j]), 2), partner_km=round(float(P.near_partner_km[j]))) for i, j in zip(r, c)}
res = dict(all=assign(np.ones(len(P), bool)), near_partner=assign((P.near_partner_km <= a.km).values),
           tolerances=TOL, params=vars(a))
wjson(res, 'data', 'derived', 'ers_match_assignment.json')

for L in letters:
    i = cols.index(L)
    print(f"\n{L}: ERS {s5['enrollment_district_managed'][i]:,} students, econ {s5['pct_econ_dis_unadjusted'][i]:.0%}, FRL {s5['pct_frl_adjusted'][i]}, "
          f"ELL {s5['pct_ell'][i]:.0%}, SWD {s5['pct_swd'][i]:.0%}, school {s5['avg_school_size'][i]}")
    for _, r in C[C.letter == L].sort_values('score').head(a.top).iterrows():
        print(f"  {r.score:6.1f} {'*' if r.near_partner else ' '} {r.district[:44]:44} {r.state} {r.enrollment_district_managed:7,} econ {r.econ_dis:.0%} frl {r.frl_adjusted:.0%} "
              f"cep {r.cep_share:.0%} ell {r.ell:.0%} swd {r.swd:.0%} size {r.avg_school_size:4} ({r.partner_km:.0f} km)")
print('\nJoint assignment (distinct districts), near a partner dot:')
for L, v in res['near_partner'].items():
    print(f"  {L}: {v['district']}, {v['state']} ({v['enrollment']:,}; score {v['score']}; {v['partner_km']} km)")
print('Joint assignment, any district:')
for L, v in res['all'].items():
    print(f"  {L}: {v['district']}, {v['state']} ({v['enrollment']:,}; score {v['score']}; {v['partner_km']} km)")
