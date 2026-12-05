"""Shared output contract and checks for the state finance fetchers (tools/fetch_state_finance_<st>.py).

Each fetcher writes data/derived/state_finance/<ST>.csv with FIN_COLS and data/ers/function_crosswalk_<ST>.csv with
XW_COLS, then calls summarize() to print the priority districts' Leadership & Management (L&M) dollars and the implied
L&M cost per FTE against data/derived/ers_style_staffing.csv (or lm_by_position.csv for states without a building
split).

Row conventions (data/derived/state_finance/<ST>.csv):
  fiscal_year            spring year: 2025 = school year 2024-25 (July 2024 - June 2025)
  basis                  'actual' (year-end) or 'budget'
  fund_scope             what the dollars cover, e.g. 'general fund'
  function_code/_name    the state's function (activity) code; a few states' codes are prefixed scopes (see the
                         fetcher's docstring)
  object_group           salaries | benefits | purchased_services | supplies | other | total. Every function has a
                         'total' row; where the state gives an object split, the other groups are given too and sum
                         to the total. Never add 'total' rows to the other groups. Memo rows (MI 'BEN-*', OH
                         'OBJ-ALL') have no 'total' row and are already inside other functions' totals.
  program_or_location    school | central | all (all = the state doesn't split by location)
  amount                 dollars
"""
import json, os, sys
import pandas as pd
from common import ROOT, DERIVED, ccd_districts

FIN_COLS = ['state', 'fiscal_year', 'basis', 'leaid', 'state_dist_code', 'district', 'fund_scope', 'function_code',
            'function_name', 'object_group', 'program_or_location', 'amount']
XW_COLS = ['state', 'function_code', 'function_name', 'ers_category', 'note']
OBJ = {'salaries', 'benefits', 'purchased_services', 'supplies', 'other', 'total'}
CATS = {'lm', 'shared_services', 'school_on_central', 'school', 'operations', 'excluded'}
LOC = {'school', 'central', 'all'}
PRIORITY = {'WA': ['5307710', '5308250', '5308700'],          # Seattle, Spokane, Tacoma
            'OH': ['3904378', '3904380', '3904375'],          # Cleveland, Columbus, Cincinnati
            'MA': ['2502790'],                                # Boston
            'MI': ['2601103']}                                # Detroit


def leaid_map(st):
    """{state district code: (leaid, CCD name)} from CCD's latest directory (state_leaid without the 'XX-' prefix)."""
    C = ccd_districts(st)
    return {s: (l, n) for s, l, n in zip(C.state_leaid, C.leaid, C.lea_name)}


def write_outputs(F, X, st):
    """Check the contract, then write the finance table and the function crosswalk."""
    miss = [c for c in FIN_COLS if c not in F.columns]
    assert not miss, f'missing columns {miss}'
    F = F[FIN_COLS].copy()
    assert set(F.object_group) <= OBJ, set(F.object_group) - OBJ
    assert set(F.program_or_location) <= LOC, set(F.program_or_location) - LOC
    assert set(F.basis) <= {'actual', 'budget'}
    X = X[XW_COLS].drop_duplicates('function_code').sort_values('function_code')
    assert set(X.ers_category) <= CATS, set(X.ers_category) - CATS
    nox = set(F.function_code) - set(X.function_code)
    assert not nox, f'functions without a crosswalk row: {sorted(nox)[:20]}'
    # where object groups are given, they must add up to the total
    k = ['fiscal_year', 'basis', 'state_dist_code', 'fund_scope', 'function_code', 'program_or_location']
    tot = F[F.object_group == 'total'].groupby(k).amount.sum()
    parts = F[F.object_group.isin(['salaries', 'benefits', 'purchased_services', 'supplies', 'other'])]
    full = parts.groupby(k).object_group.nunique()
    full = full[full >= 4].index  # complete object splits only (MI gives salaries alone)
    if len(full):
        s = parts.groupby(k).amount.sum().loc[full]
        bad = (s - tot.reindex(full)).abs() > 1
        assert not bad.any(), f'object groups do not sum to total: {bad[bad].index[:5].tolist()}'
    F['amount'] = F.amount.round(2)
    out = os.path.join(DERIVED, 'state_finance', f'{st}.csv')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    F.sort_values(['fiscal_year', 'basis', 'state_dist_code', 'fund_scope', 'function_code', 'program_or_location',
                   'object_group']).to_csv(out, index=False, lineterminator='\n')
    xw = os.path.join(ROOT, 'data', 'ers', f'function_crosswalk_{st}.csv')
    X.to_csv(xw, index=False, lineterminator='\n')
    n = F.groupby('state_dist_code').leaid.first()
    yrs = ', '.join(f'{b} FY{y}' for y, b in F[['fiscal_year', 'basis']].drop_duplicates().itertuples(index=False))
    print(f'{st}: {len(F):,} rows, {len(n)} districts ({n.notna().sum()} matched to NCES), {yrs} -> {out}')
    if n.isna().any():
        print('  unmatched:', ', '.join(n[n.isna()].index[:15]))
    print(f'  {len(X)} functions -> {xw}')
    return F


