"""Leadership & Management (L&M) FTE estimated from dollars: central L&M salary dollars by function (state finance
files) / the district's average L&M salary (state salary files), checked against the L&M FTE the state staffing files
count, for PPS and comparable districts.

Inputs:
- data/derived/state_finance/<ST>.csv and data/ers/function_crosswalk_<ST>.csv (tools/fetch_state_finance_*.py):
  salaries in functions the crosswalk calls lm, at the district office (program_or_location central or all), from
  the latest actual year. Only WA, OR and TX report salaries by function and location; MA (no object split),
  OH (administration includes principals' offices), MI (central staff paid under instructional support) and CO
  (only general administration) give dollars that can't be divided by a salary, and are left out.
- Average L&M salary: the ERS position-type mix (the district's own from data/derived/ers_style_staffing.csv where
  the staffing files give it, else ERS's slide 13 median) applied to the district's average salary for each type
  (data/derived/state_salaries/<ST>.csv: total pay where given, since the finance files' salaries include
  supplemental pay; else base). A type the district lacks takes the state's median for it; a district with no salary
  rows takes PPS's rates (Oregon) or its state's median. PPS: PPS's 2026-27 Adopted Budget averages (administrator
  for executive directors, nonrepresented for coordinators/managers and individual contributors, classified for
  clerical) and Portland's slide 13 mix. Salaries are moved to the finance year at 3% a year.
- Enrollment and schools: data/derived/district_profiles.csv (CCD K-12 in district-run schools, regular schools), as
  in the peer tables.

Oregon: function 2190 (direction of student support services) is in L&M per the crosswalk but holds PPS's special
education program administration; both with and without it are written.
Texas: districts charge much instructional leadership (function 21) to campuses, so Texas function-coded L&M is a
floor.

    python -I analysis/dollars_to_fte.py
writes data/derived/dollars_to_fte.csv and prints the check and PPS's rank among comparable districts
"""
import glob, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools'))
import pandas as pd
from common import ROOT, DERIVED, PPS_LEAID

STATES = ['WA', 'OR', 'TX']
TYPES = {'exec_director': 'lm_exec', 'coordinator_manager': 'lm_coord_manager',
         'individual_contributor': 'lm_individual_contributor', 'sec_clerk': 'lm_clerical'}
GROWTH = 0.03
E = json.load(open(os.path.join(ROOT, 'data', 'ers', 'ers_budget_benchmarking_fall_2026.json'), encoding='utf-8'))
s13 = E['slide13_lm_position_type_shares']
i_med, i_p25 = s13['columns'].index('Median'), s13['columns'].index('Portland 2025')
MIX_MED = {t: s13[k][i_med] for t, k in zip(TYPES, ['exec_director', 'coordinator_manager', 'individual_contributor', 'sec_clerk_other_admin'])}
MIX_PPS = {t: s13[k][i_p25] for t, k in zip(TYPES, ['exec_director', 'coordinator_manager', 'individual_contributor', 'sec_clerk_other_admin'])}

# district profiles (enrollment, schools)
P = pd.read_csv(os.path.join(DERIVED, 'district_profiles.csv'), dtype={'leaid': str}, low_memory=False)
P['enr'] = P.enrollment_k12_district_managed.fillna(P.enrollment_district_managed)
P = P.set_index('leaid')[['lea_name', 'enr', 'regular_schools']]

# staffing-file L&M FTE and mix
ST = pd.read_csv(os.path.join(DERIVED, 'ers_style_staffing.csv'), dtype={'leaid': str})
T = pd.read_csv(os.path.join(DERIVED, 'lm_by_position.csv'), dtype={'leaid': str}).dropna(subset=['leaid'])

# salaries: district x group, total pay preferred, finance-comparable year
SAL = pd.concat([pd.read_csv(f, dtype={'leaid': str}) for f in glob.glob(os.path.join(DERIVED, 'state_salaries', '[A-Z][A-Z].csv'))])
SAL = SAL[SAL.leaid.notna() & SAL.salary_group.isin(TYPES.values())]
SAL = SAL[~((SAL.state == 'WA') & (SAL.school_year != 2025))]  # 2025-26 preliminary S-275 has salary errors
SAL = SAL[(SAL.location != 'school')]


