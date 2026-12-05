"""Ohio: every traditional district's operating spending by the Expenditure Flow Model's (EFM) five areas, year-end
actual, from the Department of Education and Workforce's FY2025 District Profile Report ("Cupp report",
https://education.ohio.gov/Topics/Finance-and-Funding/School-Payment-Reports/District-Profile-Reports/FY2025-District-Profile-Report;
its "District Data" sheet). The Education Fiscal Data Project's FY2025 District Fiscal Benchmark Report is downloaded
too, to check the dollars.

The profile gives per-pupil spending (Enrolled ADM) in the EFM's areas, which this tool multiplies back to dollars;
the products equal the benchmark report's total EFM expenditure to the dollar:
  EFM-A  Administration: central office administration (USAS functions 2300-2399 board and executive administration,
         2410-2419, 2500-2599 fiscal and business, 2610, 2900-2990 central support services: planning, information
         services, staff/HR services, data processing) PLUS school-building administration (2420-2429, 2490:
         principals' offices). So it is an upper bound for ERS's Leadership & Management, by about the cost of
         principals' offices.
  EFM-B  Building operations: operations and maintenance, transportation, food service and other enterprise purchasing
  EFM-C  Staff support (professional development, instructional staff support)
  EFM-D  Pupil support (guidance, health, psychology, speech, social work, ...; and functions 4000-4990 extracurricular)
  EFM-E  Instruction
(EFM Handbook, sections 1.2-1.3.) The operating spending's object split (salaries, benefits, purchased services,
supplies, other) is published for the district as a whole only: written as memo rows under function_code 'OBJ-ALL'
(no 'total' row; don't add them to the areas).

fund_scope 'operating expenditures, all funds (EFM)': the EFM's own fund, object and function exclusions (capital,
debt, adult education, community services and pass-throughs are out). program_or_location 'all' (the EFM also splits
central office from school sites, but only the report card's spending files publish that: see
docs/finance-browser-recipe.md).

The profile also gives administrators' FTE and average salary (EMIS: school and central certificated administrators):
printed as a check on the administration dollars.

    python -I tools/fetch_state_finance_oh.py [--refresh]
"""
import argparse, os, sys, warnings
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
from common import RAW, get
from state_finance_common import write_outputs, summarize, leaid_map

PAGE = 'https://education.ohio.gov/getattachment/Topics/Finance-and-Funding/'
SRC = {2025: (PAGE + 'School-Payment-Reports/District-Profile-Reports/FY2025-District-Profile-Report/'
              'FY25-District-Profile-Report-Final-Revised-3-10-26-posted.xlsx.aspx?lang=en-US', 'FY25-District-Profile-Report.xlsx',
              PAGE + 'Finance-Data-and-Information/Education-Fiscal-Data-Project/fdp_FiscalBenchmarkReport_25-2.xlsx.aspx?lang=en-US',
              'fdp_FiscalBenchmarkReport_25-2.xlsx')}
DIR = os.path.join(RAW, 'state_finance', 'OH')
AREAS = {  # code: (profile column stem, name, ERS category, note)
    'EFM-A': ('Administrator', 'Administration (central office and school building)', 'lm',
              "upper bound: includes principals' offices (2420-2429, 2490) and central IT/data processing (ERS: shared services)"),
    'EFM-B': ('Building Operation', 'Building operations (maintenance, transportation, food)', 'operations', ''),
    'EFM-C': ('Staff Support', 'Staff support', 'school_on_central', 'professional development and instructional staff support'),
    'EFM-D': ('Pupil Support', 'Pupil support', 'school', 'guidance, health and related services; includes 4000-4990 extracurricular'),
    'EFM-E': ('Instructional', 'Instruction', 'school', ''),
    'OBJ-ALL': (None, 'All operating spending by object (memo: same dollars as the five areas)', 'excluded', 'memo rows; do not add'),
}
OBJS = {'Salaries': 'salaries', 'Fringe Benefits': 'benefits', 'Purchased Services': 'purchased_services',
        'Supplies & Materials': 'supplies', 'Other Expenses': 'other'}

ap = argparse.ArgumentParser()
ap.add_argument('--refresh', action='store_true')
a = ap.parse_args()
warnings.filterwarnings('ignore', module='openpyxl')

