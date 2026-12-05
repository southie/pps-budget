"""School-level vs district spending: NCES's School-Level Finance Survey (SLFS) summed to each district, against the
district's own totals in the Census Bureau's Annual Survey of School System Finances (F-33), so central (non-school)
salaries = district total - the sum of its schools, on one basis for every state that reports SLFS.

Source: NCES CCD SLFS data files, https://nces.ed.gov/ccd/files.asp (Fiscal, School level). Published: FY2022 (school
year 2021-22) and FY2023 (2022-23), provisional version 1a; documentation NCES 2025-047rev and 2026-003 (saved beside
the data in data/raw/school_finance/). The Urban Institute's Education Data Portal has no SLFS endpoint (only CRDC's
school finance, last 2017). Edunomics Lab's NERD$ (ESSA per-pupil spending by school) is available only on request:
see docs/finance-browser-recipe.md.

Choices:
- Dollars (SLFS reports whole dollars rounded to thousands; the F-33 file here is in thousands and is converted).
- Amounts "without exclusions" (all federal, state and local funds: the S items, not SE), the F-33's basis.
- Schools = every SLFS record of the district except "DISTRICTWIDE" records (8th character of NCESSCH = 'D'), which hold
  district-level residuals some states report separately; those count as central here. Charter schools that CCD places
  under the district are summed apart (charter_*), and added to the schools only where the district pays them
  (charters_in_district = their instruction salaries bring SLFS's closer to the F-33's: Milwaukee's instrumentality
  charters, for example); F-33 salaries don't include salaries an independent charter pays itself.
- school_salaries_total = salaries in the nine functions SLFS splits salaries for (instruction Z33, student support V11,
  instructional staff support V13, general administration V15, school administration V17, operations and maintenance
  V21, transportation V23, business/central/other V37, food V29). SLFS's lump sums (districtwide current expenditures
  CE4, schoolwide ESSA programs CE5, other current V65, enterprise V60) have no salary split; they are kept as
  school_lump_sums. A state that reports mostly lump sums shows a low school_salary_detail_share and an inflated
  central share: use central_salary_share only where school_salary_detail_share is high (over about 0.85).
- school_salaries_admin = school administration (V17); teachers = Z39; aides = Z40; support = student support and
  instructional staff support (V11 + V13); operations = operations and maintenance, transportation and food (V21 + V23
  + V29); district_functions = general administration and business/central/other salaries the state allocated down to
  schools (V15 + V37).
- central_salaries = F-33 total salaries (Z32) - school_salaries_total. central_salary_share = central / district.
  This is every salary not reported at a school, central office or not: in states such as Oregon and Washington,
  itinerant and special education teachers, custodians and drivers sit in the DISTRICTWIDE record (PPS: $81M of
  instruction salaries in FY2023), so the share runs 30-45%. central_salary_share_unallocated adds back the district
  functions allocated to schools (V15 + V37), for states that prorate central costs down to schools.
- unallocated_salaries_<function> = F-33 salaries in the function - SLFS school salaries in it. central_admin_salaries
  = the unallocated salaries of instructional staff support, general administration, school administration and
  business/central/other, the functions nearest ERS's Leadership & Management; central_admin_salary_share = that /
  F-33 total salaries. Negative where SLFS's schools exceed the F-33 (Texas, by up to 2%: fiscal year and coding
  differences).
- central_kept_apart = share of the F-33's general administration and business/central/other salaries that SLFS does
  not place in schools. Near 1 the state keeps central costs out of school records (Oregon, Washington, Ohio,
  Oklahoma) and the central shares mean what they say; near 0 it prorates them to schools (Texas, Massachusetts,
  Wisconsin from FY2023) and district - schools is close to zero by construction.
- school_nonpersonnel = current spending by function less its salaries and benefits (the nine functions plus enterprise
  less its benefits); lump sums are not split and are not counted in it.
- Missing (-1), not applicable (-2) and suppressed (-3) are blank. schools_reported counts schools with current
  spending above zero; districts with none are dropped.

    python -I tools/fetch_school_level_finance.py [--years 2022,2023] [--refresh]
writes data/derived/school_finance/slfs.csv (district x fiscal year) and prints PPS and peers.
"""
import argparse, io, json, os, sys, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
from common import RAW, DERIVED, PPS_LEAID, get

