"""Ohio: K-12 and preschool headcount by district from the Department of Education and Workforce's "Fall Enrollment
(Headcount) - October <year> Public District and Buildings" file (oct_hdcnt_fy<yy>.xls, Enrollment Data page:
a headcount of students in attendance in the first full week of October).

The workbook has a sheet per kind of organization: traditional districts (..._dist), community schools (..._cs,
Ohio's charters), STEM schools (..._stem) and joint vocational districts (..._jvsd), each by grade with PRESCHOOL and
GRADE_OTHER (ungraded) columns. Ohio's community schools are their own LEAs, never in a district's count, so
charter_k12 is 0 for districts and community schools are kept with all their students counted as charter. K-12 is
KINDERGARTEN through GRADE_12 (ungraded left out); prek is PRESCHOOL. Counts under 10 are masked ("<10") in the file
and counted as 0 here (the number of masked cells is printed). Career-center (JVSD) students are counted at the
career center, not in their home district.

The 2025-26 file (fy26) is wanted; education.ohio.gov answered 503 to every request on Dec 1-2, 2026 and the Wayback
Machine has no copy, so the script falls back to the October 2024 (2024-25) file and says so. The report card's
25-26_Enrollment_District.xlsx is the other 2025-26 source, but its storage needs the report card site's access
token, which this script does not use.

    python -I tools/state_enrollment/fetch_oh.py [--refresh]
writes data/derived/state_enrollment/OH.csv
"""
import argparse, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
from _helpers import finish
from _xls import read_xls
from common import RAW, get

PAGE = 'https://education.ohio.gov/getattachment/Topics/Data/Frequently-Requested-Data/Enrollment-Data/'
WAYBACK = 'https://web.archive.org/web/2026id_/'
YEARS = [('fy26', '2025-26'), ('fy25', '2024-25')]
ap = argparse.ArgumentParser()
ap.add_argument('--refresh', action='store_true')
a = ap.parse_args()

src = None
for fy, sy in YEARS:
    url = f'{PAGE}oct_hdcnt_{fy}.xls.aspx?lang=en-US'
    dest = os.path.join(RAW, 'state_enrollment', 'OH', f'oct_hdcnt_{fy}.xls')
    for u in (url, WAYBACK + url):
        try:
            b = get(u, dest, a.refresh, tries=2)
        except Exception as e:
            print(f'  OH {fy}: {u} failed ({e})', file=sys.stderr)
            continue
        if b[:8] != bytes.fromhex('D0CF11E0A1B11AE1'):  # an error page, not a workbook
            os.remove(dest)
            print(f'  OH {fy}: {u} returned no workbook', file=sys.stderr)
            continue
        src = (fy, sy, url, dest)
        break
    if src:
        break
    print(f'OH: the {sy} file could not be downloaded ({url}); save it by hand as {dest} to use it.', file=sys.stderr)
if not src:
    sys.exit('OH: no fall headcount file could be downloaded')
fy, YEAR, URL, dest = src
if fy != YEARS[0][0]:
    print(f'OH: WARNING: using {YEAR} (October {int(fy[2:]) + 1999}), not 2025-26: the 2025-26 file is published but could not be downloaded')

W = read_xls(dest)
G = ['KINDERGARTEN'] + [f'GRADE_{g}' for g in range(1, 13)]
masked = 0


def frame(kind):
    global masked
    name = next(n for n in W if n.endswith('_' + kind))
    rows = W[name]
    d = pd.DataFrame(rows[1:], columns=[str(c).strip() for c in rows[0]])
    d = d[d.DIST_IRN.notna()]
    for c in G + ['PRESCHOOL']:
        v = d[c].astype(str).str.strip()
        masked += int((v == '<10').sum())
        d[c] = pd.to_numeric(v, errors='coerce').fillna(0)
    d['k12'] = d[G].sum(axis=1)
    d['name'] = d.get('DIST_NAME', d.get('ORG_NAME'))
    # buildings (stem, jvsd) roll up to their district IRN
    return d.groupby(['DIST_IRN'], as_index=False).agg(name=('name', 'first'), k12=('k12', 'sum'), prek=('PRESCHOOL', 'sum')).assign(kind=kind)


D = pd.concat([frame(k) for k in ('dist', 'cs', 'stem', 'jvsd')], ignore_index=True)
D['DIST_IRN'] = D.DIST_IRN.astype(str).str.strip().str.zfill(6)
assert not D.DIST_IRN.duplicated().any(), D[D.DIST_IRN.duplicated(keep=False)]
st = W[next(n for n in W if n.endswith('_state'))]
s = dict(zip(st[0], st[1]))
print(f'OH statewide {YEAR}: K-12 {sum(float(s[c]) for c in G):,.0f}, preschool {float(s["PRESCHOOL"]):,.0f}; '
      f'sheets sum K-12 {D.k12.sum():,.0f}; {masked} masked (<10) cells counted as 0')
out = pd.DataFrame({'state': 'OH', 'school_year': YEAR, 'state_dist_code': D.DIST_IRN, 'district': D.name,
                    'k12_total': D.k12, 'prek': D.prek, 'charter_k12': 0, 'source_url': URL})
out['k12_district_managed'] = out.k12_total
cs = set(D[D.kind == 'cs'].DIST_IRN)
# CCD's state_leaid for Ohio is the 6-digit IRN; community schools are all-charter whether or not CCD flags them
out.loc[out.state_dist_code.isin(cs), 'charter_k12'] = out.k12_total
finish(out, 'OH', lambda c: str(c).zfill(6))
