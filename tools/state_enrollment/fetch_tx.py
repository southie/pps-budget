"""Texas: fall 2025 (2025-26) enrollment by district and grade from TEA's PEIMS Standard Reports ("Student Enrollment
Reports", https://rptsvr1.tea.texas.gov/adhocrpt/adste.html), with SB 1882 partnership campuses taken out.

Source and definitions
- TEA's ad hoc report broker returns comma-delimited files: statewide district totals by grade, campus totals by grade,
  and district and campus totals by gender (used only as each unit's total, to fill masked grade cells). The PEIMS
  snapshot is the last Friday in October 2025.
- TEA masks small counts (FERPA) as ranges such as "<10" or "<1,250" (larger ranges prevent imputation). A masked grade
  cell is filled from the unit's gender total: the residual (total less unmasked grades) is shared among the masked
  cells in proportion to their upper bounds and capped below each bound; when the gender total is itself masked, a
  masked cell counts half its bound. In large districts few cells are masked, so the error is a handful of students.
- k12_total = kindergarten through grade 12. prek = pre-kindergarten plus "Early Education" (TEA's EE grade: children
  under pre-K age, mostly special education), neither counted in K-12.
- Open-enrollment charters are their own LEAs in Texas (CHARTER STATUS "OPEN ENROLLMENT CHARTER") and are left out of
  this table: it lists traditional ISDs/CSDs only. The statewide total including them is printed for reference.
- charter_k12 = K-12 enrollment in the district's SB 1882 partnership campuses (Texas Education Code 11.174: a district
  contracts an outside operator, often an open-enrollment charter holder or nonprofit, to run a campus that stays in
  the district's PEIMS reporting). TEA publishes the partnerships, without campus numbers, on its Texas Partnerships
  page (https://tea.texas.gov/texas-schools/texas-schools-charter-schools/texas-partnerships-sb-1882). Rows whose
  benefits began in 2025-26 or earlier are matched to campus numbers below (SB1882, checked by hand against the
  campus file's names); rows beginning 2026-27 are not counted for fall 2025. The page lists current partnerships, so a
  partnership that ended before the page was last edited is missed. Whole-district partnerships (the Collegiate
  Edu-nation districts Cumby, Floydada, Hamlin, Roscoe and Throckmorton) leave k12_district_managed at 0.

    python -I tools/state_enrollment/fetch_tx.py [--refresh]
writes data/derived/state_enrollment/TX.csv (contract in tools/common.py write_state_enrollment)
"""
import argparse, io, os, re, sys, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pandas as pd
from common import get, ccd_districts, write_state_enrollment
from se_util import raw, html_tables

ST, YEAR, ENDYEAR = 'TX', '2025-26', '26'
BROKER = 'https://rptsvr1.tea.texas.gov/cgi/sas/broker'
SB1882_PAGE = 'https://tea.texas.gov/texas-schools/texas-schools-charter-schools/texas-partnerships-sb-1882'