ZIP = 'https://nces.ed.gov/ccd/data/zip/slfs{yy}_1a_txt.zip'
CATALOG = 'https://nces.ed.gov/ccd/datatables/api/File/1/7/0/0/0/0'  # NCES files page: fiscal, school level
DIR = os.path.join(RAW, 'school_finance')
SAL = {'Z33S': 'instruction', 'V11S': 'student_support', 'V13S': 'instr_staff_support', 'V15S': 'general_admin',
       'V17S': 'school_admin', 'V21S': 'operations_maintenance', 'V23S': 'transportation', 'V37S': 'business_central',
       'V29S': 'food'}
BEN = ['V10S', 'V12S', 'V14S', 'V16S', 'V18S', 'V22S', 'V24S', 'V38S', 'V30S']
TOT = ['E13S', 'E17S', 'E07S', 'E08S', 'E09S', 'V40S', 'V45S', 'V90S', 'E11S']  # function totals, same order as SAL/BEN
LUMP = ['CE4S', 'CE5S', 'V65S']
ADMIN = ['instr_staff_support', 'general_admin', 'school_admin', 'business_central']
F33SAL = {'instruction': 'sal_instruction', 'student_support': 'sal_pupil_support',
          'instr_staff_support': 'sal_instr_staff_support', 'general_admin': 'sal_general_admin',
          'school_admin': 'sal_school_admin', 'operations_maintenance': 'sal_operations_maintenance',
          'transportation': 'sal_transportation', 'business_central': 'sal_business_central_other', 'food': 'sal_food'}
NUM = list(SAL) + BEN + TOT + LUMP + ['V60S', 'V32S', 'Z39S', 'Z40S', 'TCURELSCS', 'MEMBER']
PEERS = [('4110040', 'Portland OR'), ('0802490', 'Boulder Valley CO'), ('0803360', 'Denver CO'),
         ('3904378', 'Cleveland OH'), ('3904380', 'Columbus OH'), ('3904375', 'Cincinnati OH'), ('2601103', 'Detroit MI'),
         ('4832940', 'North East ISD TX'), ('4819650', 'Fort Bend ISD TX'), ('4808940', 'Austin ISD TX'),
         ('0607440', 'Capistrano CA'), ('5307710', 'Seattle WA'), ('5308250', 'Spokane WA'), ('5308700', 'Tacoma WA'),
         ('4030240', 'Tulsa OK'), ('4022770', 'Oklahoma City OK'), ('2502790', 'Boston MA'), ('5509600', 'Milwaukee WI'),
         ('2400090', 'Baltimore City MD'), ('2400330', 'Frederick MD'), ('2400420', 'Howard MD'),
         ('2400390', 'Harford MD'), ('2012990', 'Wichita KS'), ('2010140', 'Olathe KS')]

ap = argparse.ArgumentParser()
ap.add_argument('--years', default='')
ap.add_argument('--refresh', action='store_true')
a = ap.parse_args()
years = [int(y) for y in a.years.split(',') if y]
if not years:  # every SLFS year the NCES files catalog lists
    cat = json.loads(get(CATALOG, os.path.join(DIR, 'nces_files_fiscal_school.json'), a.refresh))
    s = json.dumps(cat)
    years = sorted({2000 + int(s[i + 4:i + 6]) for i in range(len(s)) if s.startswith('slfs', i) and s[i + 4:i + 6].isdigit()})
print('SLFS fiscal years:', years)


