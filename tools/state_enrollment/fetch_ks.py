"""Kansas: 2025-26 headcount enrollment by district (USD) and grade from KSDE Data Central's School Finance Reports
Warehouse ("Headcount Enrollment (Unaudited) - Public Districts"), with charter schools' K-12 from the Kansas K-12
Report Generator ("Headcount Enrollment (Unaudited) by Grade and Race/Ethnicity", totals by school).

Source and definitions
- Headcount on the September 20 count date (Monday, September 22, 2025), from districts' SO66 and Principal's
  Building Reports. Both reports are ASP.NET pages; the script posts their forms (HTML format) and parses the tables.
- District report columns: Pre-School with IEP, Pre-School-Aged At-Risk (3 and 4 years old), K, 1st-12th, Non-Graded,
  Pre-School without IEP. k12_total = K-12 plus Non-Graded (school-age students without a grade, mostly in virtual
  programs; KSDE counts them in the district total). prek = the four pre-school columns. Kansas has no transitional
  kindergarten. KSDE shows counts under 10 as "< 10": such a K-12 cell counts 5 (only small districts have them).
- KSDE's district rows include students in the district's virtual schools and charter schools.
- Kansas charter schools belong to a USD (K.S.A. 72-4206 et seq.). charter_k12 = K-12 of the charter schools on
  KSDE's 2025-26 list (CHARTERS below; https://www.ksde.gov/student-success/learning-alternatives/charter-schools),
  from the school-level report. That report masks a grade's total whenever any race cell is under 10, so a school's
  grade count is the sum of its six race/ethnicity columns (which add to the total where it is shown), with "<10"
  cells counted as 5. A listed charter missing from the school report stops the script.

    python -I tools/state_enrollment/fetch_ks.py [--refresh]
writes data/derived/state_enrollment/KS.csv (contract in tools/common.py write_state_enrollment)
"""
import argparse, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pandas as pd
from common import ccd_districts, write_state_enrollment
from se_util import raw, html_tables, AspNetForm

ST, YEAR, KSYEAR = 'KS', '2025-26', '2026'
SFR = 'https://datacentral.ksde.gov/school_finance_reports.aspx'
K12R = 'https://datacentral.ksde.gov/report_gen.aspx'
P = 'ctl00$MainContent$'
# (USD, building name as the school report spells it after "<district> - "): KSDE's charter schools, 2025-26
CHARTERS = [('D0210', 'Hugoton Learning Academy'), ('D0230', 'Insight School of Kansas'),
            ('D0400', 'Smoky Valley Virtual Charter School'), ('D0436', 'Caney Valley Charter Academy'),
            ('D0497', 'Lawrence Virtual School'), ('D0501', 'Hope Street Charter Academy'),
            ('D0504', 'Service Valley Charter Academy')]
GRADES = ['K', '1st', '2nd', '3rd', '4th', '5th', '6th', '7th', '8th', '9th', '10th', '11th', '12th']
PREK = ['Pre-SchoolWith IEP', 'Pre-School-Aged At- Risk (3years old)', 'Pre-School-Aged At- Risk (4years old)',
        '*Pre-SchoolWithoutIEP']

ap = argparse.ArgumentParser()
ap.add_argument('--refresh', action='store_true')
a = ap.parse_args()


def cached(name, fetch):
    path = raw(ST, name)
    if a.refresh or not os.path.exists(path):
        body = fetch()
        if b'<table' not in body.lower():
            raise RuntimeError(f'KSDE returned no report for {name}')
        with open(path, 'wb') as f:
            f.write(body)
    with open(path, encoding='utf-8', errors='replace') as f:
        return f.read()


def district_report():
    f = AspNetForm(SFR)
    f.post({P + 'rpt_format_btn_list': '4', P + 'ddReports': '9'}, P + 'ddReports')
    return f.post({P + 'rpt_format_btn_list': '4', P + 'ddReports': '9', P + 'ddProgramYear': KSYEAR,
                   P + 'btnDisplay': 'Display Report'})