def district_salaries(g):
    """{group: (avg, year)} for one district's rows."""
    out = {}
    for grp, h in g.groupby('salary_group'):
        h = h[h.school_year == h.school_year.max()]
        h = h[h.salary_basis == 'total'] if (h.salary_basis == 'total').any() else h[h.salary_basis == 'base']
        w = h.fte.fillna(0)
        out[grp] = ((h.avg_salary * w).sum() / w.sum() if w.sum() > 0 else h.avg_salary.mean(), int(h.school_year.iloc[0]))
    return out


DS = {lea: district_salaries(g) for lea, g in SAL.groupby('leaid')}
STATE_MED = {}
for st, g in SAL.assign(leaid=SAL.leaid).groupby('state'):
    vals = {}
    for lea in g.leaid.unique():
        for grp, (v, y) in DS.get(lea, {}).items():
            vals.setdefault(grp, []).append((v, y))
    STATE_MED[st] = {grp: (pd.Series([v for v, _ in l]).median(), max(y for _, y in l)) for grp, l in vals.items()}

R = json.load(open(os.path.join(ROOT, 'data', 'pps', 'budget_2027_28_reductions.json'), encoding='utf-8'))['pps_rates_2026_27']
pps_rate = {t: R['salaries_thousands'][t] / R['fte'][t] * 1000 for t in R['fte']}
PPS_SAL = {'lm_exec': (pps_rate['administrator'], 2027), 'lm_coord_manager': (pps_rate['nonrep'], 2027),
           'lm_individual_contributor': (pps_rate['nonrep'], 2027), 'lm_clerical': (pps_rate['classified'], 2027)}


def mix_for(lea):
    s = ST[(ST.leaid == lea) & (ST.lm > 0)]
    if lea == PPS_LEAID:
        return MIX_PPS, 'slide 13 Portland 2025'
    if len(s):
        r = s.sort_values('school_year').iloc[-1]
        m = {t: r[f'lm_{t}_share'] for t in TYPES}
        if m['exec_director'] > 0 or r.state not in ('MI',):
            return m, f'staffing file {int(r.school_year)}'
    return MIX_MED, 'slide 13 median'


def avg_lm_salary(st, lea, fy):
    mix, mix_src = mix_for(lea)
    own = PPS_SAL if lea == PPS_LEAID else DS.get(lea, {})
    fb = PPS_SAL if st == 'OR' else STATE_MED.get(st, {})  # Oregon publishes no salaries by position beyond PPS's budget
    src = 'PPS 2026-27 rates' if lea == PPS_LEAID else ('district' if own else ('PPS rates' if st == 'OR' else 'state median'))
    tot = 0.0
    for t, grp in TYPES.items():
        v, y = own.get(grp) or fb.get(grp) or (None, None)
        if v is None:
            return None, src, mix_src
        tot += mix[t] * v / (1 + GROWTH) ** (y - fy)
    return tot / sum(mix.values()), src + ('' if all(g in own for g in TYPES.values()) or not own else ' + state median'), mix_src