def load(y):
    yy = f'{y % 100:02d}'
    z = get(ZIP.format(yy=yy), os.path.join(DIR, f'slfs{yy}_1a_txt.zip'), a.refresh)
    with zipfile.ZipFile(io.BytesIO(z)) as zf:
        name = [n for n in zf.namelist() if n.lower().endswith('.txt')][0]
        d = pd.read_csv(zf.open(name), sep='\t', dtype=str, encoding='latin-1', keep_default_na=False)
    for c in NUM:
        d[c] = pd.to_numeric(d[c], errors='coerce')
        d.loc[d[c] < 0, c] = np.nan  # -1 missing, -2 not applicable, -3 suppressed
    d['districtwide'] = (d.NCESSCH.str[7] == 'D') | (d.SCH_NAME.str.upper().str.strip() == 'DISTRICTWIDE')
    d['charter'] = d.CHARTER_TEXT.str.strip().str.lower() == 'yes'
    return d


def f33(y):
    """Census F-33 district totals (dollars): from data/derived/census_finance_<FY>.csv (tools/fetch_census_finance.py)."""
    p = os.path.join(DERIVED, f'census_finance_{y}.csv')
    if not os.path.exists(p):
        sys.exit(f'{p} missing: run python -I tools/fetch_census_finance.py --years {y}')
    c = pd.read_csv(p, dtype={'leaid': str})
    F = pd.DataFrame({'leaid': c.leaid, 'fall_membership': c.fall_membership,
                      'district_salaries_total': c.sal_total * 1000, 'district_benefits_total': c.ben_total * 1000,
                      'district_current_total': c.exp_current * 1000})
    for fn, col in F33SAL.items():
        F[f'district_salaries_{fn}'] = c[col] * 1000
    return F


def sums(d):
    """Per-district sums of one set of SLFS records."""
    s = lambda c: d.groupby('LEAID')[c].sum(min_count=1)
    sal = d[list(SAL)].sum(axis=1, min_count=1)
    nonpers = sum((d[t] - d[sa].fillna(0) - d[b].fillna(0)) for t, sa, b in zip(TOT, SAL, BEN))
    nonpers = nonpers.add(d.V60S - d.V32S.fillna(0), fill_value=0)
    d = d.assign(_sal=sal, _ben=d[BEN].sum(axis=1, min_count=1), _np=nonpers, _lump=d[LUMP].sum(axis=1, min_count=1),
                 _rep=(d.TCURELSCS > 0).astype(int), _mem=d.MEMBER.where(d.TCURELSCS > 0))
    g = d.groupby('LEAID')
    return pd.DataFrame({
        'schools_in_file': g.size(), 'schools_reported': g._rep.sum(), 'enrollment_schools': g._mem.sum(min_count=1),
        'school_current_total': s('TCURELSCS'), 'school_salaries_total': g._sal.sum(min_count=1),
        'school_salaries_teachers': s('Z39S'), 'school_salaries_aides': s('Z40S'), 'school_salaries_admin': s('V17S'),
        'school_salaries_support': g.V11S.sum(min_count=1).add(g.V13S.sum(min_count=1), fill_value=0),
        'school_salaries_operations': g.V21S.sum(min_count=1).add(g.V23S.sum(min_count=1), fill_value=0).add(g.V29S.sum(min_count=1), fill_value=0),
        'school_salaries_district_functions': g.V15S.sum(min_count=1).add(g.V37S.sum(min_count=1), fill_value=0),
        **{f'school_salaries_{fn}': s(k) for k, fn in SAL.items()},
        'school_benefits_total': g._ben.sum(min_count=1), 'school_nonpersonnel': g._np.sum(min_count=1),
        'school_lump_sums': g._lump.sum(min_count=1)})


