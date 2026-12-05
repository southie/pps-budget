"""Shared paths and download helpers.

Every download is cached under data/raw/ (gitignored); pass --refresh to a fetch tool to download again.
Downloaded files are data, never code: nothing here imports or executes them.
"""
import json, os, sys, time, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, 'data', 'raw')
DERIVED = os.path.join(ROOT, 'data', 'derived')
DECK = os.path.join(ROOT, 'data', 'ers')
UA = 'budget-benchmarking/0.1 (public data research)'
URBAN = 'https://educationdata.urban.org/api/v1'
PPS_LEAID = '4110040'

for d in (RAW, DERIVED):
    os.makedirs(d, exist_ok=True)
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')


def get(url, dest=None, refresh=False, tries=4):
    """GET url (bytes); with dest, cache the body at that path and reuse it unless refresh."""
    if dest and os.path.exists(dest) and not refresh:
        with open(dest, 'rb') as f:
            return f.read()
    for k in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=120) as r:
                body = r.read()
            break
        except Exception as e:  # network hiccups: back off and retry
            if k == tries - 1:
                raise
            print(f'  retry {k + 1} after {e}', file=sys.stderr)
            time.sleep(2 * (k + 1))
    if dest:
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, 'wb') as f:
            f.write(body)
    return body


def urban(path, params=None, dest=None, refresh=False):
    """All results of an Urban Institute Education Data Portal endpoint (follows its paging), cached as one JSON list."""
    if dest and os.path.exists(dest) and not refresh:
        return json.load(open(dest, encoding='utf-8'))
    url = f'{URBAN}/{path.strip("/")}/' + ('?' + urllib.parse.urlencode(params) if params else '')
    out = []
    while url:
        d = json.loads(get(url))
        out += d.get('results') or []
        url = d.get('next')
    if dest:
        json.dump(out, open(dest, 'w', encoding='utf-8'))
    return out


def latest_urban_year(path_tmpl, probe, years=range(2026, 2014, -1)):
    """The latest year an Urban endpoint ({year} in path_tmpl) has data for the probe filter."""
    for y in years:
        try:
            d = json.loads(get(f'{URBAN}/{path_tmpl.format(year=y).strip("/")}/?' + urllib.parse.urlencode(probe)))
        except Exception:
            continue
        if d.get('count'):
            return y
    raise RuntimeError('no year found for ' + path_tmpl)


def wjson(obj, *parts):
    p = os.path.join(ROOT, *parts)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    return p


# ---------- state enrollment files: shared join and output contract ----------
ENROLL_COLS = ['state', 'school_year', 'state_dist_code', 'district', 'leaid', 'k12_total', 'prek', 'charter_k12',
               'k12_district_managed', 'source_url']


def ccd_districts(st):
    """CCD's latest district directory rows for one state (postal code): leaid, state_leaid (without the 'XX-' prefix),
    name and enrollment, for joining a state's district codes to NCES LEAIDs."""
    import glob, pandas as pd
    f = max(glob.glob(os.path.join(RAW, 'ccd_districts_20??.json')), key=lambda p: int(p[-9:-5]))
    D = pd.DataFrame(json.load(open(f, encoding='utf-8')))
    D = D[D.state_location == st]
    return pd.DataFrame({'leaid': D.leaid, 'state_leaid': D.state_leaid.astype(str).str.split('-', n=1).str[-1],
                         'lea_name': D.lea_name, 'ccd_enrollment': D.enrollment})


def write_state_enrollment(df, st):
    """Check a state's district enrollment table against the contract and CCD, and write
    data/derived/state_enrollment/<ST>.csv. Columns (ENROLL_COLS):
      school_year            e.g. '2025-26' (fall count)
      k12_total              K-12 students in the district's schools, charters included if the state reports them
                             under the district (transitional kindergarten counts as K)
      prek                   pre-K students in the district's schools (not counted in k12_total)
      charter_k12            K-12 students in charter schools the state reports under the district (0 if none)
      k12_district_managed   k12_total - charter_k12: ERS's "district-managed" enrollment
    Prints districts whose k12_district_managed differs from CCD's 2024-25 membership by more than 15%."""
    import pandas as pd
    miss = [c for c in ENROLL_COLS if c not in df.columns]
    assert not miss, f'missing columns {miss}'
    df = df[ENROLL_COLS].copy()
    assert (df.k12_district_managed - (df.k12_total - df.charter_k12)).abs().max() < 1, 'k12_district_managed must be k12_total - charter_k12'
    n_match = df.leaid.notna().sum()
    out = os.path.join(DERIVED, 'state_enrollment', f'{st}.csv')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    df.to_csv(out, index=False, lineterminator='\n')
    C = ccd_districts(st)
    m = df.merge(C, on='leaid', how='left')
    big = m[m.ccd_enrollment.fillna(0) > 10000].copy()
    big['ratio'] = big.k12_district_managed / big.ccd_enrollment
    print(f'{st}: {len(df)} districts ({n_match} matched to NCES), {df.school_year.iloc[0]}, '
          f'K-12 {df.k12_total.sum():,.0f}, pre-K {df.prek.sum():,.0f}, charter {df.charter_k12.sum():,.0f} -> {out}')
    odd = big[(big.ratio < 0.85) | (big.ratio > 1.15)]
    if len(odd):
        print('  districts over 10,000 students differing from CCD 2024-25 by more than 15%:')
        for _, r in odd.iterrows():
            print(f'    {r.district}: {r.k12_district_managed:,.0f} vs CCD {r.ccd_enrollment:,.0f}')
    return out