rows = []
for st in STATES:
    F = pd.read_csv(os.path.join(DERIVED, 'state_finance', f'{st}.csv'), dtype={'leaid': str, 'function_code': str})
    X = pd.read_csv(os.path.join(ROOT, 'data', 'ers', f'function_crosswalk_{st}.csv'), dtype=str)
    F['cat'] = F.function_code.map(dict(zip(X.function_code, X.ers_category)))
    F = F[(F.basis == 'actual') & F.leaid.notna()]
    F = F[F.fiscal_year == F.fiscal_year.max()]
    fy = int(F.fiscal_year.iloc[0])
    office = F.program_or_location.isin(['central', 'all'])
    sal = F[(F.object_group == 'salaries') & (F.cat == 'lm') & office]
    tot = F[F.object_group == 'total']
    base = tot[tot.cat.isin(['lm', 'shared_services', 'school_on_central', 'school'])].groupby('leaid').amount.sum()
    lm_tot = tot[(tot.cat == 'lm') & tot.program_or_location.isin(['central', 'all'])].groupby('leaid').amount.sum()
    lm_sal = sal.groupby('leaid').amount.sum()
    lm_sal_gf = sal[sal.fund_scope == 'general fund'].groupby('leaid').amount.sum()
    lm_sal_x = sal[~sal.function_code.isin(['2190'])].groupby('leaid').amount.sum() if st == 'OR' else lm_sal
    for lea, v in lm_sal.items():
        if lea not in P.index or not v:
            continue
        a, ssrc, msrc = avg_lm_salary(st, lea, fy)
        if not a:
            continue
        s = ST[(ST.leaid == lea)].sort_values('school_year')
        t = T[T.leaid == lea]
        rows.append(dict(state=st, leaid=lea, district=P.lea_name[lea], fiscal_year=fy, enrollment=P.enr[lea],
                         schools=P.regular_schools[lea], lm_salaries=v, lm_salaries_ex2190=lm_sal_x.get(lea, 0.0),
                         lm_salaries_gf=lm_sal_gf.get(lea, 0.0),
                         lm_total=lm_tot.get(lea), lm_share_spending=lm_tot.get(lea, 0) / base[lea] if base.get(lea) else None,
                         avg_lm_salary=a, salary_source=ssrc, mix_source=msrc,
                         implied_lm_fte=v / a, implied_lm_fte_ex2190=lm_sal_x.get(lea, 0.0) / a,
                         staff_lm_fte=s.lm.iloc[-1] if len(s) else None,
                         staff_lm_year=s.school_year.iloc[-1] if len(s) else None,
                         title_lm_low=t.lm_low.iloc[0] if len(t) else None, title_lm_high=t.lm_high.iloc[0] if len(t) else None))
D = pd.DataFrame(rows)

# Oregon budget books: budgeted FTE in L&M functions (tools/fetch_or_budget_fte.py), for the finance year or the nearest
# year a book gives (adopted, amended or actual before a plain budget column, and those before proposed). Two views:
# all funds (budget_*), where the book covers every fund, and the General Fund (budget_gf_*), which every book read
# but Corvallis's gives: a General Fund book, a book's General Fund table, or the General Fund rows of an all-funds
# table. Salary dollars / budgeted FTE gives the district's own average L&M salary, which Oregon publishes nowhere else.
VRANK = {'adopted': 0, 'amended': 0, 'actual': 0, 'budget': 1, 'approved': 1, 'proposed': 2}
VIEWS = {'': lambda b: b[b.scope == 'all funds'],
         'gf_': lambda b: b[(b.scope == 'general fund') | b.fund.fillna('').str.match(r'(?i)(general fund|100 )')]}
bp = os.path.join(DERIVED, 'or_budget_fte.csv')
for v in VIEWS:
    for c in ['lm_fte', 'lm_fte_ex2190', 'school_fte', 'year', 'version']:
        D[f'budget_{v}{c}'] = None
if os.path.exists(bp):
    B = pd.read_csv(bp, dtype={'leaid': str, 'function_code': str})
    B = B[B.version.isin(list(VRANK))]
    for i, r in D[D.state == 'OR'].iterrows():
        for v, view in VIEWS.items():
            b = view(B[B.leaid == r.leaid])
            if b.empty:
                continue
            b = b.assign(gap=(b.fiscal_year - r.fiscal_year).abs(), vr=b.version.map(VRANK), act=(b.version == 'actual'))
            best = b.sort_values(['gap', 'vr', 'act', 'fiscal_year']).iloc[0]   # adopted before actual at a tie
            b = b[(b.fiscal_year == best.fiscal_year) & (b.version == best.version) & (b.document == best.document)]
            lm = b[b.ers_category == 'lm']
            D.loc[i, [f'budget_{v}lm_fte', f'budget_{v}lm_fte_ex2190', f'budget_{v}school_fte', f'budget_{v}year',
                      f'budget_{v}version']] = [lm.fte.sum(), lm[lm.function_code != '2190'].fte.sum(),
                                                b[b.ers_category == 'school'].fte.sum(), int(best.fiscal_year), best.version]
    for v in VIEWS:
        for c in ['lm_fte', 'lm_fte_ex2190', 'school_fte']:
            D[f'budget_{v}{c}'] = pd.to_numeric(D[f'budget_{v}{c}'])
    D['implied_gf_lm_fte'] = D.lm_salaries_gf / D.avg_lm_salary
    D['budget_avg_lm_salary'] = D.lm_salaries / D.budget_lm_fte
    D['budget_gf_avg_lm_salary'] = D.lm_salaries_gf / D.budget_gf_lm_fte
