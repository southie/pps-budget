"""North Carolina: K-12 membership by school district (LEA) and grade from NCDPI's Principal's Monthly Report (PMR).

2025-26 status (checked Dec 2026): NCDPI publishes 2025-26 membership only in two web applications, both behind a
Cloudflare browser challenge that refuses scripts (HTTP 403 "Just a moment..."):
  - SBS DART (https://dart.schoolbusiness.ncdpi.gov/dashboard/177: FY 2025-26 Best 1 of 2 ADM by school and grade;
    the ADM dashboard also has monthly membership), and
  - the Statistical Profile (http://apps.schools.nc.gov/ords/f?p=145:1, Part IV Monthly Student Accounting).
NCDPI stopped posting the monthly "ADM & MLD" workbooks on dpi.nc.gov after Month 1 of 2024-25 (the URL pattern
fy-<year>m<n>admmldxlsx returns 404 for 2025-26), the School Report Card data sets end at 2024-25, and the Wayback
Machine has no 2025-26 copies. So this script tries the 2025-26 source and stops with an error; with
--allow-2024-25 it instead uses the last posted workbook, Month 1 of 2024-25 (fall 2024), and labels it 2024-25.
To use 2025-26, export the DART ADM dashboard's "membership last day" by LEA and grade for Month 1 2025-26 in a
browser, save it as data/raw/state_enrollment/NC/mld_2025-26_month1.xlsx with the same columns as the 2024-25
workbook's "MLD by PSU" sheet (PSU, PSU Name, KIND, 1..13, XG, Total), and rerun.

Definitions
- MLD = membership last day of school month 1 (a headcount, about 20 school days into the year), sheet "MLD by PSU":
  one row per public school unit (PSU: the 115 LEAs, charter schools, regional and lab schools).
- k12_total = KIND (kindergarten) through grade 12, plus grade 13 (fifth year of cooperative innovative/early college
  high schools) and XG (ungraded students); North Carolina has no transitional kindergarten.
- prek: the PMR does not count pre-K (NC Pre-K is administered separately), so prek is left blank.
- Charter schools are their own PSUs in North Carolina (codes ending in a letter, e.g. 01A), never reported under a
  district, so charter_k12 = 0 and the table lists the LEAs only (3-digit numeric codes); the charters' statewide
  K-12 is printed for reference. Regional schools and lab schools (PSU codes outside the LEA range) are also left out.

    python -I tools/state_enrollment/fetch_nc.py [--allow-2024-25] [--refresh]
writes data/derived/state_enrollment/NC.csv (contract in tools/common.py write_state_enrollment)
"""
import argparse, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pandas as pd
from common import get, ccd_districts, write_state_enrollment
from se_util import raw

ST = 'NC'
DART = 'https://dart.schoolbusiness.ncdpi.gov/dashboard/177'
LOCAL_2526 = raw(ST, 'mld_2025-26_month1.xlsx')
DART_2526 = raw(ST, 'FY26 by PSU.xlsx')  # DART's export as downloaded (read_dart below)
URL_2425 = 'https://www.dpi.nc.gov/documents/fbs/resources/fy-2024-25m1admmldxlsx/download'

ap = argparse.ArgumentParser()
ap.add_argument('--allow-2024-25', action='store_true', help='fall back to Month 1 of 2024-25 when 2025-26 is unavailable')
ap.add_argument('--refresh', action='store_true')
a = ap.parse_args()


def try_2526():
    """The 2025-26 file: a browser export saved at LOCAL_2526, else whatever DART serves to a script."""
    for p in (LOCAL_2526, DART_2526):
        if os.path.exists(p):
            return p, DART + ' (browser export)'
    try:
        body = get(DART, tries=1)
    except Exception as e:
        return None, f'{DART}: {e}'
    if b'Just a moment' in body or b'challenge-platform' in body:
        return None, f'{DART}: Cloudflare browser challenge'
    return None, f'{DART}: served a page, not data (export it in a browser; see the docstring)'


path, why = try_2526()
if path:
    year, src = '2025-26', why
else:
    msg = (f'NC 2025-26 membership is not reachable by script ({why}). Export it in a browser to {LOCAL_2526} '
           f'(see the docstring), or rerun with --allow-2024-25 to use Month 1 of 2024-25 from {URL_2425}.')
    if not a.allow_2024_25:
        sys.exit('ERROR: ' + msg)
    print('WARNING:', msg, '\n  Using 2024-25 (fall 2024).')
    path = raw(ST, 'fy-2024-25m1admmld.xlsx')
    get(URL_2425, path, a.refresh)
    year, src = '2024-25', URL_2425

def read_dart(p):
    """DART's own export ("FY26 by PSU.xlsx"): a group label (LEA/IPS) on each group's first row, a 5-character code
    (the 3-character PSU code + '00'), the name, Kind. and grades 1-12, no total, no grade 13 or ungraded columns
    (both left 0, so k12 is K-12 only)."""
    d = pd.read_excel(p, header=None, dtype={1: str})
    d = d[d[1].notna() & (d[1] != 'Total')]
    out = pd.DataFrame({'PSU': d[1].str[:3], 'PSU Name': d[2], 'KIND': d[3]})
    for g in range(1, 13):
        out[str(g)] = d[3 + g].values
    out['13'] = 0
    out['XG'] = 0
    out['Total'] = out[['KIND'] + [str(g) for g in range(1, 14)] + ['XG']].sum(axis=1)
    return out


if os.path.basename(path).startswith('FY'):
    M = read_dart(path)
else:
    M = pd.read_excel(path, sheet_name='MLD by PSU', dtype={'PSU': str})
M = M[M.PSU.notna() & M['PSU Name'].notna()].copy()
M.columns = [str(c).strip() for c in M.columns]
grades = ['KIND'] + [str(g) for g in range(1, 14)] + ['XG']
assert set(grades + ['Total']) <= set(M.columns), M.columns.tolist()
M['PSU'] = M.PSU.str.strip().str.zfill(3)
M['k12'] = M[grades].sum(axis=1)
assert (M.k12 - M.Total).abs().max() == 0, 'grades do not add to Total'
lea = M[M.PSU.str.fullmatch(r'\d{3}') & (pd.to_numeric(M.PSU, errors='coerce') <= 995)]
other = M[~M.index.isin(lea.index)]
print(f'NC statewide {year} ({"DART export, K-12 by grade" if os.path.basename(path).startswith("FY") else "NCDPI month 1 MLD"}, all PSUs): K-12 {M.k12.sum():,.0f}; LEAs {lea.k12.sum():,.0f} in {len(lea)}, '
      f'charter/regional/lab PSUs {other.k12.sum():,.0f} in {len(other)}')

df = pd.DataFrame({'state': ST, 'school_year': year, 'state_dist_code': lea.PSU, 'district': lea['PSU Name'].str.strip(),
                   'k12_total': lea.k12.astype(int), 'prek': pd.NA, 'charter_k12': 0})
df['k12_district_managed'] = df.k12_total
C = ccd_districts(ST)
df['leaid'] = df.state_dist_code.map(dict(zip(C.state_leaid.str.zfill(3), C.leaid)))
for _, r in df[df.leaid.isna()].iterrows():
    print(f'  not matched to NCES: {r.district} ({r.state_dist_code}), K-12 {r.k12_total:,}'
          + ('  <-- over 5,000' if r.k12_total > 5000 else ''))
df['source_url'] = src
write_state_enrollment(df, ST)