# TEA partnership page row (district, campus as TEA writes it) -> PEIMS campus number in the 2025-26 file.
# None: no K-12 campus of its own in the file (pre-K partnerships, or a program inside another campus).
SB1882 = {
    ('Austin', 'Pre-K Partnerships: A Success by6/AISD'): '227901194',
    ('Austin', 'Greenleaf-Easterseals'): '227901199',
    ('Crowley', 'H.F. Stevens Middle School'): '220912041',
    ('Crowley', 'Crowley Middle School'): '220912042',
    ('Crowley', 'Summer Creek Middle School'): '220912043',
    ('Crowley', 'Richard Allie Middle School'): '220912044',
    ('Cumby', 'Cumby High School'): '112905001',
    ('Cumby', 'Cumby Elementary School'): '112905102',
    ('Cumby', '(middle school, same partnership)'): '112905101',
    ('Driscoll', 'Bright Scholar Madison Square'): '178905109',
    ('East Central', 'CAST Lead High School'): '015911007',
    ('Ector County', 'Odessa Family YMCA'): None,
    ('Ector County', 'The STEM Academy'): '068901009',
    ('Edcouch-Elsa', 'Santiago Garcia Elementary'): '108903102',
    ('Edcouch-Elsa', 'John F. Kennedy Elementary'): '108903103',
    ('Edcouch-Elsa', 'Ruben C. Rodriguez Elementary'): '108903104',
    ('Edcouch-Elsa', 'Edcouch-Elsa College and CareerCenter'): '108903005',
    ('Edgewood', 'PreK4SA'): '015905141',
    ('Edgewood', 'Gardendale PreK4SA Early LearningProgram'): '015905140',
    ('Edgewood', 'Burleson School of Innovation'): '015905124',
    ('Edgewood', 'Learn4Life'): '015905016',
    ('Floydada', 'Floydada High School'): '077901001',
    ('Floydada', 'Floydada Junior High'): '077901041',
    ('Floydada', 'A.B. Duncan Elementary'): '077901101',
    ('Fort Worth', 'Forest Oak Middle School'): '220905045',
    ('Fort Worth', 'Como Elementary School'): '220905117',
    ('Fort Worth', 'Maude I. Logan Elementary School'): '220905124',
    ('Fort Worth', 'John T. White Elementary School'): '220905129',
    ('Fort Worth', 'Mitchell Boulevard Elementary School'): '220905144',
    ('Fort Worth', 'Leonard Middle School'): '220905061',
    ('Fort Worth', 'Neighborhood Pre-K'): '220905258',
    ('Galveston', 'Moody ECE'): '084902117',
    ('Galveston', 'Trinity Charter Preschool (7 campuses)'): ['084902501', '084902502', '084902503', '084902504',
                                                             '084902505', '084902506', '084902507'],
    ('Hamlin Collegiate', 'Hamlin Collegiate High School'): '127903001',
    ('HamlinCollegiate', 'Hamlin Collegiate Elementary'): '127903102',
    ('Jasper', 'Parnell Elementary'): '121904103',
    ('Longview', 'Forest Park Middle School'): '092903041',
    ('Longview', 'East Texas Montessori PrepAcademy'): '092903111',
    ('Longview', 'J.L. Everhart Magnet Academy'): '092903122',
    ('Longview', 'Johnston McQueen Elementary School'): '092903123',
    ('Longview', 'Ware East Texas MontessoriAcademy'): '092903125',      # WARE EL
    ('Longview', 'Bramlette STEAM Elementary School'): '092903127',
    ('Longview', 'Longview High School'): '092903001',
    ('Longview', 'Longview Early Graduation HighSchool'): '092903004',   # LEAD ACADEMY H S (LEAP's early-graduation school)
    ('Longview', 'Foster Middle School'): '092903042',
    ('Longview', 'Judson Middle School'): '092903044',
    ('Longview', 'Hudson PEP Elementary School'): '092903117',          # HUDSON EL
    ('Longview', 'Clarence W Bailey Elementary'): '092903124',
    ('Longview', 'Ned E. Williams Elementary School'): '092903126',
    ('Manor', 'Manor Middle School'): '227907041',
    ('Midland', "Young Women's LeadershipAcademy"): '165901007',
    ('Midland', 'Ben Milam International Academy'): '165901113',        # MILAM EL
    ('Midland', 'Carver Center'): '165901126',
    ('Midland', 'Midland College PreK Charter'): '165901136',
    ('Midland', 'Sam Houston Collegiate PreparatoryElementary'): '165901109',
    ('Plemons- Stinnett-Phillips', 'Early Learning Academy'): '117904103',
    ('RoscoeCollegiate', 'Roscoe Collegiate Secondary'): '177901001',
    ('RoscoeCollegiate', 'Roscoe Collegiate Elementary School'): '177901101',
    ('RoscoeCollegiate', 'Roscoe Collegiate Montessori EarlyChildhood'): '177901102',
    ('San Antonio', 'CAST Tech'): '015907027',
    ('San Antonio', 'P F Stewart Elementary'): '015907168',              # DEMOCRACY PREP AT STEWART ACADEMY
    ('San Antonio', 'CAST Imagine Middle School'): '015907067',
    ('San Antonio', 'Advanced Learning Academy'): '015907026',
    ('San Antonio', 'CAST Med'): '015907028',
    ('San Antonio', 'Burbank High School'): '015907002',
    ('San Antonio', 'Jefferson High School'): '015907007',
    ('San Antonio', "Young Women's LeadershipAcademy Secondary"): '015907023',
    ('San Antonio', 'Harris Middle School'): '015907047',
    ('San Antonio', 'Briscoe Elementary School'): '015907112',
    ('San Antonio', "Young Women's Leadership Academy Primary"): '015907120',
    ('San Antonio', 'Fenwick Academy'): '015907123',
    ('San Antonio', 'Woodlawn Academy'): '015907175',
    ('San Antonio', 'Woodlawn Hills Elementary School'): '015907176',
    ('San Antonio', 'Fox Tech High School'): '015907004',
    ('San Antonio', 'Travis Early College High School'): '015907022',
    ('San Antonio', 'St. Phillips College Early College HighSchool'): '015907025',
    ('San Antonio', 'Bonham Academy'): '015907107',
    ('San Antonio', 'Irving Dual Language Academy'): '015907138',
    ('San Antonio', 'Twain Dual Language Academy'): '015907163',
    ('San Antonio', 'Rodriguez Montessori Elementary School'): '015907133',
    ('San Antonio', 'Steele Montessori Academy'): '015907166',
    ('Wichita Falls', 'Hirschi Middle School'): '243905048',
    ('Throckmorton', 'Throckmorton Collegiate ISD'): '224901001',
}

