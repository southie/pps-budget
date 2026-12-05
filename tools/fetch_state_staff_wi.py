"""Wisconsin: staff FTE by position for every public school district, split into district office and schools (DPI's
WISEstaff All Staff Report, 2025-26: one row per person and assignment, with work agency, work school, position,
assignment area and FTE). https://publicstaffreports.dpi.wi.gov/PubStaffReport/Public/PublicReport/AllStaffReport

The report must be run in a browser (docs/state-staff-browser-recipe.md, section 2: school year value 2026, every
filter blank, export): save it as data/raw/state_staff/WI/AllStaffReport_2025-26_statewide.xlsx.

Choices:
- Districts: work agencies of type "03 - Public School District" (charter governance boards, CESAs and others are
  left out). Staff are counted where they work.
- District office = work school "District wide"; every other work school is a school.
- Short-term substitutes and extracurricular assignments (staff category 2) are dropped.
- job_class = position / assignment area ("98 - Other Support Staff / 9068 - Clerical/Support Staff"), since the
  area separates clerical, business office and computer staff from maintenance, drivers and food service.
- A person's assignments are not capped at 1.0 FTE (the export's person key isn't kept); DPI's FTE per assignment
  tops out at 1.5 and extracurricular add-ons are already dropped.
- The file names individuals. Only aggregates are written, and the person-level files are deleted afterwards
  (--keep-raw keeps them).

    python -I tools/fetch_state_staff_wi.py [--keep-raw]
writes data/derived/state_staff/WI.csv (columns as the other states) and data/ers/position_crosswalk_WI.csv
"""
import argparse, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
from common import RAW, DERIVED, ROOT, ccd_districts

DIR = os.path.join(RAW, 'state_staff', 'WI')
XLSX = os.path.join(DIR, 'AllStaffReport_2025-26_statewide.xlsx')
CSV = os.path.join(DIR, 'wi_assignments_nonames.csv')   # the export without names, kept only while aggregating
KEEP = ['Assignment Work Agency', 'Work Agency Type', 'Assignment Work School', 'Assignment Position', 'Assignment Area',
        'Assignment Staff Category', 'Position Classification', 'Assignment FTE']

ap = argparse.ArgumentParser()
ap.add_argument('--keep-raw', action='store_true')
a = ap.parse_args()

if os.path.exists(XLSX):
    pd.read_excel(XLSX, dtype=str, usecols=KEEP).to_csv(CSV, index=False, lineterminator='\n')   # a few minutes
elif not os.path.exists(CSV):
    raise SystemExit(f'missing {XLSX}: download it by browser (docs/state-staff-browser-recipe.md, section 2)')
d = pd.read_csv(CSV, dtype=str).fillna('')
d['fte'] = pd.to_numeric(d['Assignment FTE'], errors='coerce').fillna(0)
d = d[d['Work Agency Type'].str.startswith('03') & ~d['Assignment Staff Category'].str.startswith('2 ')]
d['code'] = d['Assignment Work Agency'].str.extract(r'^(\d{4})')[0]
d['district'] = d['Assignment Work Agency'].str.replace(r'^\d{4} - ', '', regex=True)
d['job_class'] = d['Assignment Position'] + ' / ' + d['Assignment Area']
d['office'] = d['Assignment Work School'] == 'District wide'

g = d.groupby(['code', 'district', 'Position Classification', 'job_class'])
W = pd.DataFrame({'fte_district_total': g.fte.sum(), 'fte_schools': g.apply(lambda x: x.fte[~x.office].sum()),
                  'fte_district_office': g.apply(lambda x: x.fte[x.office].sum())}).reset_index()
W = W.rename(columns={'code': 'state_dist_code', 'Position Classification': 'job_category'})
C = ccd_districts('WI')
W = W.merge(C[['state_leaid', 'leaid']], left_on='state_dist_code', right_on='state_leaid', how='left').drop(columns='state_leaid')
W.insert(0, 'state', 'WI'); W.insert(1, 'school_year', 2026)
W = W[['state', 'school_year', 'state_dist_code', 'leaid', 'district', 'job_category', 'job_class',
       'fte_district_total', 'fte_schools', 'fte_district_office']]
os.makedirs(os.path.join(DERIVED, 'state_staff'), exist_ok=True)
W.to_csv(os.path.join(DERIVED, 'state_staff', 'WI.csv'), index=False, lineterminator='\n', float_format='%.3f')
print(f"WI: {W.state_dist_code.nunique()} districts ({W[W.leaid.notna()].state_dist_code.nunique()} matched to NCES), "
      f"{W.fte_district_total.sum():,.0f} FTE, {W.fte_district_office.sum():,.0f} at the district office")

# crosswalk, by rule, for every class at a district office
EXEC = {'05', '06', '08', '80'}                       # district administrator, assistant, business manager, special education director
COORD = {'09', '10', '18', '64', '79', '83', '90', '91', '92', '93'}
SHARED_POS = {'55', '57', '59', '62', '63', '75', '76', '84', '85'}   # psychologists, therapists, nurses, interpreters (as MA)
EXCL_AREA = {'9072', '9067', '0857', '9073', '9077', '9092', '0971', '0972', '9075', '9078', '9095', '9097', '9016', '9093',
             '9091', '9160', '9170', '9883', '9896'}  # maintenance, drivers, food, coaches, transportation, security, recreation, subs
IC_AREA = {'0100', '9089', '9096', '0150', '9140', '9180', '0011', '9094'}   # HR, business office, research, assessment, grants, PD, liaisons, PR
COORD_AREA = {'0101'}                                  # HR director
CLERK_AREA = {'9068', '0858', '9069'}
SHARED_AREA = {'0960', '0965'}                         # computer support, health room aides
rows = []
for jc in sorted(W.job_class.unique()):
    p, ar = jc[:2], jc.split(' / ')[-1][:4]
    if ar in EXCL_AREA:
        r = ('excluded', '', 'operations, extracurricular, security or substitutes (ERS excludes)')
    elif p in EXEC:
        r = ('lm', 'exec_director', 'superintendent, assistant, business manager or special education director')
    elif p in COORD or ar in COORD_AREA:
        r = ('lm', 'coordinator_manager', 'district office coordinators and directors (includes principal supervisors, which ERS codes separately)')
    elif p in SHARED_POS or ar in SHARED_AREA:
        r = ('shared_services', '', 'ERS places tech support, psychologists, therapists and nurses in Shared Services')
    elif ar in CLERK_AREA:
        r = ('lm', 'sec_clerk', 'clerical at the district office')
    elif ar in IC_AREA:
        r = ('lm', 'individual_contributor', 'central professional staff')
    else:
        continue
    rows.append(dict(state='WI', job_class=jc, office_category=r[0], position_type=r[1], note=r[2]))
rows.append(dict(state='WI', job_class='*', office_category='school_on_central', position_type='',
                 note="any other class at the district office (teachers, aides, coordinators of programs at schools, 'no description' support staff)"))
pd.DataFrame(rows).to_csv(os.path.join(ROOT, 'data', 'ers', 'position_crosswalk_WI.csv'), index=False, lineterminator='\n')
print(len(rows), 'crosswalk rows')

if not a.keep_raw:
    for f in (XLSX, CSV):
        if os.path.exists(f):
            os.remove(f)
    print('deleted the person-level files (re-download by browser to run again)')