out = []
for y in years:
    d = load(y)
    print(f'FY{y}: {len(d):,} SLFS records, {d.districtwide.sum():,} districtwide records, {d.charter.sum():,} charter schools')
    S = sums(d[~d.districtwide & ~d.charter])
    W = d[d.districtwide].groupby('LEAID').TCURELSCS.sum(min_count=1).rename('districtwide_records_current')
    Wsal = d[d.districtwide][list(SAL)].sum(axis=1, min_count=1).groupby(d.LEAID).sum(min_count=1).rename('districtwide_records_salaries')
    Cs = sums(d[~d.districtwide & d.charter])
    C = Cs[['schools_reported', 'school_current_total', 'school_salaries_total']].copy()
    C.columns = ['charter_schools_reported', 'charter_current_total', 'charter_salaries_total']
    F = f33(y).set_index('leaid')
    # charters the district pays: adding their instruction salaries brings SLFS closer to the F-33's
    fi = F.district_salaries_instruction.reindex(S.index)
    si = S.school_salaries_instruction.fillna(0)
    ci = Cs.school_salaries_instruction.reindex(S.index).fillna(0)
    inc = (ci > 0) & ((fi - si - ci).abs() < (fi - si).abs())
    add = Cs.reindex(S.index)[inc]
    S.loc[add.index] = S.loc[add.index].add(add, fill_value=0)
    meta = d.groupby('LEAID').agg(state=('STABBR', 'first'), district=('LEA_NAME', 'first'))
    T = meta.join([S, W, Wsal, C, inc.rename('charters_in_district')]).reset_index().rename(columns={'LEAID': 'leaid'})
    T = T[(T.schools_reported > 0)].copy()
    T['charters_in_district'] = T.charters_in_district.eq(True)
    T.insert(3, 'fiscal_year', y)
    T = T.merge(F.reset_index(), on='leaid', how='left')
    for k, fn in SAL.items():
        T[f'unallocated_salaries_{fn}'] = T[f'district_salaries_{fn}'] - T[f'school_salaries_{fn}']
    T['central_admin_salaries'] = T[[f'unallocated_salaries_{fn}' for fn in ADMIN]].sum(axis=1, min_count=4)
    T['central_admin_salary_share'] = T.central_admin_salaries / T.district_salaries_total
    T['central_kept_apart'] = (T.unallocated_salaries_general_admin + T.unallocated_salaries_business_central) / (
        T.district_salaries_general_admin + T.district_salaries_business_central)
    T['school_salary_detail_share'] = T.school_salaries_total / (T.school_current_total - T.school_benefits_total.fillna(0) - T.school_nonpersonnel.fillna(0))
    T['central_salaries'] = T.district_salaries_total - T.school_salaries_total
    T['central_salary_share'] = T.central_salaries / T.district_salaries_total
    T['central_salary_share_unallocated'] = (T.central_salaries + T.school_salaries_district_functions.fillna(0)) / T.district_salaries_total
    T['central_current'] = T.district_current_total - T.school_current_total
    T['central_current_share'] = T.central_current / T.district_current_total
    for c, b in [('school_current', 'school_current_total'), ('school_salaries', 'school_salaries_total'),
                 ('school_nonpersonnel', 'school_nonpersonnel')]:
        T[f'{c}_per_pupil'] = T[b] / T.enrollment_schools
    T['district_current_per_pupil'] = T.district_current_total / T.fall_membership
    out.append(T)
    st = T.groupby('state').agg(districts=('leaid', 'size'), schools=('schools_reported', 'sum'),
                                sal=('school_salaries_total', 'sum'), cur=('school_current_total', 'sum'),
                                lump=('school_lump_sums', 'sum'), dsal=('district_salaries_total', 'sum'))
    st['salaries_of_district'] = st.sal / st.dsal
    st['lump_share'] = st.lump / st.cur
    allst = sorted(d.STABBR.unique())
    none = [s for s in allst if s not in st.index]
    print(f'  {len(T):,} districts with school spending in {len(st)} states; no school spending reported: {", ".join(none) or "none"}')
    print('  states where school salaries are under 60% of F-33 salaries or lump sums are over 25% of school spending '
          '(salary detail missing or partial):')
    bad = st[(st.salaries_of_district < 0.6) | (st.lump_share > 0.25) | st.sal.isna()]
    print('   ', ', '.join(f'{s} ({r.salaries_of_district:.0%} / {r.lump_share:.0%})' for s, r in bad.iterrows()))