def school_report():
    f = AspNetForm(K12R)
    v = {P + 'rpt_format_btn_list': '4', P + 'ddReports': '13'}
    f.post(v, P + 'ddReports')
    v[P + 'dd_data_group'] = '7'  # Totals by School - All Public, Private, and/or State Schools
    f.post(v, P + 'dd_data_group')
    return f.post({**v, P + 'dd_School_Type': 'D%', P + 'dd_School_Year': KSYEAR, P + 'btn_Run_Rpt': 'Display Report'})


def num(v, small=5):
    v = (v or '').replace(',', '').replace('*', '').strip()
    if v in ('', 'N/A'):
        return 0 if v == '' else float('nan')
    return small if v.startswith('<') else float(v)


# district table: header row starts with 'Org #'; data rows start with D####
page = cached(f'headcount_districts_{KSYEAR}.html', district_report)
assert '2025-2026' in page or KSYEAR in page
rows, hdr = [], None
for t in html_tables(page):
    for r in t:
        if r and r[0] == 'Org #':
            hdr = r
        elif hdr and r and re.fullmatch(r'D\d{4}', r[0]):
            rows.append(dict(zip(hdr, r)))
D = pd.DataFrame(rows).drop_duplicates('Org #')
missing = [c for c in GRADES + ['Non-Graded'] + PREK if c not in D.columns]
assert not missing, f'district report columns changed: {missing}'
for c in GRADES + ['Non-Graded'] + PREK:
    D[c] = D[c].map(num)
D['k12'] = D[GRADES + ['Non-Graded']].sum(axis=1)
D['pk'] = D[PREK].sum(axis=1)
print(f'KS statewide 2025-26 (KSDE headcount, {len(D)} USDs): K-12 {D.k12.sum():,.0f} (non-graded {D["Non-Graded"].sum():,.0f}), '
      f'pre-K {D.pk.sum():,.0f}')

# charter schools' K-12 from the school-level report (race columns; see docstring)
sp = cached(f'headcount_schools_{KSYEAR}.html', school_report)
RACE = slice(7, 13)  # WHITE, BLACK, HISPANIC, AMER. INDIAN, ASIAN, MULTI-ETHNIC
ch = {}
for t in html_tables(sp):
    for r in t:
        if len(r) >= 13 and re.fullmatch(r'D\d{4}', r[0]) and r[3] and r[3] != 'Total':
            for org, name in CHARTERS:
                if r[0] == org and r[1].split(' - ', 1)[-1].strip().lower() == name.lower():
                    if r[3] in ('Kindergarten', 'Nongraded') or re.fullmatch(r'\d+(st|nd|rd|th) Grade', r[3]):
                        allv = num(r[4])
                        ch[(org, name)] = ch.get((org, name), 0) + (allv if allv == allv and not r[4].startswith('<')
                                                                     else sum(num(x) for x in r[RACE]))
lost = [c for c in CHARTERS if c not in ch]
assert not lost, f'charter schools not found in the school report: {lost}'
for (org, name), v in ch.items():
    print(f'  charter {org} {name}: K-12 {v:,.0f}')

df = pd.DataFrame({'state': ST, 'school_year': YEAR, 'state_dist_code': D['Org #'], 'district': D['Organization Name'],
                   'k12_total': D.k12.round().astype(int), 'prek': D.pk.round().astype(int)})
chd = pd.Series(ch).groupby(level=0).sum()
df['charter_k12'] = df.state_dist_code.map(chd).fillna(0).round().astype(int)
df['k12_district_managed'] = df.k12_total - df.charter_k12
C = ccd_districts(ST)
df['leaid'] = df.state_dist_code.map(dict(zip(C.state_leaid, C.leaid)))
for _, r in df[df.leaid.isna()].iterrows():
    print(f'  not matched to NCES: {r.district} ({r.state_dist_code}), K-12 {r.k12_total:,}'
          + ('  <-- over 5,000' if r.k12_total > 5000 else ''))
df['source_url'] = SFR + ' (Headcount Enrollment (Unaudited) - Public Districts, 2025-2026)'
write_state_enrollment(df, ST)
