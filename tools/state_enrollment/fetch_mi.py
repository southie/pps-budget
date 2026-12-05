"""Michigan: K-12 and pre-K headcount by district for fall 2025 (school year 2025-26) from CEPI's "Pupil Headcount
Data (MSDS)" workbook (MI School Data, Student Enrollment Counts data files; Spring_2026_Headcount.xlsx holds both
the fall 2025 and spring 2026 counts; the fall count is used).

Sheets: "Fall Dist K-12 Total Data" (K-12 by grade, which CEPI's notes say excludes ungraded and pre-K), "Fall Dist
PreK Data" (early childhood program students, grade 30, in public programs such as GSRP and Head Start; districts
with none are left out of the sheet). Ungraded special education students (grade 14) are not counted in K-12.
Each student is counted once, in the district that is his or her primary education provider.

Michigan's public school academies (charters) are their own districts, never part of a traditional district's
count, so charter_k12 is 0 for traditional districts; academies (CCD agency type 7) are kept with all their
students counted as charter.

    python -I tools/state_enrollment/fetch_mi.py [--refresh]
writes data/derived/state_enrollment/MI.csv
"""
import argparse, os, sys, warnings
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
from _helpers import finish
from common import RAW, get

YEAR = '2025-26'
URL = 'https://www.michigan.gov/cepi/-/media/Project/Websites/cepi/MISchoolData/2025-26/Spring_2026_Headcount.xlsx'
ap = argparse.ArgumentParser()
ap.add_argument('--refresh', action='store_true')
a = ap.parse_args()
dest = os.path.join(RAW, 'state_enrollment', 'MI', os.path.basename(URL))
get(URL, dest, a.refresh)
warnings.filterwarnings('ignore', module='openpyxl')


def sheet(name):
    d = pd.read_excel(dest, sheet_name=name, header=4, dtype={'District Code': str})
    d.columns = [str(c).strip() for c in d.columns]
    return d[d['District Code'].notna() & d['District Code'].str.fullmatch(r'\d{5}')]


G = ['k_totl'] + [f'g{g}_totl' for g in range(1, 13)]
K = sheet('Fall Dist K-12 Total Data')
P = sheet('Fall Dist PreK Data')
K['k12'] = K[G].sum(axis=1)
assert (K.k12 == K.tot_all).all(), 'grades do not sum to tot_all'
st = pd.read_excel(dest, sheet_name='Fall State K-12 Total Data', header=None).iloc[5]
print(f'MI statewide fall 2025: K-12 {st.iloc[-2]:,.0f}; districts sum {K.k12.sum():,.0f}; pre-K {P.pk_totl.sum():,.0f}')
out = pd.DataFrame({'state': 'MI', 'school_year': YEAR, 'state_dist_code': K['District Code'], 'district': K['District Name'],
                    'k12_total': K.k12, 'charter_k12': 0, 'source_url': URL})
out['prek'] = out.state_dist_code.map(P.set_index('District Code').pk_totl).fillna(0)
out['k12_district_managed'] = out.k12_total
# CCD's state_leaid for Michigan is the 5-digit district code
finish(out, 'MI', lambda c: str(c).zfill(5))