R = pd.concat(out, ignore_index=True)
cols = ['leaid', 'state', 'district', 'fiscal_year', 'schools_in_file', 'schools_reported', 'enrollment_schools',
        'fall_membership', 'school_current_total', 'school_salaries_total', 'school_salaries_teachers',
        'school_salaries_aides', 'school_salaries_admin', 'school_salaries_support', 'school_salaries_operations',
        'school_salaries_district_functions', 'school_benefits_total', 'school_nonpersonnel', 'school_lump_sums',
        'school_salary_detail_share', 'districtwide_records_current', 'districtwide_records_salaries',
        'charter_schools_reported', 'charter_current_total', 'charter_salaries_total', 'charters_in_district',
        'district_salaries_total', 'district_benefits_total', 'district_current_total', 'central_salaries',
        'central_salary_share', 'central_salary_share_unallocated', 'central_admin_salaries',
        'central_admin_salary_share', 'central_kept_apart', 'central_current', 'central_current_share'] + \
        [f'school_salaries_{fn}' for fn in SAL.values()] + [f'district_salaries_{fn}' for fn in SAL.values()] + \
        [f'unallocated_salaries_{fn}' for fn in SAL.values()] + ['school_current_per_pupil',
        'school_salaries_per_pupil', 'school_nonpersonnel_per_pupil', 'district_current_per_pupil']
R = R[cols].sort_values(['fiscal_year', 'state', 'leaid'])
os.makedirs(os.path.join(DERIVED, 'school_finance'), exist_ok=True)
p = os.path.join(DERIVED, 'school_finance', 'slfs.csv')
R = R.replace([np.inf, -np.inf], np.nan)
for c in R.columns:  # whole dollars as integers; shares and per-pupil amounts rounded
    if R[c].dtype.kind == 'f':
        R[c] = R[c].round(4 if ('share' in c or c == 'central_kept_apart') else 0)
        if not ('share' in c or c == 'central_kept_apart'):
            R[c] = R[c].astype('Int64')
R.to_csv(p, index=False, lineterminator='\n')
print(len(R), 'rows ->', p)

ok = R[(R.school_salary_detail_share > 0.85) & (R.district_salaries_total > 1e8) & (R.central_kept_apart > 0.8)]
print(f'{len(ok)} district-years with F-33 salaries over $100M, salary detail over 85% and central kept apart over 80%: median central salary share by year',
      ok.groupby('fiscal_year').central_salary_share.median().round(3).to_dict(), '; central admin share',
      ok.groupby('fiscal_year').central_admin_salary_share.median().round(3).to_dict())
print('\nPPS and peers (dollars in millions; detail = school salaries / school spending not in lump sums or nonpersonnel):')
P = R[R.leaid.isin([k for k, _ in PEERS])].copy()
P['name'] = P.leaid.map(dict(PEERS))
P = P.set_index('name').loc[[n for _, n in PEERS if n in set(P.name)]]
print(f'{"district":20} {"FY":>4} {"schools":>7} {"sch sal":>8} {"dist sal":>8} {"central":>7} {"unalloc":>7} {"c.admin":>7} {"apart":>5} {"detail":>6} {"lump":>6}')
for n, r in P.iterrows():
    print(f'{n:20} {r.fiscal_year:>4} {r.schools_reported:>7.0f} {r.school_salaries_total / 1e6:>8.1f} '
          f'{r.district_salaries_total / 1e6:>8.1f} {r.central_salary_share:>7.1%} {r.central_salary_share_unallocated:>7.1%} '
          f'{r.central_admin_salary_share:>7.1%} {r.central_kept_apart:>5.2f} {r.school_salary_detail_share:>6.2f} '
          f'{np.nan_to_num(r.school_lump_sums) / r.school_current_total:>6.1%}')
missing = [n for _, n in PEERS if n not in set(P.index)]
print('no SLFS school spending:', ', '.join(missing) or 'none')
