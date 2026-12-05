"""Florida: fall 2025 (2025-26) membership by district and grade from FLDOE's "Membership by School by Grade, Survey 2,
2025-26" (PK-12 Public School Data Publications and Reports, Students), with charter schools from FLDOE's Master School
ID (MSID) file.

Source and definitions
- Survey 2 is FLDOE's October membership survey (the week of October 6-10, 2025). The workbook's "State-District"
  sheet gives each district's membership by grade (PK, KG, 1-12); its "School" and "Schl Total Enrollment" sheets give
  each school's.
- www.fldoe.org refuses scripts (Akamai "Access Denied" 403 for every client tried), so the workbook is read from the
  Internet Archive's copy of the exact FLDOE URL (FILE below; Wayback "id_" URL returns the original bytes). If the
  archive lacks it, save the file from a browser to data/raw/state_enrollment/FL/2526MembBySchoolByGrade.xlsx.
- k12_total = KG through grade 12 (Florida has no transitional kindergarten; Voluntary Pre-K is not in membership
  unless a district runs it in a school, and any pre-K the survey counts is in prek). prek = PK.
- Florida's charter schools are public schools of the sponsoring district and are reported under its district number.
  charter_k12 = K-12 of schools whose MSID CHARTER_SCHL_STAT is not Z (R regular/startup, C conversion, H Schools of
  Hope operator, B/T charter technical centers). MSID (https://eds.fldoe.org/EDS/MasterSchoolID/, "All schools, all
  fields") lists active and closed schools, so a charter that closed after fall 2025 still matches.
- The school sheet masks counts of 1-9 as "*". A masked K-12 cell in a charter school is filled from the school's
  total (Schl Total Enrollment): the unexplained remainder is shared equally among its masked cells, capped at 9;
  where the total is masked too, a masked cell counts 5. This affects only small charters; the district totals come
  from the district sheet, where "*" appears only for Jefferson's pre-K and two special districts (counted as 5).
- Only the 67 county school districts are kept. FLDOE's other reporting "districts" (68 and up: Florida School for
  the Deaf and the Blind, Florida Virtual School, the university lab schools, IDEA Public Schools, TSC, DJJ) are left
  out and listed when the script runs.

    python -I tools/state_enrollment/fetch_fl.py [--refresh]
writes data/derived/state_enrollment/FL.csv (contract in tools/common.py write_state_enrollment)
"""
import argparse, io, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pandas as pd
from common import get, ccd_districts, write_state_enrollment
from se_util import raw

ST, YEAR = 'FL', '2025-26'
FILE = 'https://www.fldoe.org/file/7584/2526MembBySchoolByGrade.xlsx'
WAYBACK = 'https://web.archive.org/web/2026id_/' + FILE
MSID = 'https://eds.fldoe.org/EDS/MasterSchoolID/Downloads/All_schools.cfm'
K12 = ['KG'] + [str(g) for g in range(1, 13)]

ap = argparse.ArgumentParser()
ap.add_argument('--refresh', action='store_true')
a = ap.parse_args()

path = raw(ST, '2526MembBySchoolByGrade.xlsx')
if not os.path.exists(path) or a.refresh:
    try:
        get(FILE, path, True, tries=1)
    except Exception as e:
        print(f'  {FILE}: {e}; trying the Internet Archive copy')
        get(WAYBACK, path, True)
with open(path, 'rb') as f:
    if f.read(2) != b'PK':
        sys.exit(f'ERROR: {path} is not an xlsx file (FLDOE or the archive returned a page). Save {FILE} from a browser there.')


def sheet(name, header_row):
    d = pd.read_excel(path, sheet_name=name, header=header_row, dtype=object)
    d.columns = [str(c).strip() for c in d.columns]
    return d[pd.to_numeric(d['District #'], errors='coerce').notna()].copy()


title = pd.read_excel(path, sheet_name='State-District', header=None, nrows=1).iloc[0, 0]
assert '2025-26' in str(title), title
dist = sheet('State-District', 2)
for c in ['PK'] + K12:
    dist[c] = pd.to_numeric(dist[c].map(lambda v: 5 if v == '*' else v), errors='raise')  # '*' (1-9): only Jefferson's PK and two special districts
dist['code'] = dist['District #'].astype(int).astype(str).str.zfill(2)
state = dist[dist.code == '00']
others = dist[dist.code.astype(int) > 67]
dist = dist[(dist.code != '00') & (dist.code.astype(int) <= 67)]
print('  left out (not county school districts): ' + ', '.join(f'{r.District.strip()} ({r.code})' for r in others.itertuples()))
dist['k12'] = dist[K12].sum(axis=1)
print(f'FL statewide 2025-26 (FLDOE Survey 2): K-12 {state[K12].sum(axis=1).iloc[0]:,.0f}, pre-K {state.PK.iloc[0]:,.0f}')

# charter schools' K-12 from the school sheet
sch = sheet('School', 2)
tot = sheet('Schl Total Enrollment', 2)
key = lambda d: d['District #'].astype(int).astype(str).str.zfill(2) + '-' + d['School #'].astype(int).astype(str).str.zfill(4)
sch['key'], tot['key'] = key(sch), key(tot)
cells = sch.set_index('key')[['PK'] + K12]
num = cells.apply(pd.to_numeric, errors='coerce')
masked = num.isna() & cells.notna()
total = pd.to_numeric(tot.set_index('key')['# of Students'], errors='coerce').reindex(num.index)
resid = (total - num.sum(axis=1)).clip(lower=0)
nmask = masked.sum(axis=1).replace(0, 1)
fill = (resid / nmask).clip(upper=9).fillna(5)
num = num.where(~masked, masked.mul(fill, axis=0))
sch_k12 = num[K12].sum(axis=1)

m = pd.read_csv(io.BytesIO(get(MSID, raw(ST, 'MSID_all_schools.tsv'), a.refresh)), sep='\t', dtype=str, encoding='latin-1')
m['key'] = m.DISTRICT.str.strip().str.zfill(2) + '-' + m.SCHOOL.str.strip().str.zfill(4)
charter = set(m.loc[m.CHARTER_SCHL_STAT.str.strip() != 'Z', 'key'])
nomatch = set(sch_k12.index) - set(m.key)
if nomatch:
    print(f'  {len(nomatch)} schools in the membership file are not in MSID (treated as non-charter):', sorted(nomatch)[:10])
ch = sch_k12[sch_k12.index.isin(charter)]
ch_by_dist = ch.groupby(ch.index.str[:2]).sum()
print(f'  charter schools with membership: {len(ch)}, K-12 {ch.sum():,.0f} ({masked.loc[ch.index, K12].values.sum()} masked cells filled)')

df = pd.DataFrame({'state': ST, 'school_year': YEAR, 'state_dist_code': dist.code, 'district': dist.District.str.strip(),
                   'k12_total': dist.k12.astype(int), 'prek': dist.PK.astype(int)})
df['charter_k12'] = df.state_dist_code.map(ch_by_dist).fillna(0).round().astype(int)
df['k12_district_managed'] = df.k12_total - df.charter_k12
C = ccd_districts(ST)
df['leaid'] = df.state_dist_code.map(dict(zip(C.state_leaid.str.zfill(2), C.leaid)))
for _, r in df[df.leaid.isna()].iterrows():
    print(f'  not matched to NCES: {r.district} ({r.state_dist_code}), K-12 {r.k12_total:,}'
          + ('  <-- over 5,000' if r.k12_total > 5000 else ''))
df['source_url'] = FILE
write_state_enrollment(df, ST)
