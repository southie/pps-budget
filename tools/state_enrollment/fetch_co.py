"""Colorado: K-12 and pre-K enrollment by district for 2025-26 (October 1, 2025 count) from CDE's Pupil Membership
statistics, "2025-26 School Level PK-12 Membership Workbook" (2025-2026_PupilMembership_SchoolLevel.xlsx).

Definitions
- Grades come from the workbook's "Grade" sheet, one row per school: Pre-K is prek; half-day and full-day
  kindergarten and grades 1-12 are k12_total.
- charter_k12: schools marked "Charter Y/N" = Y (sheet FRL_PK12_RaceEthnicityGender). Colorado reports
  district-authorized charters under their district (Denver Public Schools, Boulder Valley, Jeffco, ...); the Charter
  School Institute (8001) is an LEA of charters only, so its district-managed count is 0.
- Every LEA in the workbook is kept: districts, BOCES, CSI and the state's detention-center count (9999).

CDE's pages (ed.cde.state.co.us) sit behind a Cloudflare browser check, but the file links themselves
(/fs/resource-manager/view/<id>) redirect to the file on resources.finalsite.net without one. The ids come from the
Pupil Membership Statistics page (https://ed.cde.state.co.us/cdereval/pupilmembership-statistics; a Wayback snapshot
works when the live page refuses scripts).

    python -I tools/state_enrollment/fetch_co.py [--refresh]
writes data/derived/state_enrollment/CO.csv
"""
import argparse, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
from _helpers import finish
from se_util import raw
from common import get

YEAR = '2025-26'
PAGE = 'https://ed.cde.state.co.us/cdereval/pupilmembership-statistics'
URL = 'https://ed.cde.state.co.us/fs/resource-manager/view/e1a21323-72ee-4c73-858b-fab252d0e75a'  # 2025-26 school level
URL_LEA = 'https://ed.cde.state.co.us/fs/resource-manager/view/59493042-e181-41ec-9255-835e8aa1472d'  # 2025-26 LEA level
ap = argparse.ArgumentParser()
ap.add_argument('--refresh', action='store_true')
a = ap.parse_args()


def fetch(url, name):
    f = raw('CO', name)
    body = get(url, f, a.refresh)
    if not body.startswith(b'PK'):  # an xlsx is a zip; anything else is a block page
        os.remove(f)
        sys.exit(f'CO: {url} did not return a workbook (Cloudflare check?). Download it in a browser from {PAGE} '
                 f'and save it as {f}')
    return f


f = fetch(URL, '2025-2026_PupilMembership_SchoolLevel.xlsx')
fl = fetch(URL_LEA, '2025-2026_PupilMembership_LEA-Level.xlsx')
title = str(pd.read_excel(f, sheet_name='Grade', header=None, nrows=1).iloc[0, 0])
assert '2025' in title, title
G = pd.read_excel(f, sheet_name='Grade', header=2, dtype=str)
G = G[G['School Code'].notna()]
K12 = ['Half-Day Kinder', 'Full-Day Kinder', '1st', '2nd', '3rd', '4th', '5th', '6th', '7th', '8th', '9th', '10th',
       '11th', '12th']
for c in K12 + ['Pre-K', 'PK-12 Count']:
    G[c] = pd.to_numeric(G[c], errors='coerce').fillna(0)  # '-' is no students
G['k12'] = G[K12].sum(axis=1)
assert (G.k12 + G['Pre-K'] - G['PK-12 Count']).abs().max() < 1
F = pd.read_excel(f, sheet_name='FRL_PK12_RaceEthnicityGender', header=2, dtype=str)
F.columns = [str(c).strip() for c in F.columns]
ch = dict(zip(F['Organization Code'] + '/' + F['School Code'], F['Charter Y/N'].str.strip()))
G['charter'] = (G['Organization Code'] + '/' + G['School Code']).map(ch)
assert G.charter.isin(['Y', 'N']).all(), G[~G.charter.isin(['Y', 'N'])][['Organization Name', 'School Name']]
G['ch_k12'] = G.k12.where(G.charter == 'Y', 0)

g = G.groupby(['Organization Code', 'Organization Name'], as_index=False)[['k12', 'Pre-K', 'ch_k12']].sum()
out = pd.DataFrame({'state': 'CO', 'school_year': YEAR, 'state_dist_code': g['Organization Code'],
                    'district': g['Organization Name'], 'k12_total': g.k12, 'prek': g['Pre-K'], 'charter_k12': g.ch_k12})
out['k12_district_managed'] = out.k12_total - out.charter_k12
out['source_url'] = URL

# check against CDE's LEA-level grade sheet (statewide row)
L = pd.read_excel(fl, sheet_name='Grade', header=2)
st = L[L['Organization Name'].astype(str).str.contains('State Total')].iloc[0]
st_k12 = st[['Half-Day K', 'Full-Day K', '1st', '2nd', '3rd', '4th', '5th', '6th', '7th', '8th', '9th', '10th', '11th', '12th']].sum()
print(f'CO statewide {YEAR} (CDE LEA workbook): PK-12 {st["Total PK-12"]:,.0f}, pre-K {st["PK"]:,.0f}, K-12 {st_k12:,.0f}; '
      f'schools here: K-12 {out.k12_total.sum():,.0f}, pre-K {out.prek.sum():,.0f}, charter K-12 {out.charter_k12.sum():,.0f}')
for code in ('0880', '0470', '0480', '1420', '0180'):  # Denver, St. Vrain, Boulder Valley, Jeffco, Aurora
    r = out[out.state_dist_code == code]
    if len(r):
        r = r.iloc[0]
        print(f'  {r.district}: K-12 {r.k12_total:,.0f} (charter {r.charter_k12:,.0f}) -> district-managed {r.k12_district_managed:,.0f}, pre-K {r.prek:,.0f}')
finish(out, 'CO', lambda c: str(c).zfill(4))  # CCD: CO-0880
