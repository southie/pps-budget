"""Minnesota: K-12 and pre-K enrollment by district for 2025-26 (October 1, 2025 count) from MDE's Data Center
"2025-26 Enrollment" file (State/District/School/County levels; MDE Data Reports and Analytics > Student >
Enrollment > 2026, dDocName PROD098802).

STATUS: UNTESTED. Every MDE host (education.mn.gov, pub.education.mn.gov, rc.education.mn.gov) sits behind a Radware
bot check that answers scripts with a "Verifying your browser" page, and the Wayback Machine has no copy of the file.
Download it in a browser from the URL below and save it as data/raw/state_enrollment/MN/2025-26_Enrollment.xlsx;
the script then reads it. The parser finds the district-level sheet and its columns by name (it accepts grades as
columns or as a Grade column with one row per grade) and stops with the headers it found if they don't fit; check
the first run's printed totals against MDE's published statewide figure.

Minnesota's charter schools are their own districts (district type 07), never part of a traditional district's
count, so charter_k12 is 0 for districts; charter districts are kept with all their students counted as charter.
Pre-K is early childhood (EC, mostly early childhood special education) plus voluntary/school-readiness pre-K (PK).
District codes are type (2 digits) + number (4 digits), as in CCD's state_leaid (MN-030001 = Minneapolis).

    python -I tools/state_enrollment/fetch_mn.py [--refresh]
writes data/derived/state_enrollment/MN.csv
"""
import argparse, os, re, sys, warnings
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
from _helpers import finish
from common import RAW, get

YEAR = '2025-26'
URL = ('https://education.mn.gov/mdeprod/idcplg?IdcService=GET_FILE&RevisionSelectionMethod=latestReleased'
       '&Rendition=primary&dDocName=PROD098802')
LISTING = 'https://pub.education.mn.gov/MDEAnalytics/DataTopic.jsp?TOPICID=2'
ap = argparse.ArgumentParser()
ap.add_argument('--refresh', action='store_true')
a = ap.parse_args()
dest = os.path.join(RAW, 'state_enrollment', 'MN', '2025-26_Enrollment.xlsx')
if a.refresh or not os.path.exists(dest):
    try:
        b = get(URL, None, tries=2)
    except Exception as e:
        b = str(e).encode()
    if b[:2] != b'PK':  # an xlsx is a zip; anything else is the bot-check page or an error
        sys.exit(f'MN: {URL} did not return the workbook (MDE answers scripts with a Radware browser check).\n'
                 f'Download "2025-26 Enrollment" (State/District/School/County) in a browser from {LISTING}\n'
                 f'(category Enrollment, year 2026) and save it as {dest}, then rerun.')
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    open(dest, 'wb').write(b)

warnings.filterwarnings('ignore', module='openpyxl')
norm = lambda s: re.sub(r'[^a-z0-9]+', ' ', str(s).lower()).strip()
GRADE_KEYS = {'K': ['kindergarten', 'kg', 'k'], **{str(g): [f'grade {g}', f'grade {g:02d}', f'gr {g}', f'{g:02d}', str(g)] for g in range(1, 13)},
              'EC': ['early childhood', 'ec'], 'PK': ['prekindergarten', 'pre kindergarten', 'pk', 'pre k']}


def find_header(raw):
    for i in range(min(30, len(raw))):
        cells = [norm(c) for c in raw.iloc[i].tolist()]
        if any('district number' in c or c == 'district' or 'district id' in c for c in cells) and any('type' in c for c in cells):
            return i
    return None


def district_frame():
    seen = []
    for name, raw in pd.read_excel(dest, sheet_name=None, header=None, dtype=str).items():
        h = find_header(raw)
        if h is None:
            seen.append((name, raw.head(3).values.tolist()))
            continue
        d = raw.iloc[h + 1:].copy()
        d.columns = [norm(c) for c in raw.iloc[h]]
        seen.append((name, list(d.columns)))
        school = [c for c in d.columns if c.startswith('school number') or c in ('school id', 'school')]
        if 'district' not in norm(name) and school:
            continue
        if school:  # a combined sheet: keep district-level rows (school number 000 or blank)
            sc = d[school[0]].fillna('').str.strip()
            d = d[sc.isin(['', '0', '00', '000', 'nan'])]
        return name, d
    sys.exit('MN: no district-level sheet recognized; sheets and headers found:\n' + '\n'.join(f'  {n}: {h}' for n, h in seen))


