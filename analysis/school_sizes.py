"""Number and size of schools for PPS and the leading A-H candidates, from CCD's school directory (latest year).

Regular schools as in district_profiles.py (school type regular, not charter, not virtual, with students); CCD
enrollment includes pre-K. Levels are CCD's: primary, middle, high, other (mostly K-8 and other spans).
Compared with ERS's slide 5 average school size and the school count it implies (enrollment / average size).

    python -I analysis/school_sizes.py
writes data/derived/school_sizes_candidates.csv (one row per school) and prints a summary
"""
import glob, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools'))
import pandas as pd
from common import ROOT, RAW, DERIVED

DISTRICTS = [('PPS', '4110040', None), ('A', '0802490', 'Boulder Valley'), ('B', '3904378', 'Cleveland'),
             ('C', '0607440', 'Capistrano'), ('D', '3904380', 'Columbus'), ('E', '4832940', 'North East ISD'),
             ('F', '2601103', 'Detroit'), ('G', '0803360', 'Denver'), ('H', '4819650', 'Fort Bend')]
LEVEL = {1: 'primary', 2: 'middle', 3: 'high', 4: 'other'}

sdir = max(glob.glob(os.path.join(RAW, 'ccd_schools_20??')), key=lambda d: len(os.listdir(d)))
year = sdir[-4:]
ids = {d[1] for d in DISTRICTS}
S = pd.concat([pd.DataFrame(json.load(open(f, encoding='utf-8'))) for f in glob.glob(os.path.join(sdir, '*.json'))], ignore_index=True)
S = S[S.leaid.isin(ids)].copy()
S['enrollment'] = pd.to_numeric(S.enrollment, errors='coerce').where(lambda v: v >= 0)
S = S[(S.school_type == 1) & (S.charter != 1) & (~S.virtual.isin([1, 2])) & (S.enrollment > 0)]
S['level'] = S.school_level.map(LEVEL).fillna('other')
lab = {d[1]: d[0] for d in DISTRICTS}
S['letter'] = S.leaid.map(lab)
S['grades'] = S.lowest_grade_offered.astype(str) + '-' + S.highest_grade_offered.astype(str)
out = S[['letter', 'leaid', 'lea_name', 'ncessch', 'school_name', 'level', 'grades', 'enrollment']].sort_values(['letter', 'level', 'enrollment'])
dest = os.path.join(DERIVED, 'school_sizes_candidates.csv')
out.to_csv(dest, index=False, lineterminator='\n')

E = json.load(open(os.path.join(ROOT, 'data', 'ers', 'ers_budget_benchmarking_fall_2026.json'), encoding='utf-8'))['slide5_selection']
ers = {'PPS': 0, 'A': 3, 'B': 4, 'C': 5, 'D': 6, 'E': 7, 'F': 8, 'G': 9, 'H': 10}
print(f'CCD {year}-{int(year[2:]) + 1} regular non-charter schools -> {dest}')
for letter, lea, name in DISTRICTS:
    g = S[S.leaid == lea]
    i = ers[letter]; enr, size = E['enrollment_district_managed'][i], E['avg_school_size'][i]
    lv = g.groupby('level').enrollment.agg(['size', 'median'])
    print(f"{letter:3} {(name or 'Portland'):15} ERS {enr / size:4.0f} schools, avg {size}; CCD {len(g):3} schools, mean {g.enrollment.mean():4.0f}, "
          f"median {g.enrollment.median():4.0f}, range {g.enrollment.min():.0f}-{g.enrollment.max():.0f}; "
          + '; '.join(f"{k} {int(r['size'])} (median {r['median']:.0f})" for k, r in lv.iterrows())
          + f"; primary under 350: {(g[g.level == 'primary'].enrollment < 350).sum()}")
