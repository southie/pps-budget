"""Texas: every district's spending by function, object and organization (campus or district-wide), year-end actual
and adopted budget, from TEA's PEIMS financial data ("PEIMS Single File Financial Data Downloads",
https://tea.texas.gov/about-tea/state-funding/state-funding-reports-and-data/peims-single-file-financial-data-downloads).

Files (zipped CSV, one row per district x fund x fund year x function x object x organization x program intent):
  actual  "District 2024-2025 Financial Actual Data" (actget2025.csv): every fund
  budget  "District 2025-2026 Financial Budget Data" (budget2026.csv): the funds districts must budget, general fund
          (199 and other 1xx), food service (240) and debt service (599)
Charter schools are their own districts in separate files and aren't fetched here.

Codes (TEA's Financial Accountability System Resource Guide, FASRG):
  function  2 digits: 11 instruction ... 41 general administration, 51 maintenance, 52 security, 53 data processing,
            61 community services, 71 debt, 81 facilities, 91-99 payments to other governments (recapture, shared
            services arrangements, JJAEP, tax increment funds, appraisal districts)
  object    61xx payroll: 611x-613x salaries, wages and allowances; 614x benefits (including TRS on-behalf payments);
            62xx purchased and contracted services; 63xx supplies and materials; 64xx other operating; 65xx debt;
            66xx capital outlay (64-66 are 'other'). Rows with other objects (revenues 5xxx, balance sheet, other
            sources/uses 7xxx-8xxx) are dropped.
  organization (FIN_UNIT)  001-698 campuses ('school'); 699 summer school and 700-999 district-wide organizations
            ('central': 701 superintendent's office, 702 school board, 703 tax office, 720 direct and indirect costs,
            750-799 other administrative offices, 998 other, 999 undistributed)
  fund      1xx general fund; 2xx-4xx special revenue (federal, state, local grants; 240 food service); 5xx debt
            service; 6xx capital projects; 7xx proprietary and 8xx fiduciary funds are left out (internal service
            funds charge costs already counted in the governmental funds)

fund_scope is one of 'general fund', 'special revenue funds', 'debt service funds', 'capital projects funds'; summed
they are all governmental funds (the budget file has the first three only).

    python -I tools/fetch_state_finance_tx.py [--refresh]
"""
import argparse, io, os, sys, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
from common import RAW, DERIVED, get
from state_finance_common import write_outputs, summarize, leaid_map

TEA = 'https://tea.texas.gov'
SRC = {('actual', 2025): '/media/423221',   # District 2024-2025 Financial Actual Data (.zip)
       ('budget', 2026): '/data-reports/financial-reports/school-finance-reports-and-data/budget2026.zip'}
DIR = os.path.join(RAW, 'state_finance', 'TX')
PEERS = ['4832940', '4819650', '4808940', '4823640']   # North East, Fort Bend, Austin, Houston ISDs

FUNC = {  # FASRG function: (name, ERS category, note)
    '11': ('Instruction', 'school', 'teachers, aides, instructional materials; at district-wide organizations, school_on_central (itinerant and special program teachers)'),
    '12': ('Instructional Resources and Media Services', 'school', 'libraries and media; at district-wide organizations, school_on_central'),
    '13': ('Curriculum Development and Instructional Staff Development', 'shared_services',
           'curriculum writers, instructional coaches, professional development (debatable: central curriculum directors are L&M in ERS, coaches serve schools); in the summary\'s upper bound'),
    '21': ('Instructional Leadership', 'lm', 'directors and supervisors of instructional programs (special education, bilingual, curriculum directors) and their clerks: ERS academic leadership'),
    '23': ('School Leadership', 'school', "principals, assistant principals and their clerks; at district-wide organizations, school_on_central"),
    '31': ('Guidance, Counseling, and Evaluation Services', 'school', 'counselors, diagnosticians, psychologists (ERS places psychologists in shared services); at district-wide organizations, school_on_central'),
    '32': ('Social Work Services', 'school', 'social workers, attendance; at district-wide organizations, school_on_central'),
    '33': ('Health Services', 'school', 'nurses; at district-wide organizations, school_on_central'),
    '34': ('Student (Pupil) Transportation', 'operations', ''),
    '35': ('Food Services', 'operations', ''),
    '36': ('Extracurricular Activities', 'excluded', 'athletics and other activities: ERS excludes them'),
    '41': ('General Administration', 'lm', "superintendent, board, business office, HR, communications, legal, tax office"),
    '51': ('Facilities Maintenance and Operations', 'operations', ''),
    '52': ('Security and Monitoring Services', 'operations', 'ERS excludes security'),
    '53': ('Data Processing Services', 'shared_services', 'IT and data processing (ERS: help desk and tech support are shared services); in the summary\'s upper bound'),
    '61': ('Community Services', 'excluded', ''),
    '62': ('School District Administrative Support Services', 'excluded', 'used by education service centers'),
    '71': ('Debt Service', 'excluded', ''),
    '81': ('Facilities Acquisition and Construction', 'excluded', 'capital'),
    '91': ('Contracted Instructional Services Between Public Schools', 'excluded', 'recapture (Chapter 49 attendance credits) and tuition'),
    '92': ('Incremental Costs Associated with Chapter 49 Options', 'excluded', 'recapture'),
    '93': ('Payments Related to Shared Services Arrangements', 'excluded', 'payments to a fiscal agent'),
    '95': ('Payments to Juvenile Justice Alternative Education Programs', 'excluded', ''),
    '97': ('Payments to Tax Increment Fund', 'excluded', ''),
    '99': ('Other Intergovernmental Charges', 'excluded', 'appraisal district fees and similar'),
}
FUND = {'1': 'general fund', '2': 'special revenue funds', '3': 'special revenue funds', '4': 'special revenue funds',
        '5': 'debt service funds', '6': 'capital projects funds'}