frames = []
for fy, (url, fn, burl, bfn) in SRC.items():
    yy = f'FY{fy % 100:02d}'
    p = os.path.join(DIR, fn); get(url, p, a.refresh)
    pb = os.path.join(DIR, bfn); get(burl, pb, a.refresh)
    P = pd.read_excel(p, sheet_name='District Data', dtype={'IRN': str})
    P = P[P.IRN.notna() & P.IRN.str.fullmatch(r'\d{6}')].copy()
    adm = P[f'Enrolled ADM {yy}']
    rows = []
    for code, (stem, name, cat, note) in AREAS.items():
        if stem:
            rows.append(pd.DataFrame({'state_dist_code': P.IRN, 'district': P.District.str.replace(r' \(\d{6}\).*$', '', regex=True),
                                      'function_code': code, 'object_group': 'total',
                                      'amount': P[f'{stem} Expenditure Per Pupil {yy}'] * adm}))
    tot = P[f'Total Operating Expenditure Per Pupil {yy}'] * adm
    for col, og in OBJS.items():
        rows.append(pd.DataFrame({'state_dist_code': P.IRN, 'district': P.District.str.replace(r' \(\d{6}\).*$', '', regex=True),
                                  'function_code': 'OBJ-ALL', 'object_group': og,
                                  'amount': P[f'{col} as % of Operating Expenditures {yy}'] * tot}))
    R = pd.concat(rows)
    R = R[R.amount.notna()]
    R['fiscal_year'] = fy
    # check: the five areas add up to the profile's total, which equals the benchmark report's EFM total expenditure
    areas = R[R.function_code != 'OBJ-ALL'].groupby('state_dist_code').amount.sum()
    Bm = pd.read_excel(pb, sheet_name='components', dtype={'DIST_IRN': str}).set_index('DIST_IRN')
    t = pd.Series(tot.values, index=P.IRN)
    assert (areas - t.reindex(areas.index)).abs().max() < 2, 'EFM areas do not add up to the total'
    both = t.index.intersection(Bm.index)
    d = (t[both] - pd.to_numeric(Bm.loc[both, 'TOTAL_EXPND'], errors='coerce')).abs()
    print(f'OH actual FY{fy}: ${t.sum() / 1e9:,.2f}B EFM operating spending in {len(P)} districts; '
          f'{(d < 100).sum()} of {len(both)} equal the benchmark report\'s total within $100')
    frames.append((R, P.set_index('IRN'), yy))

F = pd.concat([f[0] for f in frames])
M = leaid_map('OH')
F['leaid'] = F.state_dist_code.map(lambda c: M.get(c, (None, None))[0])
F['state'], F['basis'], F['program_or_location'] = 'OH', 'actual', 'all'
F['fund_scope'] = 'operating expenditures, all funds (EFM)'
F['function_name'] = F.function_code.map(lambda c: AREAS[c][1])
X = pd.DataFrame([dict(state='OH', function_code=c, function_name=v[1], ers_category=v[2], note=v[3]) for c, v in AREAS.items()])
F = write_outputs(F, X, 'OH')

R, P, yy = frames[-1]


def admins(g, lea):
    code = g.state_dist_code.iloc[0]
    r = P.loc[code]
    fte, sal = r[f'FTE Number of Administrators {yy}'], r[f"Administrators' Average Salary {yy}"]
    a_ = g[(g.function_code == 'EFM-A') & (g.object_group == 'total')].amount.sum()
    sh = r[f'Salaries as % of Operating Expenditures {yy}']
    print(f'      EMIS administrators (school and central): {fte:,.0f} FTE x ${sal:,.0f} = ${fte * sal / 1e6:,.1f}M; '
          f'EFM administration ${a_ / 1e6:,.1f}M, ${a_ / fte:,.0f} per administrator FTE; '
          f'administration salaries at the district\'s salary share ({sh:.0%}) about ${a_ * sh / 1e6:,.1f}M')


print('\nPriority districts (CCD 2024-25 enrollment; EFM administration is an upper bound for L&M, no object split by area):')
summarize(F, X, 'OH', extra=admins)
