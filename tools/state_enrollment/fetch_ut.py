"""Utah: K-12 and pre-K enrollment by LEA for 2025-26 (October 1, 2025 count) from USBE's "Fall Enrollment by Grade
Level and Demographics" (2026FallEnrollmentGradeLevelDemographics.xlsx, sheet "By LEA"; USBE labels the 2025-26
school year "2026").

Definitions
- k12_total is USBE's "Total K-12" (kindergarten through grade 12: Utah residents in October 1 membership counted for
  Minimum School Program funding; the Utah Schools for the Deaf and the Blind are excluded); prek is its "Preschool"
  column. USBE notes that LEAs need not report pre-K except special-education preschool, so prek undercounts.
- Charter schools in Utah are their own LEAs (LEA TYPE "Charter"), whoever authorized them; a district's rows
  include no charter students (charter_k12 0). Charter LEAs are kept with all their students counted as charter.
- The file has LEA names but no codes: districts are joined to NCES by name, and state_dist_code is then CCD's
  state district id (UT-01 -> 01).

    python -I tools/state_enrollment/fetch_ut.py [--refresh]
writes data/derived/state_enrollment/UT.csv
"""
import argparse, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
from _helpers import finish
from se_util import raw
from common import ccd_districts, get

YEAR, SY = '2025-26', '2026'
URL = f'https://www.schools.utah.gov/datastatistics/_datastatisticsfiles_/_reports_/_enrollmentmembership_/{SY}FallEnrollmentGradeLevelDemographics.xlsx'
ap = argparse.ArgumentParser()
ap.add_argument('--refresh', action='store_true')
a = ap.parse_args()

f = raw('UT', os.path.basename(URL))
get(URL, f, a.refresh)
notes = ' '.join(pd.read_excel(f, sheet_name='Title and Notes', header=None).astype(str).values.ravel())
assert '2025-2026' in notes, 'not the 2025-26 file'
L = pd.read_excel(f, sheet_name='By LEA')
assert (L['School Year'] == int(SY)).all()
G = ['K'] + [f'Grade_{g}' for g in range(1, 13)]
assert (L[G].sum(axis=1) - L['Total K-12']).abs().max() < 1


def key(s):
    """Utah LEA names across USBE and CCD: case and punctuation, 'District' / 'School District'."""
    s = ''.join(ch if ch.isalnum() else ' ' for ch in str(s).upper())
    return ' '.join(w for w in s.split() if w not in ('SCHOOL', 'DISTRICT', 'THE', 'INC'))


C = ccd_districts('UT')
code = {}
for n, sl in zip(C.lea_name, C.state_leaid):
    code.setdefault(key(n), sl)
ALIAS = {}  # USBE name -> CCD name, for names that differ beyond key()
L['code'] = [code.get(key(ALIAS.get(n, n))) for n in L['LEA Name']]
out = pd.DataFrame({'state': 'UT', 'school_year': YEAR, 'state_dist_code': L.code.fillna(''), 'district': L['LEA Name'],
                    'k12_total': L['Total K-12'], 'prek': L['Preschool'].fillna(0),
                    'charter_k12': L['Total K-12'].where(L['LEA TYPE'] == 'Charter', 0)})
out['k12_district_managed'] = out.k12_total - out.charter_k12
out['source_url'] = URL
s = pd.read_excel(f, sheet_name='State')
print(f'UT statewide {YEAR} (USBE): ' + ', '.join(f'{r["LEA TYPE"]} K-12 {r["Total K-12"]:,.0f} (pre-K {r["Preschool"]:,.0f})' for _, r in s.iterrows()))
um = out[out.state_dist_code == '']
if len(um):
    print(f'  {len(um)} LEAs not matched by name ({um.k12_total.sum():,.0f} K-12):', '; '.join(um.district[um.k12_total > 2000]))
finish(out, 'UT', lambda c: str(c))