ap = argparse.ArgumentParser()
ap.add_argument('--refresh', action='store_true')
a = ap.parse_args()


def tea(level, grouping, name):
    """One TEA enrollment report as a DataFrame (all columns text). level: sd district, sc campus; grouping: g, s."""
    q = {'_service': 'marykay', '_program': 'adhoc.addispatch.sas', 'major': 'st', 'minor': 'e', 'charsln': '120',
         'linespg': '60', 'loop': '1', 'countykey': '', 'oldnew': 'new', '_debug': '0', 'endyear': ENDYEAR,
         'selsumm': level, 'key': '', 'grouping': grouping + ' ', 'format': 'C'}
    url = BROKER + '?' + urllib.parse.urlencode(q)
    body = get(url, raw(ST, f'{name}_{ENDYEAR}.csv'), a.refresh).decode('latin-1')
    i = body.find('"YEAR"')
    if i < 0:
        raise RuntimeError(f'TEA returned no table for {url}: {body[:300]!r}')
    d = pd.read_csv(io.StringIO(body[i:]), dtype=str).dropna(subset=['ENROLLMENT'])
    assert (d.YEAR == '2025-2026').all(), d.YEAR.unique()
    return d, url


def fill_masked(d, unit, totals):
    """Numeric ENROLLMENT with masked cells ('<N') filled from each unit's total (see docstring)."""
    d = d.copy()
    s = d.ENROLLMENT.str.replace(',', '')
    d['n'] = pd.to_numeric(s, errors='coerce')
    d['bound'] = pd.to_numeric(s.where(s.str.startswith('<')).str[1:], errors='coerce')
    d['tot'] = d[unit].map(totals)
    known = d.groupby(unit).n.sum()
    bsum = d.groupby(unit).bound.sum()
    resid = (d[unit].map(known.rsub(totals, fill_value=0)))
    share = d.bound / d[unit].map(bsum)
    est = (resid * share).clip(lower=0, upper=d.bound - 1)
    est = est.where(d.tot.notna() & resid.notna(), d.bound / 2)
    d['n'] = d.n.fillna(est)
    return d


