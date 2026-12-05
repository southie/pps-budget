"""US Census Bureau, Annual Survey of School System Finances: every school district's revenue, spending, salaries and
benefits by function (thousands of dollars), for the latest fiscal years published.

Writes data/derived/census_finance_<FY>.csv (one row per district, renamed fields below) and keeps the Census files in
data/raw/census/. FY2024 is school year 2023-24. Field names follow the Census's file layout (school<YY>doc.docx,
saved beside the data): checked here by the salaries by function summing to within 3% of total salaries for PPS.

    python tools/fetch_census_finance.py [--years 2024,2023] [--refresh]
"""
import argparse, csv, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
from common import RAW, DERIVED, PPS_LEAID, get

BASE = 'https://www2.census.gov/programs-surveys/school-finances/tables/{y}/secondary-education-finance/'
FIELDS = {  # Census code: name used here
    'NCESID': 'leaid', 'NAME': 'census_name', 'STATE': 'census_state', 'V33': 'fall_membership', 'SCHLEV': 'school_level_code',
    'TOTALREV': 'rev_total', 'TFEDREV': 'rev_federal', 'TSTREV': 'rev_state', 'TLOCREV': 'rev_local', 'C14': 'rev_fed_title1',
    'TOTALEXP': 'exp_total', 'TCURELSC': 'exp_current', 'TCURINST': 'exp_instruction', 'TCURSSVC': 'exp_support',
    'E17': 'exp_pupil_support', 'E07': 'exp_instr_staff_support', 'E08': 'exp_general_admin', 'E09': 'exp_school_admin',
    'V40': 'exp_operations_maintenance', 'V45': 'exp_transportation', 'V90': 'exp_business_central_other',
    'V85': 'exp_support_nonspecified', 'TCUROTH': 'exp_other_current', 'E11': 'exp_food', 'TCAPOUT': 'exp_capital',
    'Z32': 'sal_total', 'Z33': 'sal_instruction', 'V11': 'sal_pupil_support', 'V13': 'sal_instr_staff_support',
    'V15': 'sal_general_admin', 'V17': 'sal_school_admin', 'V21': 'sal_operations_maintenance', 'V23': 'sal_transportation',
    'V37': 'sal_business_central_other', 'V29': 'sal_food',
    'Z34': 'ben_total', 'V10': 'ben_instruction', 'V12': 'ben_pupil_support', 'V14': 'ben_instr_staff_support',
    'V16': 'ben_general_admin', 'V18': 'ben_school_admin', 'V22': 'ben_operations_maintenance', 'V24': 'ben_transportation',
    'V38': 'ben_business_central_other', 'V30': 'ben_food',
}

ap = argparse.ArgumentParser()
ap.add_argument('--years', default='')
ap.add_argument('--refresh', action='store_true')
a = ap.parse_args()
years = [int(x) for x in a.years.split(',') if x]
if not years:  # the two latest published
    for y in range(2030, 2015, -1):
        try:
            get(BASE.format(y=y) + f'elsec{y % 100:02d}.xlsx', os.path.join(RAW, 'census', f'elsec{y % 100:02d}.xlsx'), a.refresh)
            years.append(y)
        except Exception:
            pass
        if len(years) == 2:
            break
for y in years:
    yy = f'{y % 100:02d}'
    x = os.path.join(RAW, 'census', f'elsec{yy}.xlsx')
    get(BASE.format(y=y) + f'elsec{yy}.xlsx', x, a.refresh)
    try:
        get(BASE.format(y=y) + f'school{yy}doc.docx', os.path.join(RAW, 'census', f'school{yy}doc.docx'), a.refresh)
    except Exception:
        print('  (no layout document found for', y, ')')
    df = pd.read_excel(x, dtype={'NCESID': str})
    df = df[[c for c in FIELDS if c in df.columns]].rename(columns=FIELDS)
    df['fiscal_year'] = y
    pps = df[df.leaid == PPS_LEAID].iloc[0]
    parts = sum(pps[c] for c in df.columns if c.startswith('sal_') and c != 'sal_total')
    assert abs(parts / pps.sal_total - 1) < 0.03, f'salary fields do not add up for PPS ({parts} vs {pps.sal_total})'
    out = os.path.join(DERIVED, f'census_finance_{y}.csv')
    df.to_csv(out, index=False, quoting=csv.QUOTE_MINIMAL, lineterminator='\n')
    print(f'FY{y} (school year {y - 1}-{yy}):', len(df), 'districts ->', out)