def _lm_fte(st, leaid, fy):
    """(L&M FTE, school_year, source) for a district: ers_style_staffing.csv nearest year, else lm_by_position.csv."""
    p = os.path.join(DERIVED, 'ers_style_staffing.csv')
    if os.path.exists(p):
        E = pd.read_csv(p, dtype={'leaid': str})
        e = E[(E.state == st) & (E.leaid == leaid)]
        if len(e):
            r = e.iloc[(e.school_year - fy).abs().argsort().iloc[0]]
            return r.lm, int(r.school_year), 'ers_style_staffing'
    p = os.path.join(DERIVED, 'lm_by_position.csv')
    if os.path.exists(p):
        L = pd.read_csv(p, dtype={'leaid': str})
        l = L[(L.state == st) & (L.leaid == leaid)]
        if len(l):
            return (l.lm_low.iloc[0], l.lm_high.iloc[0]), None, 'lm_by_position (low-high)'
    return None, None, None


def summarize(F, X, st, lm_high=(), extra=None, leaids=None):
    """Print, for the priority districts and each year/basis (all fund scopes in the file together): L&M dollars (total, salaries) per student and as a
    share of spending on lm + shared_services + school_on_central + school (operations and excluded left out); and
    L&M salaries / L&M FTE. lm_high: function codes added for an upper bound (mixed functions).
    extra(fy_rows, leaid) may print state-specific checks."""
    cat = dict(zip(X.function_code, X.ers_category))
    F = F.assign(cat=F.function_code.map(cat))
    C = ccd_districts(st).set_index('leaid')
    out = []
    for lea in leaids or PRIORITY[st]:
        d = F[F.leaid == lea]
        if not len(d):
            print(f'  {lea}: not in the file'); continue
        name = d.district.iloc[0]
        enr = C.ccd_enrollment.get(lea)
        for (fy, basis), g in d.groupby(['fiscal_year', 'basis']):
            scope = ' + '.join(sorted(g.fund_scope.unique()))
            t = g[g.object_group == 'total']
            s = g[g.object_group == 'salaries']
            if not len(s[s.cat == 'lm']):
                s = s.iloc[0:0]  # no salaries for the L&M functions (e.g. an object split for the district as a whole only)
            office = t.program_or_location.isin(['central', 'all'])
            lm_t = t[(t.cat == 'lm') & office].amount.sum()
            lm_s = s[(s.cat == 'lm') & s.program_or_location.isin(['central', 'all'])].amount.sum()
            hi_t = lm_t + t[t.function_code.isin(lm_high) & office].amount.sum()
            hi_s = lm_s + s[s.function_code.isin(lm_high) & s.program_or_location.isin(['central', 'all'])].amount.sum()
            base = t[t.cat.isin(['lm', 'shared_services', 'school_on_central', 'school'])].amount.sum()
            fte, fte_y, src = _lm_fte(st, lea, fy)
            r = dict(state=st, district=name, fiscal_year=fy, basis=basis, fund_scope=scope, enrollment=enr,
                     lm_total=lm_t, lm_salaries=lm_s if len(s) else None, lm_share=lm_t / base if base else None,
                     lm_high_total=hi_t if lm_high else None, lm_high_share=hi_t / base if (lm_high and base) else None,
                     base=base)
            msg = (f'  {name[:34]:34} FY{fy} {basis:6} [{scope}]: L&M ${lm_t / 1e6:,.1f}M'
                   + (f' (salaries ${lm_s / 1e6:,.1f}M)' if len(s) else ' (no object split)')
                   + (f', ${lm_t / enr:,.0f}/student' if enr else '')
                   + (f', {lm_t / base:.1%} of non-operations spending ${base / 1e6:,.0f}M' if base else ''))
            if lm_high:
                msg += f'; with {"/".join(lm_high)}: ${hi_t / 1e6:,.1f}M, {hi_t / base:.1%}' if base else ''
            print(msg)
            if fte is not None:
                if isinstance(fte, tuple):
                    lo, hi = fte
                    num, what = (lm_s, 'salaries') if len(s) else (lm_t, 'total L&M dollars')
                    print(f'      L&M FTE {lo:,.0f}-{hi:,.0f} ({src}): {what} per FTE ${num / hi:,.0f}-${num / lo:,.0f}'
                          + _flag(num / ((lo + hi) / 2), what))
                    r.update(lm_fte=(lo + hi) / 2)
                else:
                    num, what = (lm_s, 'salaries') if len(s) else (lm_t, 'total L&M dollars')
                    v = num / fte if fte else float('nan')
                    print(f'      L&M FTE {fte:,.1f} ({src} {fte_y}): {what} per L&M FTE ${v:,.0f}' + _flag(v, what)
                          + (f'; with {"/".join(lm_high)} ${(hi_s if len(s) else hi_t) / fte:,.0f}' if lm_high and fte else ''))
                    r.update(lm_fte=fte, lm_fte_year=fte_y)
            if extra:
                extra(g, lea)
            out.append(r)
    return pd.DataFrame(out)


def _flag(v, what):
    """Plausibility of L&M dollars per FTE: salaries of central staff (clerks to superintendents) average roughly
    $70k-$140k; total dollars (with benefits and contracts) up to about $250k."""
    lo, hi = (60000, 150000) if what == 'salaries' else (80000, 250000)
    if v != v: return ''
    return '' if lo <= v <= hi else f'  << {"HIGH" if v > hi else "LOW"}: implausible as an average (expected about ${lo // 1000}k-${hi // 1000}k)'