def gender_total(level, unit):
    g, _ = tea(level, 's', f'{"district" if level == "sd" else "campus"}_gender')
    g['v'] = pd.to_numeric(g.ENROLLMENT.str.replace(',', ''), errors='coerce')
    t = g.groupby(unit).v.agg(lambda s: s.sum() if s.notna().all() else float('nan'))
    return t.dropna()


PREK = {'Pre-kindergarten', 'Early Education'}
dg, dist_url = tea('sd', 'g', 'district_grade')
cg, camp_url = tea('sc', 'g', 'campus_grade')
dg = fill_masked(dg, 'DISTRICT', gender_total('sd', 'DISTRICT'))
cg = fill_masked(cg, 'CAMPUS', gender_total('sc', 'CAMPUS'))
for d in (dg, cg):
    d['k12'] = d.n.where(~d.GRADE.isin(PREK), 0)
    d['pk'] = d.n.where(d.GRADE.isin(PREK), 0)

# SB 1882 partnership campuses: check the page's list against the table above
page = get(SB1882_PAGE, raw(ST, 'sb1882_page.html'), a.refresh).decode('utf-8', 'replace')
rows = [r for t in html_tables(page) for r in t if len(r) == 4 and re.fullmatch(r'20\d\d-20\d\d', r[3] or '')]
assert rows, 'no partnership table found on ' + SB1882_PAGE
camp_ids = set()
for dist, camp, partner, began in rows:
    if began > '2025-2026':
        continue
    key = (dist, camp)
    if key not in SB1882 and not camp.startswith('Trinity Charter Preschool'):
        print(f'  SB 1882 row not mapped to a campus (add it to SB1882): {dist} | {camp} | {began}')
for v in SB1882.values():
    camp_ids.update([v] if isinstance(v, str) else (v or []))
missing = camp_ids - set(cg.CAMPUS)
assert not missing, f'SB 1882 campuses not in the 2025-26 campus file: {missing}'
part = cg[cg.CAMPUS.isin(camp_ids)].groupby('DISTRICT').k12.sum()

isd = dg[dg['CHARTER STATUS'] == 'TRADITIONAL ISD/CSD']
print(f'TX statewide 2025-26 (TEA, all LEAs): K-12 {dg.k12.sum():,.0f}, pre-K+EE {dg.pk.sum():,.0f}, '
      f'total {dg.n.sum():,.0f}; open-enrollment charters K-12 {dg[dg["CHARTER STATUS"] != "TRADITIONAL ISD/CSD"].k12.sum():,.0f}')
df = isd.groupby(['DISTRICT', 'DISTRICT NAME']).agg(k12_total=('k12', 'sum'), prek=('pk', 'sum')).reset_index()
df = df.rename(columns={'DISTRICT': 'state_dist_code', 'DISTRICT NAME': 'district'})
df['charter_k12'] = df.state_dist_code.map(part).fillna(0)
df['k12_district_managed'] = df.k12_total - df.charter_k12
for c in ('k12_total', 'prek', 'charter_k12', 'k12_district_managed'):
    df[c] = df[c].round().astype(int)
print(f'  SB 1882 partnership K-12 in {int((df.charter_k12 > 0).sum())} districts: {df.charter_k12.sum():,}')

C = ccd_districts(ST)
key = dict(zip(C.state_leaid.str.zfill(6), C.leaid))
df['leaid'] = df.state_dist_code.map(key)
bad = df[df.leaid.isna() & (df.k12_total > 5000)]
if len(bad):
    print('  districts over 5,000 not matched to NCES:', ', '.join(bad.district))
df.insert(0, 'state', ST)
df.insert(1, 'school_year', YEAR)
df['source_url'] = dist_url
write_state_enrollment(df, ST)