D['students_per_lm'] = D.enrollment / D.implied_lm_fte
D['lm_per_1000'] = 1000 * D.implied_lm_fte / D.enrollment
D['lm_per_school'] = D.implied_lm_fte / D.schools
D['lm_salary_per_student'] = D.lm_salaries / D.enrollment
D.to_csv(os.path.join(DERIVED, 'dollars_to_fte.csv'), index=False, lineterminator='\n', float_format='%.4f')
print(len(D), 'districts ->', os.path.join(DERIVED, 'dollars_to_fte.csv'))

print('\nCheck: implied L&M FTE (salary dollars / average L&M salary) against the staffing files, districts over 10,000 students')
chk = D[(D.enrollment > 10000) & D.staff_lm_fte.notna()].copy()
chk['ratio'] = chk.implied_lm_fte / chk.staff_lm_fte
for st, g in chk.groupby('state'):
    print(f'  {st}: {len(g)} districts, implied / staffing-file FTE median {g.ratio.median():.2f} '
          f'(25th-75th {g.ratio.quantile(.25):.2f}-{g.ratio.quantile(.75):.2f})')
tchk = D[(D.enrollment > 10000) & D.title_lm_high.notna()]
if len(tchk):
    inside = ((tchk.implied_lm_fte >= tchk.title_lm_low) & (tchk.implied_lm_fte <= tchk.title_lm_high)).mean()
    print(f'  TX: {len(tchk)} districts; implied / title-based high median {(tchk.implied_lm_fte / tchk.title_lm_high).median():.2f}, '
          f'inside the title range {inside:.0%}')

if 'budget_avg_lm_salary' in D:
    print('\nCheck (Oregon budget books, tools/fetch_or_budget_fte.py): implied L&M FTE against budgeted FTE in L&M '
          'functions, all funds where the book has them, else General Fund against General Fund salaries')
    b = D[D.budget_lm_fte.notna() | D.budget_gf_lm_fte.notna()].copy()
    for _, r in b.sort_values('enrollment', ascending=False).iterrows():
        v = '' if pd.notna(r.budget_lm_fte) else 'gf_'
        imp = r.implied_lm_fte if v == '' else r.implied_gf_lm_fte
        bud = r[f'budget_{v}lm_fte']
        print(f'  {r.district[:22]:22} {"all funds" if v == "" else "General Fund":12} FY{int(r[f"budget_{v}year"])} '
              f'{r[f"budget_{v}version"]:8} budget {bud:5.0f} | implied {imp:5.0f}, ratio {imp / bud:4.2f} | salary $ / '
              f'budget FTE ${r[f"budget_{v}avg_lm_salary"]:,.0f} (assumed ${r.avg_lm_salary:,.0f})')
    for v, h in [('gf_', 'General Fund (every district with a book but Corvallis)'),
                 ('', 'all funds (districts whose book covers every fund)')]:
        g = D[D[f'budget_{v}lm_fte'].notna()].copy()
        g['per1000'] = 1000 * g[f'budget_{v}lm_fte'] / g.enrollment
        g['per1000_x'] = 1000 * g[f'budget_{v}lm_fte_ex2190'] / g.enrollment
        print(f'\nBudgeted L&M FTE, {h}: per 1,000 students, students per L&M FTE and per school; without 2190 in brackets')
        for _, r in g.sort_values('per1000', ascending=False).iterrows():
            f, fx = r[f'budget_{v}lm_fte'], r[f'budget_{v}lm_fte_ex2190']
            print(f'  {r.district[:22]:22} FY{int(r[f"budget_{v}year"])} {r[f"budget_{v}version"]:8} enr {r.enrollment:6.0f} '
                  f'sch {r.schools:3.0f} | {f:5.0f} ({fx:4.0f}) FTE | {r.per1000:4.1f} ({r.per1000_x:3.1f}) per 1,000 | '
                  f'{r.enrollment / f:4.0f} ({r.enrollment / fx:4.0f}) students per L&M | {f / r.schools:4.2f} '
                  f'({fx / r.schools:4.2f}) per school')

