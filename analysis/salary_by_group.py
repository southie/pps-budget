"""Average salary by district and salary group, from data/derived/state_salaries/<ST>.csv (tools/salaries_common.py),
for converting salary dollars by function into FTE.

For each district and group: the FTE-weighted average of its rows (a plain mean of positions where the source gives no
FTE: TN, MD), on the base-salary basis where there is one, from the preferred year (WA 2024-25 final: the 2025-26
preliminary S-275 has assignment-salary errors in some districts, e.g. Tacoma's administrators; OK 2025-26 end of year
rather than 2026-27 initial; otherwise the latest). L&M groups use district-office rows where the source splits
locations (else all); school_admin and teacher use school rows (else all). Each row also carries the district's metro
area (CCD CBSA) and OEWS's annual mean there for education administrators (11-9032) and secretaries (43-6014).

    python -I analysis/salary_by_group.py
writes data/derived/salary_by_group.csv and prints PPS and its peers
"""
import glob, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools'))
import pandas as pd
from common import DERIVED

SD = os.path.join(DERIVED, 'state_salaries')
GROUPS = ['lm_exec', 'lm_coord_manager', 'lm_individual_contributor', 'lm_clerical', 'shared_services', 'school_admin', 'teacher', 'school_support']
PREF_YEAR = {'WA': 2025, 'OK': 2026}
S = pd.concat([pd.read_csv(f, dtype={'leaid': str, 'state_dist_code': str}) for f in glob.glob(os.path.join(SD, '[A-Z][A-Z].csv'))])
S = S[S.leaid.notna() & S.salary_group.isin(GROUPS)]
out = []
for (st, lea), g in S.groupby(['state', 'leaid']):
    y = PREF_YEAR.get(st, g.school_year.max())
    g = g[g.school_year == (y if (g.school_year == y).any() else g.school_year.max())]
    if (g.salary_basis == 'base').any():
        g = g[g.salary_basis == 'base']
    r = dict(state=st, leaid=lea, district=g.district.iloc[0], school_year=g.school_year.iloc[0])
    for grp in GROUPS:
        h = g[g.salary_group == grp]
        pref = 'office' if grp.startswith('lm_') or grp == 'shared_services' else 'school'
        if (h.location == pref).any():
            h = h[h.location == pref]
        if h.empty:
            continue
        w = h.fte.fillna(0)
        r[grp] = (h.avg_salary * w).sum() / w.sum() if w.sum() > 0 else h.avg_salary.mean()
        r[grp + '_fte'] = w.sum() if w.sum() > 0 else None
        r[grp + '_location'] = h.location.iloc[0]
    r['sources'] = '; '.join(sorted(g.source.unique()))
    out.append(r)
O = pd.DataFrame(out)

# metro fallback (OEWS)
M = pd.read_csv(os.path.join(SD, 'OEWS_district_msa.csv'), dtype=str)
W = pd.read_csv(os.path.join(SD, 'OEWS.csv'), dtype={'area_code': str, 'industry': str})
W = W[(W.area_type == 'msa') & (W.industry == '000000')]
O = O.merge(M[['leaid', 'cbsa', 'cbsa_name']], on='leaid', how='left')
for occ, col in (('11-9032', 'oews_msa_ed_admin_k12'), ('43-6014', 'oews_msa_secretaries'), ('13-2011', 'oews_msa_accountants')):
    O[col] = O.cbsa.map(W[W.occ_code == occ].set_index('area_code').a_mean)
O.to_csv(os.path.join(DERIVED, 'salary_by_group.csv'), index=False, lineterminator='\n', float_format='%.0f')
print(len(O), 'districts ->', os.path.join(DERIVED, 'salary_by_group.csv'))

PEERS = [('4110040', 'Portland (PPS)'), ('5307710', 'Seattle'), ('5308250', 'Spokane'), ('5308700', 'Tacoma'), ('4030240', 'Tulsa'),
         ('4022770', 'Oklahoma City'), ('4832940', 'North East ISD'), ('4819650', 'Fort Bend'), ('4808940', 'Austin'),
         ('3904378', 'Cleveland'), ('3904380', 'Columbus'), ('3904375', 'Cincinnati'), ('0803360', 'Denver'), ('0802490', 'Boulder Valley'),
         ('2601103', 'Detroit'), ('2502790', 'Boston'), ('2400090', 'Baltimore City'), ('2400330', 'Frederick'), ('2400420', 'Howard'),
         ('2400390', 'Harford'), ('5509600', 'Milwaukee')]
k = lambda v: '' if pd.isna(v) else f'{v / 1000:,.0f}'
cols = ['lm_exec', 'lm_coord_manager', 'lm_individual_contributor', 'lm_clerical', 'school_admin', 'teacher']
print('\nAverage salary, $000 (base where given). MSA: OEWS 2025 mean, education administrators K-12 / secretaries')
print(f"{'district':16} {'st':2} {'year':4}  {'exec':>5} {'coord':>5} {'IC':>5} {'cler':>5} {'s.adm':>5} {'teach':>5}   MSA adm/sec")
for lea, name in PEERS:
    r = O[O.leaid == lea]
    if r.empty:
        m = M[M.leaid == lea]
        cb = m.cbsa.iloc[0] if len(m) else None
        a1 = W[(W.area_code == cb) & (W.occ_code == '11-9032')].a_mean; a2 = W[(W.area_code == cb) & (W.occ_code == '43-6014')].a_mean
        print(f"{name:16} {'':2} {'':4}  {'no state salary file':35}   {k(a1.iloc[0]) if len(a1) else ''}/{k(a2.iloc[0]) if len(a2) else ''}")
        continue
    r = r.iloc[0]
    print(f"{name:16} {r.state:2} {r.school_year:4}  " + ' '.join(f'{k(r.get(c)):>5}' for c in cols) +
          f"   {k(r.oews_msa_ed_admin_k12)}/{k(r.oews_msa_secretaries)}")