name, d = district_frame()
cols = list(d.columns)
col = lambda *keys: next((c for c in cols for k in keys if c == k), None) or next((c for c in cols for k in keys if c.startswith(k)), None)
c_num, c_type, c_name = col('district number', 'district id'), col('district type'), col('district name')
assert c_num and c_type and c_name, f'MN: district number/type/name columns not found in {name}: {cols}'
grade_col = next((c for c in cols if c in ('grade', 'grade level', 'grade code')), None)
num = lambda s: pd.to_numeric(s.astype(str).str.replace(',', '').str.strip(), errors='coerce').fillna(0)
d['code'] = d[c_type].astype(str).str.strip().str.zfill(2) + d[c_num].astype(str).str.strip().str.zfill(4)
d = d[d[c_num].notna() & d.code.str.fullmatch(r'\d{6}')]
if grade_col:  # long: one row per grade
    tot = col('total enrollment', 'total students', 'k 12 enrollment', 'enrollment', 'total')
    assert tot, f'MN: no total column in {name}: {cols}'
    g = d[grade_col].astype(str).str.strip().str.upper().str.replace(r'^GRADE\s*', '', regex=True).str.lstrip('0')
    g = g.replace({'KG': 'K', 'KINDERGARTEN': 'K', 'EARLY CHILDHOOD': 'EC', 'PREKINDERGARTEN': 'PK', 'PRE-K': 'PK'})
    d['n'] = num(d[tot])
    piv = d.assign(g=g).pivot_table(index='code', columns='g', values='n', aggfunc='sum', fill_value=0)
    print('MN grade values:', sorted(piv.columns))
    k12 = piv[[c for c in ['K'] + [str(i) for i in range(1, 13)] if c in piv.columns]].sum(axis=1)
    prek = piv[[c for c in ['EC', 'PK'] if c in piv.columns]].sum(axis=1)
else:  # wide: a column per grade
    found = {}
    for g, keys in GRADE_KEYS.items():
        c = next((c for c in cols for k in keys if c == k or c == k + ' enrollment' or c.endswith(' ' + k) and 'grade' in c), None)
        if c:
            found[g] = c
    miss = [g for g in ['K'] + [str(i) for i in range(1, 13)] if g not in found]
    assert not miss, f'MN: grade columns {miss} not found in {name}: {cols}'
    print('MN grade columns:', found)
    agg = d.groupby('code')[[found[g] for g in found]].agg(lambda s: num(s).sum())
    k12 = agg[[found[g] for g in ['K'] + [str(i) for i in range(1, 13)]]].sum(axis=1)
    prek = agg[[found[g] for g in ('EC', 'PK') if g in found]].sum(axis=1) if any(g in found for g in ('EC', 'PK')) else 0 * k12

assert k12.sum() > 0, f'MN: no K-12 students read from {name}: {cols}'
names = d.groupby('code')[c_name].first()
out = pd.DataFrame({'state': 'MN', 'school_year': YEAR, 'state_dist_code': k12.index, 'district': names.reindex(k12.index).values,
                    'k12_total': k12.values, 'prek': pd.Series(prek).reindex(k12.index).fillna(0).values, 'charter_k12': 0, 'source_url': URL})
out = out[out.state_dist_code.str[:2] != '00']  # a state total row, if any
out['k12_district_managed'] = out.k12_total
charter = out.state_dist_code.str[:2] == '07'
out.loc[charter, 'charter_k12'] = out.loc[charter, 'k12_total']
print(f'MN {YEAR} from sheet {name!r}: K-12 {out.k12_total.sum():,.0f}, pre-K {out.prek.sum():,.0f}, charter (type 07) {out[charter].k12_total.sum():,.0f}')
finish(out, 'MN', lambda c: str(c).zfill(6))
