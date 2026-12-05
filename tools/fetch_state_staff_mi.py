"""Michigan: staff FTE by CEPI's 24 staffing categories for every district, split into district office and schools
(CEPI's "Registry of Educational Personnel Full-time Equivalency Data" workbook, MI School Data's additional staffing
data files: one per school year, fall count as of October 1).

The workbook's Building sheet gives FTE by category for every building of every employing district (column DISTRICT,
"staff member's district code"; DCODE is the building's district, which differs when an ISD's staff work in a local
district's school). Its District sheet equals the Building sheet summed by DISTRICT. Each district has one building
coded 00000 and named after the district itself: the district office (the workbook doesn't define the code; it is
the only building without a school code). Some other buildings aren't schools either: transportation and maintenance
centers, service and administration buildings, early childhood centers, adult education offices, ISD program units.
So "schools" are the buildings NCES's Common Core of Data lists as schools (state school ID DCODE-SCODE, from the
latest data/raw/ccd_schools_<year>/26.json) and the district office is everything else (00000 and the non-school
buildings), as in Massachusetts's file, where the office is the district total less its schools.

The workbook is FTE counts by group: no individual records. Public school academies (charters) and ISDs are their
own districts (state_dist_code) and their own NCES LEAs. Staff at nonpublic schools are excluded by CEPI.

    python tools/fetch_state_staff_mi.py [--refresh]
writes data/derived/state_staff/MI.csv: state, school_year, state_dist_code, leaid, district, job_category,
job_class, fte_district_total, fte_schools, fte_district_office (job_category is CEPI's field code, job_class its
category name; school_year is the spring year, 2026 = fall 2025)
"""
import argparse, json, os, sys, warnings
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
from common import RAW, DERIVED, get

BASE = 'https://www.michigan.gov/cepi/-/media/Project/Websites/cepi/MISchoolData/'
FILES = {'2026': BASE + '2025-26/2025-26_Dec_2025_REP.xlsx', '2025': BASE + '2024-25/2024-25-Dec2024-REP.xlsx'}
NAMES = {  # the workbook's Field Definitions sheet
    'TEACHER': 'Teachers', 'INST_AID': 'Instructional paraprofessionals/Aides', 'INST_SUP': 'Instructional coordinators',
    'GUIDANCE': 'Guidance counselors', 'LIB_SPEC': 'Librarians/Media Specialists', 'LIB_SUPP': 'Library/Media Support Staff',
    'LEA_ADM': 'Local Education Agency Administrators', 'LEA_SUPP': 'LEA Administrative Support Staff',
    'SCH_ADM': 'School Administrators', 'SCH_SUPP': 'School Administrative Support Staff', 'STU_SUPP': 'Student Support Services',
    'OTH_SUPP': 'Other Support Services Staff', 'SE_INSTR': 'Special Education Instructional Staff',
    'SE_SUBJ': 'Special Education Subject Area Teachers', 'SE_CONS': 'Special Education Teacher Consultant',
    'SE_AID': 'Special Education Instructional Paraprofessionals/Aides', 'SE_SUPP': 'Special Education Support Staff',
    'SE_OTH': 'Special Education Other Support Staff', 'CT_TEACH': 'Career/Technical Teachers', 'CONS': 'Consultants',
    'LEA_DIR': 'LEA Directors (and Assistants)', 'COORD': 'Coordinators', 'SUPERVSR': 'Supervisors',
    'SCH_DIR': 'School Directors (and Assistants)'}
ap = argparse.ArgumentParser()
ap.add_argument('--refresh', action='store_true')
a = ap.parse_args()
warnings.filterwarnings('ignore', module='openpyxl')

cc = max((d for d in os.listdir(RAW) if d.startswith('ccd_schools_') and os.path.exists(os.path.join(RAW, d, '26.json'))),
         key=lambda d: int(d[-4:]))
schools = {s['seasch'] for s in json.load(open(os.path.join(RAW, cc, '26.json'), encoding='utf-8'))}

out = []
for sy, url in FILES.items():
    dest = os.path.join(RAW, 'state_staff', 'MI', os.path.basename(url))
    get(url, dest, a.refresh)
    B = pd.read_excel(dest, sheet_name='Building', header=4, dtype=str)
    B = B[B.SCODE.notna() & B.SCODE.str.fullmatch(r'\d{5}')]
    cats = [c for c in NAMES if c in B.columns]
    assert len(cats) == 24, cats
    for c in cats:
        B[c] = pd.to_numeric(B[c], errors='coerce').fillna(0.0)
    B['school'] = (B.DCODE + '-' + B.SCODE).isin(schools)
    names = pd.read_excel(dest, sheet_name='District', header=4, dtype=str)  # employing district names
    names = names[names.DCODE.notna() & names.DCODE.str.fullmatch(r'\d{5}')].drop_duplicates('DCODE').set_index('DCODE').DNAME
    L = B.melt(id_vars=['DISTRICT', 'school'], value_vars=cats, var_name='job_category', value_name='fte')
    W = L.pivot_table(index=['DISTRICT', 'job_category'], columns='school', values='fte', aggfunc='sum', fill_value=0.0)
    W = W.reindex(columns=[True, False], fill_value=0.0).reset_index()
    W = W.rename(columns={'DISTRICT': 'state_dist_code', True: 'fte_schools', False: 'fte_district_office'})
    W['fte_district_total'] = W.fte_schools + W.fte_district_office
    W = W[W.fte_district_total > 0]
    W['district'] = W.state_dist_code.map(names)
    W['job_class'] = W.job_category.map(NAMES)
    W['school_year'] = sy
    o = B[B.SCODE == '00000'][cats].sum().sum(); n = B[~B.school & (B.SCODE != '00000')][cats].sum().sum()
    print(f'MI {sy}: {len(B)} buildings, {B.school.sum()} matched to {cc} schools; FTE {B[cats].sum().sum():,.0f}, '
          f'office (00000) {o:,.0f}, other non-school buildings {n:,.0f}')
    out.append(W)

W = pd.concat(out)
W.insert(0, 'state', 'MI')
# NCES LEAID through CCD's state district ID (MI-<5-digit district code>)
cd = max((f for f in os.listdir(RAW) if f.startswith('ccd_districts_')), key=lambda f: int(f[-9:-5]))
D = pd.DataFrame(json.load(open(os.path.join(RAW, cd), encoding='utf-8')))
D = D[D.state_leaid.astype(str).str.startswith('MI-')]
W['leaid'] = W.state_dist_code.map(dict(zip(D.state_leaid.str[3:], D.leaid)))
W = W[['state', 'school_year', 'state_dist_code', 'leaid', 'district', 'job_category', 'job_class',
       'fte_district_total', 'fte_schools', 'fte_district_office']].sort_values(['school_year', 'state_dist_code', 'job_category'])
os.makedirs(os.path.join(DERIVED, 'state_staff'), exist_ok=True)
dst = os.path.join(DERIVED, 'state_staff', 'MI.csv')
W.to_csv(dst, index=False, lineterminator='\n', float_format='%.2f')
n = W.groupby('state_dist_code').leaid.first()
print(len(W), 'rows,', n.notna().sum(), 'of', len(n), 'districts matched to NCES ->', dst)
if n.isna().any(): print('unmatched:', ', '.join(W[W.leaid.isna()].district.unique()[:15]))
