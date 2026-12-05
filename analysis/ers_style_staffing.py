"""ERS-style staffing categories from state staffing files, through data/ers/position_crosswalk*.csv (one per state after MA's).

FTE at schools are "school reported". District-office FTE take the crosswalk's category: Leadership & Management
(lm), Shared Services, School on Central, or excluded (substitutes, security; operations staff aren't in the state
files used here). L&M FTE also get ERS's position types (slide 24). A crosswalk row with job_class "*" covers every
class not listed for that state.

    python analysis/ers_style_staffing.py
writes data/derived/ers_style_staffing.csv (district x year) and prints PPS's ERS candidates found in the state files
"""
import glob, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools'))
import pandas as pd
from common import ROOT, DERIVED

X = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(os.path.join(ROOT, 'data', 'ers', 'position_crosswalk*.csv')))]).fillna('')  # position_crosswalk.csv (MA) and position_crosswalk_<ST>.csv
out = []
for f in glob.glob(os.path.join(DERIVED, 'state_staff', '*.csv')):
    S = pd.read_csv(f, dtype={'leaid': str, 'state_dist_code': str})
    st = S.state.iloc[0]; x = X[X.state == st]
    cat = dict(zip(x.job_class, x.office_category)); typ = dict(zip(x.job_class, x.position_type))
    S['category'] = S.job_class.map(cat).fillna(cat.get('*', 'school_on_central'))
    S['ptype'] = S.job_class.map(typ).fillna('')
    for (y, lea, code, name), g in S.groupby(['school_year', 'leaid', 'state_dist_code', 'district'], dropna=False):
        off = g.groupby('category').fte_district_office.sum()
        r = dict(state=st, school_year=y, leaid=lea, state_dist_code=code, district=name,
                 school_reported=g.loc[~g.job_class.isin([k for k, v in cat.items() if v == 'excluded']), 'fte_schools'].sum(),
                 lm=off.get('lm', 0.0), shared_services=off.get('shared_services', 0.0), school_on_central=off.get('school_on_central', 0.0))
        r['total'] = r['school_reported'] + r['lm'] + r['shared_services'] + r['school_on_central']
        for k in ('lm', 'shared_services', 'school_on_central', 'school_reported'):
            r[f'{k}_share'] = r[k] / r['total'] if r['total'] else None
        lm = g[g.category == 'lm'].groupby('ptype').fte_district_office.sum()
        for t in ('exec_director', 'coordinator_manager', 'individual_contributor', 'sec_clerk'):
            r[f'lm_{t}'] = lm.get(t, 0.0); r[f'lm_{t}_share'] = lm.get(t, 0.0) / r['lm'] if r['lm'] else None
        out.append(r)
O = pd.DataFrame(out)
O.to_csv(os.path.join(DERIVED, 'ers_style_staffing.csv'), index=False, lineterminator='\n', float_format='%.4f')
print(len(O), 'district-years ->', os.path.join(DERIVED, 'ers_style_staffing.csv'))

# the candidates for A-H that these files cover, against ERS's slides 8/10 and 13
E = json.load(open(os.path.join(ROOT, 'data', 'ers', 'ers_budget_benchmarking_fall_2026.json'), encoding='utf-8'))
lm = dict(zip(E['slide10_pct_staff_leadership_management']['columns'], E['slide10_pct_staff_leadership_management']['values']))
s13 = E['slide13_lm_position_type_shares']; cols13 = s13['columns']
Cand = pd.read_csv(os.path.join(DERIVED, 'ers_match_candidates.csv'), dtype={'leaid': str})
C = Cand[Cand['rank'] <= 8].merge(O, on='leaid')
for _, r in C.sort_values(['letter', 'score', 'school_year']).iterrows():
    i = cols13.index(r.letter)
    print(f"{r.letter} #{r['rank']} {r.district_x[:30]:30} {r.school_year}: L&M {r.lm_share:.1%} (ERS {lm[r.letter]:.1%}); total {r.total:,.0f}; "
          f"types exec {r.lm_exec_director_share:.0%}/{s13['exec_director'][i]:.0%} coord {r.lm_coordinator_manager_share:.0%}/{s13['coordinator_manager'][i]:.0%} "
          f"IC {r.lm_individual_contributor_share:.0%}/{s13['individual_contributor'][i]:.0%} clerk {r.lm_sec_clerk_share:.0%}/{s13['sec_clerk_other_admin'][i]:.0%}")
