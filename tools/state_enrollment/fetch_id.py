"""Idaho: K-12 and pre-K enrollment by district for 2025-26 from the State Department of Education's "Enrollment by
District and Charter School by Grade" (Public School Finance, attendance and enrollment; "2025-2026 midterm reporting
period, updated July 2026"; Enrollment-by-District-and-Charter-School-by-Grade.xlsx).

Definitions
- SDE's figures are net non-weighted enrollment: total enrollment less withdrawals, with a student concurrently
  enrolled in two LEAs counted in each. Kindergarten through twelfth grade is k12_total; "Preschool" is prek.
- Idaho reports every charter school as its own LEA (rows marked Charter "Y", district numbers 4xx-8xx), including
  the few a district authorized (West Ada's Meridian Technical and Meridian Medical Arts, Oneida's Idaho Home
  Learning Academy, Moscow Charter, Rise Charter, Payette River Technical Academy). NCES's CCD lists those under the
  authorizing district, so CCD's figure for Oneida County (about 8,000) and West Ada includes charter students this
  file keeps separate. A district row has no charter students (charter_k12 0); charter LEAs are kept with all their
  students counted as charter.

    python -I tools/state_enrollment/fetch_id.py [--refresh]
writes data/derived/state_enrollment/ID.csv
"""
import argparse, os, sys, warnings
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
from _helpers import finish
from se_util import raw
from common import get

YEAR = '2025-26'
URL = 'https://www.sde.idaho.gov/wp-content/uploads/2025/12/Enrollment-by-District-and-Charter-School-by-Grade.xlsx'
PAGE = 'https://www.sde.idaho.gov/finance-transparency/public-school-finance/'
ap = argparse.ArgumentParser()
ap.add_argument('--refresh', action='store_true')
a = ap.parse_args()

f = raw('ID', os.path.basename(URL))
get(URL, f, a.refresh)
warnings.filterwarnings('ignore', message='Print area')
X = pd.read_excel(f, header=None)
title = ' '.join(X.iloc[:4, 0].astype(str))
assert '2025-2026' in title, f'not the 2025-26 file: {title} (find the current link on {PAGE})'
X = pd.read_excel(f, header=4)
X.columns = [' '.join(str(c).split()) for c in X.columns]
tot = X[X['District / Charter Name'].astype(str).str.strip() == 'Totals'].iloc[0]
X = X[X['District Number'].notna()].copy()
G = ['Kindergarten', 'First', 'Second', 'Third', 'Fourth', 'Fifth', 'Sixth', 'Seventh', 'Eighth', 'Ninth', 'Tenth',
     'Eleventh', 'Twelfth']
for c in G + ['Preschool', 'Total (PK-12)']:
    X[c] = pd.to_numeric(X[c], errors='coerce').fillna(0)
X['k12'] = X[G].sum(axis=1)
assert (X.k12 + X.Preschool - X['Total (PK-12)']).abs().max() < 1
X['charter'] = X['Charter'].astype(str).str.strip().str.upper().eq('Y')
out = pd.DataFrame({'state': 'ID', 'school_year': YEAR, 'state_dist_code': X['District Number'].astype(int).astype(str).str.zfill(3),
                    'district': X['District / Charter Name'].astype(str).str.strip(), 'k12_total': X.k12,
                    'prek': X.Preschool, 'charter_k12': X.k12.where(X.charter, 0)})
out['k12_district_managed'] = out.k12_total - out.charter_k12
out['source_url'] = URL
print(f'ID statewide {YEAR} (SDE Totals row): PK-12 {tot["Total (PK-12)"]:,.0f}, pre-K {tot["Preschool"]:,.0f}, '
      f'K-12 {tot["Total (PK-12)"] - tot["Preschool"]:,.0f}; districts K-12 {out.k12_total[~X.charter.values].sum():,.0f}, '
      f'charter LEAs K-12 {out.charter_k12.sum():,.0f}')
finish(out, 'ID', lambda c: str(c).zfill(3))  # CCD: ID-001
