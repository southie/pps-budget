"""Check candidate districts for A-H against ERS's staffing slides, and calibrate public categories to ERS's.

For a set of candidates (default: both joint assignments in data/derived/ers_match_assignment.json, plus PPS), compares
ERS's figures with the public proxies:
  slide 10  % of staff in Leadership & Management   vs  CCD district-office staff share (LEA administrators + their
                                                         support staff) and Census central salaries share (general
                                                         administration + business/central/other support salaries)
  slide 6   total FTE per 1,000 students (ERS's adjusted value / PPS's 39,805 x 1,000)
                                                     vs  CCD staff per 1,000 (all categories, and without "other")
  slide 18  school-based FTE per school               vs  CCD school staff + teachers + aides + counselors per regular school
Then fits ERS's L&M share on each proxy across the candidates (least squares through the PPS point too) and applies
it to every district of comparable size, as an estimate of what ERS would code as L&M (with the fit's error).
A candidate far off the fitted line is either misidentified or codes its staff differently.

    python analysis/calibrate_classification.py [--set near_partner|all|both] [--min 20000] [--max 100000]
writes data/derived/ers_calibration.json and data/derived/lm_estimates.csv
"""
import argparse, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools'))
import numpy as np, pandas as pd
from common import ROOT, DERIVED, PPS_LEAID, wjson

ap = argparse.ArgumentParser()
ap.add_argument('--set', default='both')
ap.add_argument('--min', type=int, default=20000)
ap.add_argument('--max', type=int, default=100000)
a = ap.parse_args()

E = json.load(open(os.path.join(ROOT, 'data', 'ers', 'ers_budget_benchmarking_fall_2026.json'), encoding='utf-8'))
cols = E['columns']; s10 = E['slide10_pct_staff_leadership_management']
lm = dict(zip(s10['columns'], s10['values']))
fte_adj = dict(zip(cols, E['slide6_total_fte_adjusted_to_pps_enrollment']['values']))
sch = dict(zip(E['slide18_school_based_fte_per_school']['columns'], E['slide18_school_based_fte_per_school']['values']))
PPS_E = E['slide5_selection']['enrollment_district_managed'][0]
P = pd.read_csv(os.path.join(DERIVED, 'district_profiles.csv'), dtype={'leaid': str}).set_index('leaid')
P['ccd_staff_per_1000'] = 10 * P.staff_per_100_students
P['ccd_staff_no_other_per_1000'] = 1000 * (P.staff_staff_total - P.staff_support_staff_other.fillna(0)) / P.enrollment
P['ccd_school_staff_per_school'] = (P.staff_school_staff_total.fillna(0) + P.staff_teachers_total.fillna(0) + P.staff_instructional_aides.fillna(0)
                                    + P.staff_guidance_counselors_total.fillna(0)) / P.regular_schools

A = json.load(open(os.path.join(DERIVED, 'ers_match_assignment.json'), encoding='utf-8'))
sets = ['near_partner', 'all'] if a.set == 'both' else [a.set]
rows = []
for st in sets:
    for L, v in A[st].items():
        rows.append(dict(set=st, letter=L, leaid=v['leaid']))
rows.append(dict(set='pps', letter='Portland 2025', leaid=PPS_LEAID))
out = []
for r in rows:
    p = P.loc[r['leaid']]; L = r['letter']
    out.append(dict(**r, district=p.lea_name, state=p.state_location,
                    ers_lm=lm.get(L), ccd_lea_share=round(p.lea_staff_share, 4), census_central_sal_share=round(p.fin_sal_share_central, 4),
                    census_central_exp_share=round(p.fin_share_central, 4),
                    ers_fte_per_1000=round(fte_adj[L] / PPS_E * 1000, 1) if L in fte_adj else None,
                    ccd_staff_per_1000=round(p.ccd_staff_per_1000, 1), ccd_staff_no_other_per_1000=round(p.ccd_staff_no_other_per_1000, 1),
                    ers_school_fte_per_school=sch.get(L), ccd_school_staff_per_school=round(p.ccd_school_staff_per_school, 1)))
