"""Virginia: fall 2025 (2025-26) membership by division and grade, from VDOE's School Quality Profiles download
(https://schoolquality.virginia.gov/download-data: Enrollment, Fall Membership, most recent year).

Source and definitions
- Fall Membership is VDOE's count of students enrolled on September 30. VDOE's own pages (doe.virginia.gov) and its
  Fall Membership Build-A-Table (p1pe.doe.virginia.gov/buildatable/fallmembership) refuse scripts (Akamai 403 and a
  reCAPTCHA); the School Quality Profiles site serves the same Fall Membership counts as CSV to a form POST, by
  division and by school, each by grade. Counts are not masked.
- Division rows are used for the totals: they exceed the sum of the division's listed schools by about 11,000 students
  statewide (students the division reports outside its listed schools: regional programs and centers, pre-K sites).
- k12_total = KG through grade 12 plus PG (postgraduate special education students, 80 statewide; VDOE counts them in
  membership). prek = PK. Virginia has no transitional kindergarten.
- Virginia's public charter schools are approved by and belong to a school division (Code of Virginia 22.1-212.5), so
  VDOE reports them inside the division. charter_k12 = K-12 in the seven charter schools VDOE lists (CHARTERS below,
  matched by name in the school-level file; a listed charter missing from the file stops the script).
  Division-run virtual schools operated under contract (Virginia Virtual Academy at Manassas and at Salem) are not
  charters and stay in k12_district_managed.
- The Department of Juvenile Justice and the Virginia School for the Deaf and the Blind report as divisions; they are
  kept (no NCES match for some).

    python -I tools/state_enrollment/fetch_va.py [--refresh]
writes data/derived/state_enrollment/VA.csv (contract in tools/common.py write_state_enrollment)
"""
import argparse, io, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pandas as pd
from common import get, ccd_districts, write_state_enrollment
from se_util import raw, post

ST, YEAR = 'VA', '2025-26'
URL = 'https://schoolquality.virginia.gov/download-data'
# (division as SQP names it, school as SQP names it): VDOE's public charter schools, 2025-26
CHARTERS = [('Albemarle County Public Schools', 'Community Lab School'),
            ('Loudoun County Public Schools', 'Hillsboro Charter Academy'),
            ('Loudoun County Public Schools', 'Middleburg Community Charter'),
            ('Richmond City Public Schools', 'Patrick Henry School Of Science And Arts'),
            ('Richmond City Public Schools', 'Richmond Career Education and Employment Charter School'),
            ('Virginia Beach City Public Schools', 'Green Run Collegiate'),
            ('York County Public Schools', 'York River Academy')]

ap = argparse.ArgumentParser()
ap.add_argument('--refresh', action='store_true')
a = ap.parse_args()


def sqp(level):
    body = post(URL, [('level', level), ('divisions[]', 'any'), ('schools[]', 'any'), ('type', 'enrollment'),
                      ('indicators[]', 'fallMembership'), ('year', 'current')],
                raw(ST, f'sqp_fall_membership_{level}.csv'), a.refresh).decode('utf-8-sig')
    i = body.find('Year,')
    if i < 0:
        raise RuntimeError(f'School Quality Profiles returned no table for level={level}: {body[:300]!r}')
    d = pd.read_csv(io.StringIO(body[i:]), dtype=str)
    d['n'] = pd.to_numeric(d.Count, errors='raise')
    d['Grade'] = d.Grade.fillna('ALL')
    assert (d.Year == '2025 - 2026').all(), f'expected 2025-26, got {d.Year.unique()}'
    return d


def k12_pk(d, keys):
    w = d.pivot_table(index=keys, columns='Grade', values='n', aggfunc='sum', fill_value=0)
    grades = [g for g in w.columns if g not in ('ALL', 'PK')]
    assert set(grades) <= {'KG', 'PG'} | {f'{i:02d}' for i in range(1, 13)}, grades
    out = pd.DataFrame({'k12': w[grades].sum(axis=1), 'pk': w.get('PK', 0), 'all': w['ALL']})
    bad = out[(out.k12 + out.pk - out['all']).abs() > 0]
    assert bad.empty, f'grades do not add to the total:\n{bad}'
    return out


st_ = k12_pk(sqp('state'), ['Level'])
print(f'VA statewide 2025-26 (VDOE fall membership): K-12 {st_.k12.sum():,.0f}, pre-K {st_.pk.sum():,.0f}, total {st_["all"].sum():,.0f}')
div = k12_pk(sqp('divisions'), ['Division']).reset_index()
sch = sqp('schools')
sk = k12_pk(sch, ['Division', 'School']).reset_index()
sk['School'] = sk.School.str.strip()
ch = sk.merge(pd.DataFrame(CHARTERS, columns=['Division', 'School']), how='inner')
assert len(ch) == len(CHARTERS), f'charter schools not found: {set(CHARTERS) - set(zip(ch.Division, ch.School))}'
others = sk[sk.School.str.contains('charter', case=False) & ~sk.School.isin([c[1] for c in CHARTERS])]
if len(others):
    print('  schools named "charter" not in CHARTERS (check):', ', '.join(others.School))

# VDOE division numbers: the download form lists each division with its number as the option value
page = get(URL, raw(ST, 'sqp_download_page.html'), a.refresh).decode('utf-8', 'replace')
sel = re.search(r'name="divisions\[\]"[^>]*>(.*?)</select>', page, re.S).group(1)
num = {re.sub(r'\s+', ' ', n).strip(): v.zfill(3) for v, n in re.findall(r'<option value="(\d+)"[^>]*>([^<]*)', sel)}

df = pd.DataFrame({'state': ST, 'school_year': YEAR, 'state_dist_code': div.Division.map(num), 'district': div.Division,
                   'k12_total': div.k12.astype(int), 'prek': div.pk.astype(int)})
df['charter_k12'] = df.district.map(ch.groupby('Division').k12.sum()).fillna(0).astype(int)
df['k12_district_managed'] = df.k12_total - df.charter_k12
print(f'  charter K-12 in {(df.charter_k12 > 0).sum()} divisions: {df.charter_k12.sum():,}')
C = ccd_districts(ST)
df['leaid'] = df.state_dist_code.map(dict(zip(C.state_leaid.str.zfill(3), C.leaid)))
for _, r in df[df.leaid.isna()].iterrows():
    print(f'  not matched to NCES: {r.district} ({r.state_dist_code}), K-12 {r.k12_total:,}'
          + ('  <-- over 5,000' if r.k12_total > 5000 else ''))
df['source_url'] = URL + ' (POST: level=divisions, type=enrollment, indicators[]=fallMembership, year=current)'
write_state_enrollment(df, ST)