def obj_group(o):
    if o[:2] == '61':
        return 'benefits' if o[:3] == '614' else 'salaries'
    return {'62': 'purchased_services', '63': 'supplies'}.get(o[:2], 'other')


ap = argparse.ArgumentParser()
ap.add_argument('--refresh', action='store_true')
a = ap.parse_args()

frames = []
for (basis, fy), rel in SRC.items():
    p = os.path.join(DIR, f'{basis}{fy}.zip')
    body = get(TEA + rel, p, a.refresh)
    if body[:2] != b'PK':
        raise SystemExit(f'TX {basis} {fy}: not a zip file (TEA may have moved it: see {TEA + rel})')
    with zipfile.ZipFile(p) as z:
        name = [n for n in z.namelist() if n.lower().endswith('.csv')][0]
        R = pd.read_csv(z.open(name), dtype=str)
    amt = 'ACTAMT' if basis == 'actual' else 'BUDGAMT'
    R['amount'] = pd.to_numeric(R[amt], errors='coerce').fillna(0.0)
    R = R[R.OBJECT.str[0] == '6']
    R = R[R.FUND.str[0].isin(list(FUND))]
    R['state_dist_code'] = R.DISTRICT.str.zfill(6)
    R['fund_scope'] = R.FUND.str[0].map(FUND)
    R['function_code'] = R.FUNCTION.str.zfill(2)
    R['object_group'] = R.OBJECT.map(obj_group)
    org = pd.to_numeric(R.FIN_UNIT, errors='coerce').fillna(999)
    R['program_or_location'] = (org <= 698).map({True: 'school', False: 'central'})
    k = ['state_dist_code', 'fund_scope', 'function_code', 'program_or_location']
    g = R.groupby(k + ['object_group']).amount.sum().reset_index()
    t = g.groupby(k).amount.sum().reset_index().assign(object_group='total')
    g = pd.concat([g, t])
    g['fiscal_year'], g['basis'] = fy, basis
    print(f'TX {basis} FY{fy}: ${R.amount.sum() / 1e9:,.2f}B (governmental funds, objects 61xx-66xx) in '
          f'{R.state_dist_code.nunique()} districts; campus share {R[R.program_or_location == "school"].amount.sum() / R.amount.sum():.1%}')
    frames.append(g)

F = pd.concat(frames)
M = leaid_map('TX')
F['leaid'] = F.state_dist_code.map(lambda c: M.get(c, (None, None))[0])
F['district'] = F.state_dist_code.map(lambda c: M.get(c, (None, 'TEA district ' + c))[1])
F['state'] = 'TX'
unknown = sorted(set(F.function_code) - set(FUNC))
if unknown:
    print('  functions not in FASRG list here (excluded):', unknown)
for c in unknown:
    FUNC[c] = ('Function ' + c, 'excluded', 'not in the FASRG list used here')
F['function_name'] = F.function_code.map(lambda c: FUNC[c][0])
X = pd.DataFrame([dict(state='TX', function_code=c, function_name=v[0], ers_category=v[1], note=v[2])
                  for c, v in FUNC.items() if c in set(F.function_code)])
F = write_outputs(F, X, 'TX')

E = pd.read_csv(os.path.join(DERIVED, 'state_enrollment', 'TX.csv'), dtype={'leaid': str})
ENR = dict(zip(E.leaid, E.k12_total))


def gf_and_location(g, lea):
    """General fund alone, and L&M by organization (campus vs district-wide), per 2025-26 K-12 student (TEA)."""
    t = g[g.object_group == 'total']
    lm = t[t.function_code.isin(['41', '21'])]
    n = ENR.get(lea)
    gf = lm[lm.fund_scope == 'general fund']
    camp = lm[lm.program_or_location == 'school'].amount.sum()
    print(f'      41+21 general fund ${gf.amount.sum() / 1e6:,.1f}M; at campuses (not counted as L&M) ${camp / 1e6:,.1f}M'
          + (f'; L&M (central) per TEA 2025-26 K-12 student ${lm[lm.program_or_location == "central"].amount.sum() / n:,.0f}' if n else ''))


print('\nPriority districts (CCD 2024-25 enrollment); L&M = functions 41 and 21 at district-wide organizations;'
      ' upper bound adds 13 and 53:')
summarize(F, X, 'TX', lm_high=('13', '53'), extra=gf_and_location, leaids=PEERS)