T = pd.DataFrame(out)
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 30)
print(T.drop(columns=['leaid']).to_string(index=False))

fits = {}
for st in sets:
    U = T[(T.set.isin([st, 'pps'])) & T.ers_lm.notna()]
    for proxy in ('ccd_lea_share', 'census_central_sal_share', 'census_central_exp_share'):
        x, y = U[proxy].values.astype(float), U.ers_lm.values.astype(float)
        ok = np.isfinite(x)
        if ok.sum() < 4: continue
        b, c = np.polyfit(x[ok], y[ok], 1); pred = b * x[ok] + c
        r = float(np.corrcoef(x[ok], y[ok])[0, 1]); rmse = float(np.sqrt(((pred - y[ok]) ** 2).mean()))
        fits[f'{st}:{proxy}'] = dict(slope=round(float(b), 3), intercept=round(float(c), 4), r=round(r, 2), rmse=round(rmse, 4), n=int(ok.sum()))
        print(f'{st:13} ERS L&M ~ {proxy:26}: r = {r:5.2f}, rmse {rmse * 100:.1f} points, n = {ok.sum()}')

best = max(fits.items(), key=lambda kv: abs(kv[1]['r'])) if fits else None
wjson(dict(rows=out, fits=fits, best=best and dict(name=best[0], **best[1])), 'data', 'derived', 'ers_calibration.json')
if best:
    proxy = {'ccd_lea_share': 'lea_staff_share', 'census_central_sal_share': 'fin_sal_share_central',
             'census_central_exp_share': 'fin_share_central'}[best[0].split(':')[1]]; f = best[1]
    C = P[(P.enrollment >= a.min) & (P.enrollment <= a.max)].copy()
    C['lm_estimate'] = f['slope'] * C[proxy] + f['intercept']
    C['lm_estimate_rmse'] = f['rmse']; C['lm_proxy'] = proxy
    C[['lea_name', 'state_location', 'enrollment', proxy, 'lm_estimate', 'lm_estimate_rmse', 'lm_proxy']].sort_values('enrollment', ascending=False) \
        .to_csv(os.path.join(DERIVED, 'lm_estimates.csv'), lineterminator='\n', float_format='%.4f')
    print(f'best proxy {best[0]} (r {f["r"]}); estimates for {len(C)} districts -> data/derived/lm_estimates.csv')

# ---------- leave-one-out check of each letter's candidates ----------
# For each letter, fit ERS L&M ~ Census central salary share on the other seven letters (near-partner assignment) and
# PPS, then score that letter's top slide-5 candidates (any distance from the partner map) by their residual.
Cand = pd.read_csv(os.path.join(DERIVED, 'ers_match_candidates.csv'), dtype={'leaid': str})
base = T[T.set.isin(['near_partner', 'pps'])].set_index('letter')
loo = {}
print('\nLeave-one-out: residual of ERS L&M from the line through the other letters (points), top slide-5 candidates')
for L in [c for c in cols if len(c) == 1]:
    U = base.drop(index=L)
    b, c = np.polyfit(U.census_central_sal_share.astype(float), U.ers_lm.astype(float), 1)
    cands = Cand[Cand.letter == L].sort_values('score').head(6)
    res = []
    for _, k in cands.iterrows():
        x = P.loc[k.leaid, 'fin_sal_share_central']
        res.append(dict(leaid=k.leaid, district=k.district, state=k.state, slide5_score=k.score, near_partner=bool(k.near_partner),
                        residual_points=round(float((lm[L] - (b * x + c)) * 100), 2) if x == x else None))
    loo[L] = res
    print(f"{L} (ERS L&M {lm[L]:.1%}): " + '; '.join(f"{r['district'][:24]} {r['state']} s5 {r['slide5_score']:.1f}{'*' if r['near_partner'] else ''} "
                                                    f"res {r['residual_points'] if r['residual_points'] is not None else 'na'}" for r in res))
wjson(dict(json.load(open(os.path.join(DERIVED, 'ers_calibration.json'), encoding='utf-8')), leave_one_out=loo), 'data', 'derived', 'ers_calibration.json')
