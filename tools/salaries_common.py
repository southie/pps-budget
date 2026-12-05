"""Shared output contract for average salaries by position group (data/derived/state_salaries/<ST>.csv).

Purpose: convert spending by function (dollars) to FTE: salary dollars in a function / the average salary of the staff
in that function. Every source is written in one long format (SAL_COLS):

  state, school_year       spring year (2026 = 2025-26)
  leaid, state_dist_code, district
                           blank leaid and district = a statewide row
  location                 office (district office / central), school, or all (the source doesn't split them)
  job_class                the state's position, spelled as in data/derived/state_staff/<ST>.csv where that exists,
                           so data/ers/position_crosswalk_<ST>.csv maps it to office_category and position_type
  salary_group             one of SALARY_GROUPS (from the crosswalk where there is one, by rule otherwise)
  fte                      FTE behind the average (headcount where the source gives only that: see the source note)
  avg_salary               FTE-weighted average annual salary (salary dollars / FTE)
  salary_basis             base (contract or base pay), total (base plus supplemental, extra-duty and other pay) or
                           contract (a salary schedule figure)
  benefits_avg             average benefits per FTE where the source gives them (else blank)
  source                   publisher and file

Statewide rows are added here by job_class (FTE-weighted over the districts) unless the source gives its own.
Only aggregates are written: person-level files stay in data/raw/ (gitignored).
"""
import os
import pandas as pd
from common import ROOT, DERIVED

SAL_COLS = ['state', 'school_year', 'leaid', 'state_dist_code', 'district', 'location', 'job_class', 'salary_group',
            'fte', 'avg_salary', 'salary_basis', 'benefits_avg', 'source']
SALARY_GROUPS = ['lm_exec', 'lm_coord_manager', 'lm_individual_contributor', 'lm_clerical', 'shared_services',
                 'school_admin', 'teacher', 'school_support', 'other']
LM_TYPE = {'exec_director': 'lm_exec', 'coordinator_manager': 'lm_coord_manager',
           'individual_contributor': 'lm_individual_contributor', 'sec_clerk': 'lm_clerical'}
OUT_DIR = os.path.join(DERIVED, 'state_salaries')


def crosswalk(st):
    """{job_class: (office_category, position_type)} from data/ers/position_crosswalk_<ST>.csv (MA: position_crosswalk.csv)."""
    f = os.path.join(ROOT, 'data', 'ers', 'position_crosswalk.csv' if st == 'MA' else f'position_crosswalk_{st}.csv')
    X = pd.read_csv(f, dtype=str).fillna('')
    X = X[X.state == st]
    return {r.job_class: (r.office_category, r.position_type) for r in X.itertuples()}


def group_from_crosswalk(xw, job_class, location, school_rule):
    """salary_group for one job_class at one location. District-office rows take the crosswalk's L&M position type or
    Shared Services; excluded classes (operations, pre-K, substitutes) are 'other' everywhere; anything else (school
    rows, and school-on-central rows at the office) goes by school_rule(job_class) -> school_admin/teacher/school_support."""
    cat, typ = xw.get(job_class, xw.get('*', ('school_on_central', '')))
    if cat == 'excluded':
        return 'other'
    if location == 'office':
        if cat == 'lm':
            return LM_TYPE.get(typ, 'lm_coord_manager')
        if cat == 'shared_services':
            return 'shared_services'
    return school_rule(job_class)


def add_statewide(df, by=('school_year', 'location', 'job_class', 'salary_group', 'salary_basis', 'source')):
    """Append statewide rows (blank leaid/district), FTE-weighted over district rows that have FTE."""
    d = df[df.fte.fillna(0) > 0].copy()
    d['sal'] = d.avg_salary * d.fte
    d['ben'] = d.benefits_avg * d.fte
    d['has_ben'] = d.benefits_avg.notna() * d.fte
    g = d.groupby(list(by), dropna=False).agg(fte=('fte', 'sum'), sal=('sal', 'sum'), ben=('ben', 'sum'), hb=('has_ben', 'sum')).reset_index()
    g['avg_salary'] = g.sal / g.fte
    g['benefits_avg'] = (g.ben / g.hb).where(g.hb > 0)
    g['state'] = df.state.iloc[0]
    for c in ('leaid', 'state_dist_code', 'district'):
        g[c] = ''
    return pd.concat([df, g[SAL_COLS]], ignore_index=True)


def write_salaries(df, st, statewide=True):
    """Check df against SAL_COLS and SALARY_GROUPS, add statewide rows, write data/derived/state_salaries/<ST>.csv."""
    miss = [c for c in SAL_COLS if c not in df.columns]
    assert not miss, f'missing columns {miss}'
    df = df[SAL_COLS].copy()
    bad = set(df.salary_group) - set(SALARY_GROUPS)
    assert not bad, f'unknown salary groups {bad}'
    assert set(df.location) <= {'office', 'school', 'all'}, set(df.location)
    assert set(df.salary_basis) <= {'base', 'total', 'contract'}, set(df.salary_basis)
    for c in ('fte', 'avg_salary', 'benefits_avg'):
        df[c] = pd.to_numeric(df[c], errors='coerce')
    df = df[df.avg_salary > 0]
    for c in ('leaid', 'state_dist_code', 'district'):
        df[c] = df[c].fillna('').astype(str).str.replace(r'\.0$', '', regex=True)
    if statewide:
        df = add_statewide(df)
    df = df.sort_values(['school_year', 'state_dist_code', 'location', 'job_class', 'salary_basis'])
    os.makedirs(OUT_DIR, exist_ok=True)
    out = os.path.join(OUT_DIR, f'{st}.csv')
    df.to_csv(out, index=False, lineterminator='\n', float_format='%.2f')
    dist = df[df.district != '']
    print(f'{st}: {len(df):,} rows, {dist.state_dist_code.nunique()} districts '
          f'({dist[dist.leaid != ""].state_dist_code.nunique()} with an NCES LEAID), years {sorted(df.school_year.unique())} -> {out}')
    return out