pps = D[D.leaid == PPS_LEAID].iloc[0]
print(f'\nPPS FY{pps.fiscal_year}: L&M salaries ${pps.lm_salaries / 1e6:.1f}M (${pps.lm_salaries_ex2190 / 1e6:.1f}M without 2190) '
      f'/ ${pps.avg_lm_salary:,.0f} = {pps.implied_lm_fte:.0f} FTE ({pps.implied_lm_fte_ex2190:.0f} without 2190); '
      f'ERS: Portland 2025 372, Portland 2026 311')

band = D[D.enrollment.between(24000, 75000) & D.schools.between(50, 125)].copy()
band = pd.concat([band, D[D.leaid == PPS_LEAID]]).drop_duplicates('leaid')
cols = [('lm_salary_per_student', 'L&M salary $ per student', False), ('students_per_lm', 'students per L&M FTE', True),
        ('lm_per_school', 'L&M FTE per school', False)]
print(f'\nComparable districts (24,000-75,000 students, 50-125 schools): {len(band)} with PPS. Ranked among WA and OR only'
      ' (Texas function-coded L&M is a floor, about 0.4 of the title-based count); rank 1 = leanest')
wo = band[band.state.isin(['WA', 'OR'])]
for k, h, desc in cols:
    o = wo.sort_values(k, ascending=not desc).reset_index(drop=True)
    r = o.index[o.leaid == PPS_LEAID][0] + 1
    print(f'  {h}: PPS {pps[k]:,.1f}, {r} of {len(o)}; WA/OR median {wo[k].median():,.1f}; '
          f'Texas median (floor) {band[band.state == "TX"][k].median():,.1f}')
x = D[D.state.isin(['WA', 'OR']) & (D.enrollment > 15000)].sort_values('enrollment', ascending=False)
print('\nWA and OR districts over 15,000 students:')
for _, r in x.iterrows():
    print(f'  {r.state} {r.district[:28]:28} enr {r.enrollment:6.0f} sch {r.schools:3.0f} | L&M ${r.lm_salaries / 1e6:5.1f}M '
          f'(${r.lm_salaries_ex2190 / 1e6:5.1f}M w/o 2190) / ${r.avg_lm_salary / 1e3:4.0f}k = {r.implied_lm_fte:4.0f} '
          f'({r.implied_lm_fte_ex2190:4.0f}) FTE | {r.students_per_lm:4.0f} ({r.enrollment / r.implied_lm_fte_ex2190:4.0f}) per L&M | '
          f'{r.lm_per_school:4.2f}/school | ${r.lm_salary_per_student:4.0f}/student | staff files {r.staff_lm_fte if pd.notna(r.staff_lm_fte) else "-"}')
print()
for _, r in band.sort_values('students_per_lm', ascending=False).iterrows():
    sf = f'{r.staff_lm_fte:5.0f}' if pd.notna(r.staff_lm_fte) else (f'{r.title_lm_low:4.0f}-{r.title_lm_high:<4.0f}' if pd.notna(r.title_lm_high) else '    -')
    print(f'  {r.state} {r.district[:28]:28} enr {r.enrollment:6.0f} sch {r.schools:3.0f} | L&M sal ${r.lm_salaries / 1e6:5.1f}M '
          f'/ ${r.avg_lm_salary / 1e3:4.0f}k = {r.implied_lm_fte:4.0f} FTE (staff files {sf}) | {r.students_per_lm:4.0f} per L&M, '
          f'{r.lm_per_school:4.2f}/school, ${r.lm_salary_per_student:5.0f}/student | {r.salary_source}')
