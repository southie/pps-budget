"""A page comparing Oregon districts' central (L&M) and school-based staffing from their budget books, with the PPS /
Salem-Keizer / Beaverton cluster pulled out, and every number traced to its sources.

Measures (budgeted FTE from each district's budget book, tools/fetch_or_budget_fte.py -> data/derived/or_budget_fte.csv):
  L&M FTE per 1,000 students          = FTE in L&M functions / enrollment x 1,000
  School-based FTE per 1,000 students = FTE in school functions / enrollment x 1,000
  School-based FTE per L&M FTE        = school-based FTE / L&M FTE

L&M functions (Oregon PBAM function codes; a sub-function such as 2321 counts as its function, 2320):
  narrow (default): 2310 board, 2320 executive administration, 2510 direction of business support, 2520 fiscal,
                    2610 direction of central support, 2640 staff services (HR), 2670 records management
  crosswalk:        every function data/ers/function_crosswalk_OR.csv calls lm: the narrow set plus 2190 direction of
                    student support, 2570 internal services, 2620 planning/research/evaluation, 2630 information
                    services, 2690 other central support
School-based: the crosswalk's school functions: instruction (1xxx except pre-K and extracurricular), student support
  (2110-2160), educational media (2220) and school administration (24xx), wherever the staff are budgeted.

Years: 2024-25 (default), 2025-26 and 2026-27. 2024-25 takes a book's nearest year where it gives no 2024-25 figure
(marked); later years only that year's figures. Enrollment: 2024-25 from CCD; 2025-26 from ODE's fall membership
(data/derived/state_enrollment/OR.csv, tools/state_enrollment/fetch_or.py); 2026-27 uses 2025-26 until ODE's 2026-27
count is fetched.

Funds: the General Fund by default (every book read but Corvallis's gives it); all funds where the book covers every
fund (PPS, Beaverton, Bend-La Pine, Medford, Reynolds, Corvallis). The year is the district's 2024-25 adopted (or
amended) budget, else the nearest year its book gives (the same choice as analysis/dollars_to_fte.py).

Enrollment: NCES Common Core of Data school directory, 2024-25 (Urban Institute Education Data Portal,
data/raw/ccd_schools_2024/41.json): students in the district's own schools, charters left out (as ERS counts).

    python -I analysis/build_or_comparison_page.py
writes docs/or-district-comparison/index.html (self-contained).
"""
import html, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools'))
import pandas as pd
from common import ROOT, RAW, DERIVED, URBAN
import fetch_or_budget_fte as OB

OUT = os.path.join(ROOT, 'docs', 'or-district-comparison')
os.makedirs(OUT, exist_ok=True)
FY = 2025   # the finance year the rest of the repository compares (2024-25): the page's default year
YEARS = [2025, 2026, 2027]
# 2024-25: the book's 2024-25 figure, else its nearest year (Hillsboro and North Clackamas give 2025-26 only), marked.
# Later years: that year's figure only; a district whose book doesn't give it is left out of that year.
FALLBACK = {2025: True, 2026: False, 2027: False}
SE = pd.read_csv(os.path.join(DERIVED, 'state_enrollment', 'OR.csv'), dtype={'leaid': str})
CLUSTER = ['pps', 'salem_keizer', 'beaverton']
NARROW = {'2310', '2320', '2510', '2520', '2610', '2640', '2670'}
VRANK = {'adopted': 0, 'amended': 0, 'actual': 0, 'budget': 1, 'approved': 1, 'proposed': 2}

# where each district's book was found (the URLs are in tools/fetch_or_budget_fte.py's DOCS)
FOUND = {
    'pps': "PPS board meeting attachment on BoardBook (www.pps.net answers scripts with 403)",
    'beaverton': "Budget Committee packet of May 13, 2025 on BoardBook",
    'medford': "Budget Committee packet of April 17, 2025 on BoardBook",
    'corvallis': "Google Drive link on the district's business services page",
    'redmond': "District file host (files.smartsites.parentsquare.com)",
    'reynolds': "District file host (files.smartsites.parentsquare.com)",
    'salem_keizer': "District file host (resources.finalsite.net), linked from an archived copy of the district's budget page",
    'hillsboro': "District file host (resources.finalsite.net), linked from an archived copy of the district's budget page",
    'bend_lapine': "Wayback Machine copy of the PDF on the district's site",
    'north_clackamas': "District file host (resources.finalsite.net), linked from an archived copy of the district's budget page",
    'tigard_tualatin': "Google Drive link from an archived copy of the district's budget page",
    'springfield': "District file host (resources.finalsite.net), linked from an archived copy of the district's budget page",
    'greater_albany': "District file host (resources.finalsite.net), linked from an archived copy of the district's budget page",
    'lake_oswego': "District file host (resources.finalsite.net), linked from an archived copy of the district's budget page",
    'west_linn_wilsonville': "District file host (resources.finalsite.net), linked from an archived copy of the district's budget page",
    'oregon_city': "Wayback Machine copy of the PDF on the district's Squarespace site (2025-26 book not found)",
}
# books whose source differs from the district's other books
DOC_FOUND = {
    ('pps', 'proposed_2026_27_vol1.pdf'): "PPS's Annual Budgets page (its file host, resources.finalsite.net; also on BoardBook). PPS posted no 2026-27 adopted book; the "
                                          "board adopted the budget unchanged from this proposed book on June 23, 2026 "
                                          "(Resolution 7326; Adopted Budget Memo, BoardBook file 3991127; the two amendments "
                                          "that passed, a travel freeze and an AI pause, change no positions), so its "
                                          "2026-27 figures are the adopted ones. It also prints the 2025-26 adopted FTE",
    ('beaverton', 'adopted_2026_27.pdf'): "District file host (resources.finalsite.net)",
    ('oregon_city', 'adopted_2025_26.pdf'): "District file host (files-backend.assets.thrillshare.com), linked from ocsd62.org",
    ('oregon_city', 'adopted_2026_27.pdf'): "District file host (files-backend.assets.thrillshare.com), linked from ocsd62.org",
    ('salem_keizer', 'adopted_2026_27.pdf'): "District file host (resources.finalsite.net), found by web search",
    ('greater_albany', 'adopted_2026_27.pdf'): "District file host (resources.finalsite.net), found by web search",
    ('medford', 'approved_2026_27.pdf'): "June 18, 2026 adoption meeting on BoardBook (approved budget; no adopted book "
                                          "posted, and the adoption resolution's total equals the approved total)",
    ('corvallis', 'adopted_2026_27.pdf'): "Google Drive link on the district's business services page",
    ('tigard_tualatin', 'adopted_2026_27.pdf'): "Google Drive link from an archived copy (November 2026) of the district's budget page",
}
SHORT = {'pps': 'Portland (PPS)', 'salem_keizer': 'Salem-Keizer', 'beaverton': 'Beaverton', 'hillsboro': 'Hillsboro',
         'bend_lapine': 'Bend-La Pine', 'north_clackamas': 'North Clackamas', 'medford': 'Medford',
         'tigard_tualatin': 'Tigard-Tualatin', 'greater_albany': 'Greater Albany', 'west_linn_wilsonville': 'West Linn-Wilsonville',
         'springfield': 'Springfield', 'reynolds': 'Reynolds', 'lake_oswego': 'Lake Oswego', 'oregon_city': 'Oregon City',
         'redmond': 'Redmond', 'corvallis': 'Corvallis'}

X = pd.read_csv(os.path.join(ROOT, 'data', 'ers', 'function_crosswalk_OR.csv'), dtype=str)
FNAME = dict(zip(X.function_code, X.function_name))
B = pd.read_csv(os.path.join(DERIVED, 'or_budget_fte.csv'), dtype={'leaid': str, 'function_code': str})
B = B[B.version.isin(list(VRANK))]
VIEWS = {'all': lambda b: b[b.scope == 'all funds'],
         'gf': lambda b: b[(b.scope == 'general fund') | b.fund.fillna('').str.match(r'(?i)(general fund|100 )')]}
DOCMETA = {(d['slug'], d['file']): d for d in OB.DOCS}


def fname(code, parsed):
    if code in FNAME:
        return FNAME[code]
    parent = FNAME.get(code[:3] + '0')
    p = (parsed or '').strip()
    return (p + ' (sub-function of ' + code[:3] + '0' + (' ' + parent if parent else '') + ')') if p else \
           ('sub-function of ' + code[:3] + '0' + (' ' + parent if parent else ''))


# ---------- enrollment from the school directory ----------
S = pd.DataFrame(json.load(open(os.path.join(RAW, 'ccd_schools_2024', '41.json'), encoding='utf-8')))
S['enrollment'] = pd.to_numeric(S.enrollment, errors='coerce')
TYPE = {1: 'regular', 2: 'special education', 3: 'vocational', 4: 'alternative'}

def pick(b, year):
    """One book's figures for a year: nearest year; adopted, amended or actual first; at a tie the book whose own year
    it is (a later book's prior-year column next)."""
    own = b.document.str.extract(r'(\d{4})_(\d{2})')[0].astype(float) + 1
    b = b.assign(gap=(b.fiscal_year - year).abs(), vr=b.version.map(VRANK), act=(b.version == 'actual'),
                 own=(own != b.fiscal_year), later=-own)
    best = b.sort_values(['gap', 'vr', 'act', 'own', 'later', 'fiscal_year']).iloc[0]
    return b[(b.fiscal_year == best.fiscal_year) & (b.version == best.version) & (b.document == best.document)], best


districts = []
for slug, (name, leaid) in OB.DISTRICTS.items():
    s = S[S.leaid == leaid]
    schools = []
    for _, r in s.sort_values('school_name').iterrows():
        if not (r.enrollment > 0):
            continue
        counted = r.charter != 1
        schools.append(dict(name=r.school_name, type=TYPE.get(r.school_type, str(r.school_type)), charter=bool(r.charter == 1),
                            enr=int(r.enrollment), counted=bool(counted),
                            regular=bool(r.school_type == 1 and r.charter != 1 and r.virtual not in (1, 2))))
    enr = sum(x['enr'] for x in schools if x['counted'])
    se = SE[SE.leaid == leaid]
    enr_by, enr_src = {2025: enr}, {2025: dict(label='NCES Common Core of Data school directory, 2024-25 (October 1, 2024)',
                                              url=f'{URBAN}/schools/ccd/directory/2024/?leaid={leaid}', year='2024-25')}
    if len(se):
        r0 = se.iloc[0]
        for y in (2026, 2027):
            enr_by[y] = int(r0.k12_district_managed)
            enr_src[y] = dict(label=f'ODE Fall Membership Report {r0.school_year} (October 1 count; district-run schools, charters '
                                    f'left out; K-12 {int(r0.k12_total):,}, charters {int(r0.charter_k12):,})'
                                    + ('' if y == 2026 else ': the 2026-27 count is not used yet, so 2026-27 uses 2025-26 enrollment'),
                              url=r0.source_url, year=r0.school_year)
    d = dict(slug=slug, name=SHORT.get(slug, name), lea=name, leaid=leaid, cluster=slug in CLUSTER, enr=enr, enr_ccd=enr,
             enr_by=enr_by, enr_src=enr_src,
             schools_counted=sum(x['counted'] for x in schools), schools_regular=sum(x['regular'] for x in schools),
             charter_enr=sum(x['enr'] for x in schools if x['charter']), school_list=schools,
             enr_url=f'{URBAN}/schools/ccd/directory/2024/?leaid={leaid}', found=FOUND.get(slug, ''), by_year={})
    b0 = B[B.slug == slug]
    for year in YEARS:
      d['by_year'][year] = {}
      for v, view in VIEWS.items():
        b = view(b0)
        if not FALLBACK[year]:
            b = b[b.fiscal_year == year]
        if b.empty:
            continue
        b, best = pick(b, year)
        meta = DOCMETA.get((slug, best.document), {})
        rows = []
        for _, r in b.iterrows():
            code = r.function_code
            parent = code[:3] + '0'
            rows.append(dict(code=code, name=fname(code, r.function_name if isinstance(r.function_name, str) else ''),
                             fund=r.fund if isinstance(r.fund, str) else '', fte=round(float(r.fte), 2), page=int(r.page),
                             cat=r.ers_category if isinstance(r.ers_category, str) else '',
                             narrow=bool(r.ers_category == 'lm' and (code in NARROW or parent in NARROW))))
        d['by_year'][year][v] = dict(fy=int(best.fiscal_year), version=best.version, doc=best.document,
                                     url=meta.get('url') or '', scope=best.scope, rows=rows,
                                     found=DOC_FOUND.get((slug, best.document), FOUND.get(slug, '')))
    d['state'] = 'OR'
    districts.append(d)

# ---------- Washington districts (an option on the page): staff FTE by activity from OSPI's S-275 ----------
# The S-275 records each assignment's activity, Washington's counterpart of Oregon's budget functions, so staff can be
# counted the same way: narrow L&M = activities 11 Board, 12 Superintendent's Office, 13 Business Office, 14 Human
# Resources (Oregon 2310, 2320, 2510/2520, 2640); the crosswalk adds 15 Public Relations and 21 Supervision
# (Instruction) (roughly Oregon 2630 and 2190); school-based = 22-27 (learning resources, principal's office, guidance,
# pupil management, health and related services, teaching). These are actual staff on the October 1 count (all
# assignments, base-contract FTE), not budgets; 2024-25 is the final file, 2025-26 the preliminary one, and there is no
# 2026-27 file yet, so the 2026-27 view shows 2025-26 (marked). Washington's General Fund carries its federal and state
# grants, so the S-275 count serves for both the General Fund and all-funds views. Districts over 15,000 students.
WA_MIN = 15000
OB_EXCL = {'28', '58', '91'}   # extracurricular, remote learning operations, public activities: excluded; other activities operations
WA_ACT = {'11': ('lm', True), '12': ('lm', True), '13': ('lm', True), '14': ('lm', True), '15': ('lm', False), '21': ('lm', False),
          **{a: ('school', False) for a in ('22', '23', '24', '25', '26', '27')},
          **{a: ('shared_services', False) for a in ('31', '32', '33', '34', '72', '73', '74')}}
WA_ACT_NAME = {'11': 'Board of Directors', '12': "Superintendent's Office", '13': 'Business Office', '14': 'Human Resources',
               '15': 'Public Relations', '21': 'Supervision (Instruction)', '22': 'Learning Resources', '23': "Principal's Office",
               '24': 'Guidance and Counseling', '25': 'Pupil Management', '26': 'Health/Related Services', '27': 'Teaching',
               '31': 'Instructional Professional Development', '32': 'Instructional Technology', '33': 'Curriculum',
               '34': 'Professional Learning (State)', '72': 'Information Systems', '73': 'Printing', '74': 'Warehousing and Distribution'}
WS = pd.read_csv(os.path.join(DERIVED, 'state_salaries', 'WA.csv'), dtype={'leaid': str})
WS = WS[(WS.salary_basis == 'base') & WS.leaid.notna()]
WS['act'] = WS.job_class.str[:2]
WE = pd.read_csv(os.path.join(DERIVED, 'state_enrollment', 'WA.csv'), dtype={'leaid': str})
SW = pd.DataFrame(json.load(open(os.path.join(RAW, 'ccd_schools_2024', '53.json'), encoding='utf-8')))
SW['enrollment'] = pd.to_numeric(SW.enrollment, errors='coerce')
S275_URL = 'https://ospi.k12.wa.us/safs-data-files'
for leaid, g in WS.groupby('leaid'):
    s = SW[SW.leaid == leaid]
    schools = [dict(name=r.school_name, type=TYPE.get(r.school_type, str(r.school_type)), charter=bool(r.charter == 1), enr=int(r.enrollment),
                    counted=bool(r.charter != 1), regular=bool(r.school_type == 1 and r.charter != 1 and r.virtual not in (1, 2)))
               for _, r in s.sort_values('school_name').iterrows() if r.enrollment > 0]
    enr = sum(x['enr'] for x in schools if x['counted'])
    if enr < WA_MIN:
        continue
    lea = g.district.iloc[0]
    short = lea.replace(' School District No. 1', '').replace(' School District', '').replace(' (Clark)', '') + ' (WA)'
    enr_by = {2025: enr}
    enr_src = {2025: dict(label='NCES Common Core of Data school directory, 2024-25 (October 1, 2024)',
                          url=f'{URBAN}/schools/ccd/directory/2024/?leaid={leaid}', year='2024-25')}
    we = WE[WE.leaid == leaid]
    if len(we):
        r0 = we.iloc[0]
        for y in (2026, 2027):
            enr_by[y] = int(r0.k12_district_managed)
            enr_src[y] = dict(label=f'OSPI enrollment {r0.school_year} (district-run schools, charters left out; K-12 {int(r0.k12_total):,})'
                                    + ('' if y == 2026 else ': 2026-27 uses 2025-26 enrollment, as the staff count is 2025-26'),
                              url=r0.source_url, year=r0.school_year)
    d = dict(slug='wa_' + leaid, name=short, lea=lea, leaid=leaid, state='WA', cluster=False, enr=enr, enr_ccd=enr, enr_by=enr_by,
             enr_src=enr_src, schools_counted=sum(x['counted'] for x in schools), schools_regular=sum(x['regular'] for x in schools),
             charter_enr=sum(x['enr'] for x in schools if x['charter']), school_list=schools,
             enr_url=f'{URBAN}/schools/ccd/directory/2024/?leaid={leaid}',
             found="OSPI S-275 Personnel Database (staff by assignment, activity and building)", by_year={})
    for year in YEARS:
        have = sorted(g.school_year.unique())
        fy = year if year in have else max(have)   # 2026-27: no file yet, the latest (2025-26) marked
        h = g[g.school_year == fy]
        rows = []
        for act, x in h.groupby('act'):
            cat, nar = WA_ACT.get(act, ('excluded' if act in OB_EXCL else 'operations', False))
            rows.append(dict(code='WA' + act, name=WA_ACT_NAME.get(act, f'activity {act}'), fund='', fte=round(float(x.fte.sum()), 2),
                             page=None, cat=cat, narrow=nar))
        ver = 'S-275 final' if fy == 2025 else 'S-275 preliminary'
        view = dict(fy=int(fy), version=ver, doc=f'S-275 Personnel Database {fy - 1}-{str(fy)[2:]} ({"final" if fy == 2025 else "preliminary"})',
                    url=S275_URL, scope='all funds', rows=rows, found=d['found'], wa=True)
        d['by_year'][year] = {'gf': view, 'all': view}
    districts.append(d)

districts.sort(key=lambda d: -d['enr'])

# ---------- PPS 2027-28 proposed reductions applied to its 2026-27 adopted budget (an estimate) ----------
# data/pps/budget_2027_28_reductions.json: the superintendent's October 20, 2026 report (targets by area, enrollment) and
# the November 2, 2026 press conference (top-line FTE). On the page a slider sets the share of the ~170 central FTE cut
# that falls in the crosswalk's L&M functions; its default is last year's split (the L&M share of PPS's 2025-26 to
# 2026-27 FTE cut in L&M, shared-services and operations functions, computed in the page from the two years' rows), and
# the narrow definition takes the narrow functions' share of last year's L&M cut. The dollar check (central office
# target / PPS's cost per L&M FTE, as analysis/build_fte_table_page.py does for ERS's measure) is shown in the drill-down.
P28 = json.load(open(os.path.join(ROOT, 'data', 'pps', 'budget_2027_28_reductions.json'), encoding='utf-8'))
E = json.load(open(os.path.join(ROOT, 'data', 'ers', 'ers_budget_benchmarking_fall_2026.json'), encoding='utf-8'))
R28 = P28['pps_rates_2026_27']
LOAD = R28['payroll_costs_thousands'] / sum(R28['salaries_thousands'].values())
RATE = {t: R28['salaries_thousands'][t] / R28['fte'][t] * 1000 * (1 + LOAD) for t in R28['fte']}
s13 = E['slide13_lm_position_type_shares']
M13 = {k: dict(zip(s13['columns'], s13[k]))['Portland 2026']
       for k in ('exec_director', 'coordinator_manager', 'individual_contributor', 'sec_clerk_other_admin')}
LM_RATE = (M13['exec_director'] * RATE['administrator'] + (M13['coordinator_manager'] + M13['individual_contributor']) * RATE['nonrep']
           + M13['sec_clerk_other_admin'] * RATE['classified'])
T28, TL28 = P28['reduction_targets'], P28['top_line_fte']
scen = dict(enr_factor=P28['enrollment_admr']['2027-28'] / P28['enrollment_admr']['2026-27'],
            admr=P28['enrollment_admr'], school_cut=TL28['school_based'],
            total_cut=TL28['total'], central_cut=TL28['central_office'], central_target=T28['central_office'],
            operations_target=T28['operations'], total_target=P28['reduction_target_total'], lm_rate=LM_RATE, load=LOAD,
            source=P28['source'], top_source=TL28['source'],
            report_url='https://meetings.boardbook.org/Documents/DownloadPDF/14581905?org=915')

# ---------- how L&M scales with enrollment and schools (for the size-adjusted average) ----------
# log(L&M FTE) = state effect + a log(enrollment) + b log(regular schools), fitted on every district over 5,000 students in
# the states whose staffing files give ERS-style L&M FTE (data/derived/ers_style_staffing.csv, latest year; enrollment and
# schools from data/derived/district_profiles.csv). Oregon has no staffing file, so the page applies a and b to Oregon
# and sets the level so that the districts in view average 1 (geometric mean of L&M / adjusted average).
import numpy as np
ST = pd.read_csv(os.path.join(DERIVED, 'ers_style_staffing.csv'), dtype={'leaid': str})
PR = pd.read_csv(os.path.join(DERIVED, 'district_profiles.csv'), dtype={'leaid': str}, low_memory=False)
PR['enr'] = PR.enrollment_k12_district_managed.fillna(PR.enrollment_district_managed)
FIT_STATES = ['WA', 'MA', 'OK', 'MI', 'WI']
fd = pd.concat([g[g.school_year == g.school_year.max()] for st_, g in ST[ST.state.isin(FIT_STATES)].groupby('state')])
fd = fd.merge(PR[['leaid', 'enr', 'regular_schools']], on='leaid')
fd = fd[(fd.lm > 0) & (fd.enr > 5000) & (fd.regular_schools > 0)]
Xf = np.column_stack([np.log(fd.enr), np.log(fd.regular_schools), pd.get_dummies(fd.state).astype(float).values])
yf = np.log(fd.lm)
bf, *_ = np.linalg.lstsq(Xf, yf, rcond=None)
r2 = 1 - ((yf - Xf @ bf) ** 2).sum() / ((yf - yf.mean()) ** 2).sum()
scale = dict(a=round(float(bf[0]), 3), b=round(float(bf[1]), 3), n=int(len(fd)), r2=round(float(r2), 3),
             states={k: int(v) for k, v in fd.groupby('state').size().items()},
             years={k: f"{int(v) - 1}-{str(int(v))[2:]}" for k, v in fd.groupby('state').school_year.max().items()})
print('scaling fit:', scale)

# ---------- L&M cost breakdown: ODE's 2024-25 actual spending (all districts' year-end ledgers) ----------
# data/raw/state_finance/OR/2024-25 Actual Expenditure Data.csv (tools/fetch_state_finance_or.py): governmental funds
# (100-499), less object 690 (grant indirect charges), in the crosswalk's L&M functions (sub-functions to their function),
# by function and object: 111 licensed, 112 classified, 113 administrators, 114 managerial/confidential and other 1xx
# salaries; 210 PERS; 220 Social Security, 230 other required payroll, 240 contractual benefits, 270 post-retirement
# health; 3xx purchased services; 4xx supplies; 5xx-7xx other. Each row keeps function and object for the drill-down.
ODE_FILE = '2024-25 Actual Expenditure Data.csv'
ODE_URL = ('https://www.oregon.gov/ode/schools-and-districts/FiscalTransparency/Documents/Act%20Rev%20%26%20Act%20Exp/'
           + ODE_FILE.replace(' ', '%20'))
OD = pd.read_csv(os.path.join(RAW, 'state_finance', 'OR', ODE_FILE), dtype=str)
OD['amt'] = pd.to_numeric(OD.ActualExpAmt, errors='coerce').fillna(0.0)
OD = OD[OD.FundCd.str[0].isin(list('1234')) & (OD.ObjectCd != '690')]
OD['fn'] = OD.FunctionCd.str.strip()
OD['fn4'] = OD.fn.where(OD.fn.isin(X.function_code), OD.fn.str[:3] + '0')
OD['cat'] = OD.fn4.map(dict(zip(X.function_code, X.ers_category)))
ODMAP = pd.read_csv(os.path.join(DERIVED, 'state_finance', 'OR.csv'), dtype={'leaid': str, 'state_dist_code': str},
                    usecols=['leaid', 'state_dist_code']).drop_duplicates()
ODMAP = dict(zip(ODMAP.state_dist_code.str.lstrip('0'), ODMAP.leaid))
OD['leaid'] = OD.Institution_ID.str.strip().str.lstrip('0').map(ODMAP)
OD['obj'] = OD.ObjectCd.str.strip()
OD['og'] = OD.obj.map(lambda o: {'111': 'lic', '112': 'cls', '113': 'adm', '114': 'mgr', '210': 'pers'}.get(o) or
                      ('sal' if o[0] == '1' else 'ben' if o[0] == '2' else 'svc' if o[0] == '3' else 'sup' if o[0] == '4' else 'oth'))
# PERS as a share of salaries by function, every function (all governmental funds): salaries (100 series) and PERS (210)
_ps = OD[OD.obj.str[0].eq('1') | OD.obj.eq('210')].assign(k=lambda x: x.obj.str[0].map({'1': 'sal', '2': 'pers'}))
PERS_BY = {lea: g.pivot_table(index=['fn4', 'cat'], columns='k', values='amt', aggfunc='sum', fill_value=0.0).reset_index()
           for lea, g in _ps.groupby('leaid')}
OD = OD[OD.cat == 'lm']
cost_by = {lea: g.groupby(['fn4', 'obj', 'og']).amt.sum().round(0).reset_index() for lea, g in OD.groupby('leaid')}
for d in districts:
    g = cost_by.get(d['leaid']) if d.get('state') == 'OR' else None
    if g is not None and len(g):
        d['cost'] = dict(year='2024-25 actual', rows=[dict(fn=r.fn4, obj=r.obj, og=r.og, amt=float(r.amt),
                                                          narrow=r.fn4 in NARROW) for r in g.itertuples() if r.amt])
OBJ_NAMES = {o: n for o, n in zip(OD.obj, OD.ObjectDesc.str.strip())}
for d in districts:
    g = PERS_BY.get(d['leaid']) if d.get('state') == 'OR' else None
    if g is not None and len(g):
        for c in ('sal', 'pers'):
            if c not in g:
                g[c] = 0.0
        d['pers'] = dict(rows=[dict(fn=r.fn4, cat=r.cat if isinstance(r.cat, str) else 'other', narrow=r.fn4 in NARROW,
                                    sal=float(round(r.sal)), pers=float(round(r.pers))) for r in g.itertuples() if round(r.sal) or round(r.pers)])
# PPS's and Hillsboro's non-staff L&M dollars: their 2024-25 actual spending (ODE) by function and object, General Fund and all governmental
# funds, in place of an estimate on the budget (their books don't cross function with object)
NS_ACTUAL = {'pps', 'hillsboro'}
for d in districts:
    if d.get('slug') in NS_ACTUAL and d['leaid'] in cost_by:
        g = OD[OD.leaid == d['leaid']].assign(t=lambda x: x.obj.str[0].map({'1': 'staff', '2': 'staff', '3': 'svc', '4': 'sup', '5': 'cap'}).fillna('oth'),
                                              gf=lambda x: x.FundCd.str.strip() == '100')
        d['nsact'] = dict(year='2024-25 actual', **{v: [dict(fn=r.fn4, obj=r.obj, t=r.t, narrow=r.fn4 in NARROW, amt=float(round(r.amt)))
                                                       for r in h.groupby(['fn4', 'obj', 't']).amt.sum().reset_index().itertuples() if round(r.amt)]
                                                   for v, h in (('gf', g[g.gf]), ('all', g))})

# ---------- Budgeted L&M dollars by function: the same books' expenditure-by-function tables ----------
# tools/fetch_or_budget_dollars.py -> data/derived/or_budget_dollars.csv (every function line, in dollars). Same views
# and year rule as the FTE (General Fund or all funds; the selected year's adopted figure, nearest year for 2024-25).
# Kept: the L&M lines (crosswalk) and the total of functions 1000-4999 (instruction, support services, enterprise and
# community, facilities), which leaves out debt service, transfers, contingency and reserves (5000-7000).
# Footnotes: large non-staff lines inside L&M functions, read by hand from a book's General Fund detail by function and
# object ("Major Object - Object" pages). Keyed by district and fiscal year of the figure; each item is a line in the
# dollar table's figure for that function.
DOL_NOTES = {
    'north_clackamas': dict(
        head='North Clackamas budgets large non-staff costs in two narrow L&M functions',
        text=('Staff Services (2640) holds one contracted-services line (object 390) that grew from $0.45 million (2022-23 actual) '
              'to $6.0 million (2024-25 actual) while the district\u2019s own pay for licensed substitutes (object 121, all General Fund '
              'functions) fell from $2.57 million to $0.21 million; the detail also has a line \u201c398 - Ess - Subs (Vacant Fte)\u201d '
              '(ESS is a substitute-staffing company). It is very likely the district\u2019s contract for substitute staff, booked '
              'centrally. The book does not name the contract, so this is an inference. The Office of the Superintendent (2321) '
              'holds computer hardware and software, which look like district-wide technology purchases. Neither is leadership and '
              'management staff: North Clackamas\u2019s L&M FTE per 1,000 students is not an outlier.'),
        years={
            2025: dict(doc='adopted_2025_26.pdf', pages=[43, 51], items=[
                ('2640', '390 Other Contracted Services', 4795896), ('2321', '470 Computer Software', 106650),
                ('2321', '480 Computer Hardware', 10290)]),
            2026: dict(doc='adopted_2026_27.pdf', pages=[43, 51], items=[
                ('2640', '390 Other Contracted Services', 7795896), ('2321', '470 Computer Software', 885500),
                ('2321', '480 Computer Hardware', 1504990)]),
            2027: dict(doc='adopted_2026_27.pdf', pages=[43, 51], items=[
                ('2640', '390 Other Contracted Services', 7795896), ('2321', '470 Computer Software', 209250),
                ('2321', '480 Computer Hardware', 1626990)]),
        }),
}
BD = pd.read_csv(os.path.join(DERIVED, 'or_budget_dollars.csv'), dtype={'leaid': str, 'function_code': str})
BD = BD[BD.version.isin(list(VRANK))]
# Salaries (100 series), benefits (200 series) and other objects in each L&M function line, from the books' function x
# object detail (tools/fetch_or_budget_objects.py: one reader per district in tools/or_objects/, each checked against the
# function totals). PPS's and Hillsboro's books print spending by function and by object only in separate tables, so
# their General Fund staff costs are estimated: each function's budget times that function's share of salaries and
# benefits in the district's 2024-25 actual General Fund spending (ODE; the district's L&M share where a function has no
# 2024-25 spending or the line is a credit).
OBJ = pd.read_csv(os.path.join(DERIVED, 'or_budget_objects.csv'), dtype={'function_code': str})
OBJK = ['slug', 'document', 'fiscal_year', 'version', 'scope', 'fund', 'function_code']
OBJS = {k: g.groupby('og').amount.sum().to_dict() for k, g in OBJ.groupby(OBJK)}
# non-staff object groups (tools/or_objects/_og.py): 300 purchased services, 400 supplies, 500 capital, 600 and up other;
# and each group's objects as the book prints them (3-digit objects where the reader sums object lines, else the major)
NS = ('svc', 'sup', 'cap', 'oth')
OBJD = {k: {t: {str(o): float(round(a)) for o, a in g[g.og == t].groupby('object').amount.sum().items() if round(a)} for t in NS}
        for k, g in OBJ.groupby(OBJK)}
STAFF_OG = {'lic', 'cls', 'adm', 'mgr', 'sal', 'pers', 'ben'}
_gf = OD[OD.FundCd.str.strip() == '100'].assign(staff=lambda x: x.og.isin(STAFF_OG), f3=lambda x: x.fn.str[:3] + '0',
                                                 t=lambda x: x.obj.str[0].map({'3': 'svc', '4': 'sup', '5': 'cap'}).fillna('oth'))
ODSH = {}
for lea, g in _gf.groupby('leaid'):
    tot = g.amt.sum()
    by = g.groupby('f3').apply(lambda x: (x[x.staff].amt.sum(), x.amt.sum()), include_groups=False)
    ns = g[~g.staff]
    # each function's non-staff dollars by type, as shares of the function's spending (staff share + these = 1)
    tf = {f: {t: float(a / by[f][1]) for t, a in h.groupby('t').amt.sum().items()} for f, h in ns.groupby('f3') if f in by and by[f][1] > 0}
    ODSH[lea] = dict(all=(g[g.staff].amt.sum() / tot) if tot > 0 else None,
                     fn={f: st_ / t_ for f, (st_, t_) in by.items() if t_ > 0},
                     tall={t: float(a / tot) for t, a in ns.groupby('t').amt.sum().items()} if tot > 0 else {}, tfn=tf)
for d in districts:
    if d.get('state') != 'OR':
        continue
    b0 = BD[BD.slug == d['slug']]
    d['dol'] = {}
    for year in YEARS:
        d['dol'][year] = {}
        for v, view in VIEWS.items():
            b = view(b0)
            if not FALLBACK[year]:
                b = b[b.fiscal_year == year]
            if b.empty:
                continue
            b, best = pick(b, year)
            meta = DOCMETA.get((d['slug'], best.document), {})
            lm = b[b.ers_category == 'lm']
            rows = []
            for r in lm.itertuples():
                if not r.amount:
                    continue
                o = OBJS.get((d['slug'], r.document, r.fiscal_year, r.version, r.scope, r.fund, r.function_code))
                row = dict(code=r.function_code, name=fname(r.function_code, ''), fund=r.fund if isinstance(r.fund, str) else '',
                           amt=float(r.amount), page=int(r.page),
                           narrow=bool(r.function_code in NARROW or r.function_code[:3] + '0' in NARROW))
                if o is not None:
                    k = (d['slug'], r.document, r.fiscal_year, r.version, r.scope, r.fund, r.function_code)
                    row.update(sal=float(o.get('sal', 0)), ben=float(o.get('ben', 0)), oth=float(sum(o.get(t, 0) for t in NS)),
                               ns={t: float(o.get(t, 0)) for t in NS}, objs=OBJD[k])
                rows.append(row)
            split = 'book' if rows and all('sal' in r for r in rows) else None
            sh = ODSH.get(d['leaid'])
            if split is None and v == 'gf' and sh and sh['all'] is not None:
                split = 'est'
                for row in rows:
                    f = row['code'][:3] + '0'
                    x = sh['fn'].get(f) if row['amt'] > 0 else None   # the function's share (sub-functions with it)
                    row['est'] = round(min(1.0, max(0.0, x if x is not None else sh['all'])), 4)
                    # non-staff by type: the function's 2024-25 mix (the district's L&M mix for a credit or a function with no 2024-25 spending)
                    tm = sh['tfn'].get(f) if x is not None else None
                    tm = tm if tm is not None else {t: v_ * (1 - row['est']) / max(1e-9, 1 - sh['all']) for t, v_ in sh['tall'].items()}
                    row['estns'] = {t: round(tm.get(t, 0.0), 4) for t in NS}
            elif split is None:
                for row in rows:
                    for k_ in ('sal', 'ben', 'oth', 'ns', 'objs'):
                        row.pop(k_, None)
            d['dol'][year][v] = dict(split=split,
                fy=int(best.fiscal_year), version=best.version, doc=best.document, url=meta.get('url') or '',
                found=DOC_FOUND.get((d['slug'], best.document), FOUND.get(d['slug'], '')),
                ops=float(round(b[b.function_code.str[0].isin(list('1234'))].amount.sum())),
                pages=sorted(int(x) for x in b.page.unique()), obj_pages=sorted(int(x) for x in OBJ[(OBJ.slug == d['slug']) & (OBJ.document == best.document)].page.unique()),
                rows=rows)

# how well the estimate does where the book gives the split: narrow L&M, General Fund, each district's latest year
EST_CHECK = []
for d in districts:
    if d.get('state') != 'OR' or d['leaid'] not in ODSH or ODSH[d['leaid']]['all'] is None:
        continue
    v = (d.get('dol') or {}).get(max(YEARS), {}).get('gf')
    if not v or v['split'] != 'book':
        continue
    rs = [r for r in v['rows'] if r['narrow']]
    sh = ODSH[d['leaid']]
    tot = sum(r['amt'] for r in rs)
    book = sum(r['sal'] + r['ben'] for r in rs)
    def share(r):
        x = sh['fn'].get(r['code'][:3] + '0') if r['amt'] > 0 else None
        return min(1, max(0, x if x is not None else sh['all']))
    est = sum(r['amt'] * share(r) for r in rs)
    if tot:
        EST_CHECK.append(dict(name=d['name'], book=round(float(book / tot), 4), est=round(float(est / tot), 4)))
print('estimate check (narrow, GF, 2026-27):', [(x['name'], x['book'], x['est']) for x in EST_CHECK])

data = dict(districts=districts, fy=FY, default_year=2027, years=YEARS, scen=scen, scale=scale, narrow=sorted(NARROW),
            ode_url=ODE_URL, ode_file=ODE_FILE, obj_names=OBJ_NAMES, dol_notes=DOL_NOTES, est_check=EST_CHECK,
            crosswalk=sorted(X[X.ers_category == 'lm'].function_code),
            school=sorted(X[X.ers_category == 'school'].function_code),
            fnames={k: v for k, v in FNAME.items()})

PAGE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Oregon district staffing comparison</title>
<style>
:root { --bg:#fff; --text:#1d1d1f; --muted:#5f6368; --line:#dadce0; --soft:#f4f6f8; --hl:#fff6e0; --link:#0b57d0;
  --bar:#9aa0a6; --wa:#7fb8b2; --pps:#c5221f; --sk:#1a73e8; --bsd:#188038; --avg:#e37400; --med:#7b1fa2; }
@media (prefers-color-scheme: dark) { :root { --bg:#16181b; --text:#e8eaed; --muted:#a0a4a8; --line:#3a3d41; --soft:#1f2226;
  --hl:#3a3220; --link:#8ab4f8; --bar:#5f6368; --wa:#3f7f78; --pps:#f28b82; --sk:#8ab4f8; --bsd:#81c995; --avg:#fdd663; --med:#d7aefb; } }
* { box-sizing:border-box; }
body { margin:0; background:var(--bg); color:var(--text); font:15px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif; }
main { max-width:1180px; margin:0 auto; padding:24px 16px 64px; }
h1 { font-size:1.6rem; margin:0 0 4px; } h2 { font-size:1.2rem; margin:36px 0 8px; } h3 { font-size:1.02rem; margin:18px 0 6px; }
p { margin:8px 0; } a { color:var(--link); }
.sub, .note { color:var(--muted); } .note { font-size:.9rem; }
.controls { position:sticky; top:0; z-index:5; background:var(--bg); border-bottom:1px solid var(--line); padding:10px 0;
  display:flex; flex-wrap:wrap; gap:10px 24px; align-items:center; }
.seg { display:inline-flex; border:1px solid var(--line); border-radius:8px; overflow:hidden; }
.seg button { border:0; background:var(--bg); color:var(--text); padding:5px 12px; font:inherit; font-size:.9rem; cursor:pointer; }
.seg button + button { border-left:1px solid var(--line); }
.seg button.on { background:var(--link); color:var(--bg); }
.tw { overflow-x:auto; border:1px solid var(--line); border-radius:8px; }
table { border-collapse:collapse; width:100%; font-variant-numeric:tabular-nums; }
th, td { padding:7px 10px; border-bottom:1px solid var(--line); text-align:right; white-space:nowrap; }
th:first-child, td:first-child { text-align:left; }
thead th { background:var(--soft); vertical-align:bottom; white-space:normal; cursor:pointer; }
#fntab thead th[title], #doltab thead th[title], #nstab thead th[title], #costtab thead th[title] { text-decoration:underline dotted; text-underline-offset:3px; text-decoration-color:var(--muted); }
tr.cl td, tr.cl th { background:var(--hl); }
tr.est td, tr.est th { font-style:italic; border-top:2px dashed var(--pps); }
.scenctl { display:flex; flex-wrap:wrap; gap:6px 14px; align-items:center; font-size:.9rem; }
.scenctl.off { opacity:.45; }
.slider { display:inline-flex; align-items:center; gap:6px; }
.slider input { width:140px; }
.slider output { font-variant-numeric:tabular-nums; min-width:9.5em; }
button.mini { font:inherit; font-size:.85rem; border:1px solid var(--line); background:var(--soft); color:var(--text); border-radius:6px; padding:2px 8px; cursor:pointer; }
tr.stat td, tr.stat th { background:var(--soft); font-weight:600; }
a.fn, a.cost, a.dol, a.ns, a.pers { color:var(--link); text-decoration:none; cursor:pointer; }
a.ast { color:var(--link); text-decoration:none; cursor:pointer; font-weight:700; padding:0 2px; }
#dolfoot p, #nsfoot p { font-size:13px; color:var(--muted); margin:6px 0 0; }
a.fn:hover, a.cost:hover, a.dol:hover, a.ns:hover, a.pers:hover { text-decoration:underline; text-underline-offset:3px; }
a.num { color:var(--link); text-decoration:none; cursor:pointer; border-radius:4px; padding:1px 3px; margin:-1px -3px; }
a.num:hover, a.num:focus-visible { background:var(--soft); text-decoration:underline; text-underline-offset:3px; }
.tag { display:inline-block; font-size:.75rem; color:var(--muted); border:1px solid var(--line); border-radius:999px; padding:0 6px; margin-left:4px; }
.charts { display:grid; grid-template-columns:repeat(auto-fit, minmax(min(540px, 100%), 1fr)); gap:16px; }
.chart { border:1px solid var(--line); border-radius:8px; padding:10px 12px; }
.chart svg { width:100%; height:auto; display:block; }
svg text { fill:var(--text); font:11px system-ui,sans-serif; }
svg .muted { fill:var(--muted); }
.legend { display:flex; flex-wrap:wrap; gap:6px 16px; font-size:.85rem; color:var(--muted); margin:6px 0 0; }
.sw { display:inline-block; width:12px; height:12px; border-radius:2px; vertical-align:-2px; margin-right:4px; }
.ln { display:inline-block; width:16px; border-top:2px dashed; vertical-align:middle; margin-right:4px; }
.cards { display:grid; grid-template-columns:repeat(auto-fit, minmax(min(300px, 100%), 1fr)); gap:12px; }
.card { border:1px solid var(--line); border-radius:8px; padding:12px 14px; }
.card h3 { margin:0 0 6px; }
.kv { display:flex; justify-content:space-between; gap:8px; border-bottom:1px dashed var(--line); padding:3px 0; font-variant-numeric:tabular-nums; }
.kv:last-child { border-bottom:0; }
dialog { width:min(1120px, calc(100vw - 24px)); max-height:calc(100vh - 40px); border:1px solid var(--line); border-radius:10px;
  background:var(--bg); color:var(--text); padding:0; }
dialog::backdrop { background:rgba(0,0,0,.45); }
dialog table { font-size:.86rem; }
dialog th, dialog td { white-space:normal; padding:5px 7px; overflow-wrap:anywhere; }
dialog td:not(:first-child), dialog th:not(:first-child) { overflow-wrap:normal; }
dialog thead th { font-size:.8rem; }
@media (max-width: 640px) {   /* wide popup tables become one block per row, each value labelled */
  table.stack thead { display:none; }
  table.stack tr { display:block; border-bottom:2px solid var(--line); padding:4px 0; }
  table.stack td { display:flex; justify-content:space-between; gap:12px; border:0; padding:2px 6px; text-align:right; }
  table.stack td::before { content:attr(data-label); color:var(--muted); text-align:left; }
}
.dh { position:sticky; top:0; background:var(--bg); display:flex; justify-content:space-between; align-items:center; gap:12px;
  padding:12px 16px; border-bottom:1px solid var(--line); }
.dh h2 { margin:0; font-size:1.1rem; }
.dh button { font:inherit; border:1px solid var(--line); background:var(--soft); color:var(--text); border-radius:6px; padding:3px 10px; cursor:pointer; }
.db { padding:12px 16px 20px; }
.f { font-family:ui-monospace,Consolas,monospace; font-size:.92em; background:var(--soft); padding:1px 6px; border-radius:4px; }
.calc { border-left:4px solid var(--link); background:var(--soft); padding:8px 12px; border-radius:6px; margin:8px 0; }
td.in { font-weight:600; } tr.out td { color:var(--muted); }
ul.src { padding-left:18px; } ul.src li { margin:4px 0; overflow-wrap:anywhere; }
</style>
</head>
<body>
<main>
<h1>Oregon district staffing: central leadership & management against school-based staff</h1>
<p class="sub">Budgeted FTE by function from 16 Oregon districts' budget books (Washington’s large districts as an option, from their staff file), for 2024-25, 2025-26 or 2026-27 (shown first), with an estimate of PPS's proposed 2027-28 reductions. Every number links to its
calculation and its sources. PPS, Salem-Keizer and Beaverton, the three largest districts, are pulled out first.</p>

<div class="controls">
  <span>Year <span class="seg" id="yearseg"></span></span>
  <span>L&amp;M functions <span class="seg" id="defseg"><button data-v="narrow" class="on">Narrow</button><button data-v="crosswalk">Crosswalk</button></span></span>
  <span>Funds <span class="seg" id="fundseg"><button data-v="gf" class="on">General Fund</button><button data-v="all">All funds (where available)</button></span></span>
  <label class="note"><input type="checkbox" id="wabox"> Include Washington districts (over 15,000 students)</label>
  <span id="scenctl" class="scenctl"><label><input type="checkbox" id="scenbox"> Include PPS's proposed 2027-28 cuts (estimate)</label>
    <label class="slider">Share of the central cuts in L&amp;M <input type="range" id="scenshare" min="0" max="100" step="1">
      <output id="scenval"></output></label> <button type="button" id="scenreset" class="mini">Last year's split</button></span>
  <span class="note" id="ctlnote"></span>
</div>

<h2 id="cluster">The three largest districts</h2>
<p class="note" id="clnote"></p>
<div class="tw"><table id="cltab"></table></div>
<div class="cards" id="clcards" style="margin-top:12px"></div>

<h2 id="all">Every district</h2>
<p class="note">Click a column heading to sort, a number to see how it was calculated, a district to see all its metrics.
The highlighted rows are the three largest districts. Average and median are across the districts shown.</p>
<div class="tw"><table id="alltab"></table></div>

<h2 id="lmfn">L&amp;M by function</h2>
<p class="note">The L&amp;M FTE per 1,000 students in the table above, split into its budget lines (for Washington districts, the matching
activities). Uses the year, L&amp;M definition and funds selected above. Click a number to see the lines behind it.</p>
<div class="tw"><table id="fntab"></table></div>

<h2 id="lmdol">Budgeted L&amp;M dollars per student by function</h2>
<p class="note">What the L&amp;M functions are budgeted to cost, per student, from the budget books. By default only the dollars that
pay for staff: salaries and benefits (objects 100 and 200), from each book's detail by function and object. Function dollars also
hold contracts, insurance, legal costs, technology and other non-staff costs, and districts differ a great deal in what they put
there (North Clackamas books a substitute-staffing contract and district-wide computer purchases in L&amp;M functions; West
Linn-Wilsonville, Springfield and Greater Albany their liability insurance), so all dollars are an option. Uses the year, L&amp;M
definition and funds selected above, with that year's enrollment. Share of budget is against the budget for functions 1000-4999
(instruction, support services, enterprise and community services, facilities; debt service, transfers and contingency left out).
Click a number to see the lines behind it.</p>
<div style="margin:6px 0"><span>Dollars <span class="seg" id="dolseg"><button data-v="staff" class="on">Salaries and benefits</button><button data-v="all">All dollars</button></span></span></div>
<p class="note" id="dolnote"></p>
<div class="tw"><table id="doltab"></table></div>
<div id="dolfoot"></div>

<h2 id="lmns">Non-staff L&amp;M dollars per student by type</h2>
<p class="note">The dollars in the same L&amp;M budget lines that don't pay for staff (objects 300 and up), per student, by type, from
each book's detail by function and object. Purchased services (300) are payments to outside parties: contracts for professional
and technical services (consultants, legal, audit, software and IT services, staffing agencies), property services, travel,
communication and tuition. Supplies (400) include software and computer hardware below the capital threshold. Other objects (600
and up) are mostly insurance and judgments, dues and fees. Uses the year, L&amp;M definition and funds selected above, with that
year's enrollment. Click a number to see the lines behind it; where the book prints each object (North Clackamas, Tigard-Tualatin,
Oregon City, Springfield), the detail shows it.</p>
<p class="note" id="nsnote"></p>
<div class="tw"><table id="nstab"></table></div>
<div id="nsfoot"></div>

<h2 id="lmcost">L&amp;M cost breakdown by object: 2024-25 actual spending</h2>
<p class="note">What the L&amp;M functions cost, per student, by object: ODE's 2024-25 year-end spending for every Oregon district
(all governmental funds; actual dollars, not budgets), so this table stays at 2024-25 whatever year is selected. It follows the
L&amp;M definition selected above. Washington districts are not included (Washington's spending file is by activity, not this
layout). Click a number to see the function and object lines behind it. PERS as a share of salaries is in the next table.</p>
<div class="tw"><table id="costtab"></table></div>

<h2 id="pers">PERS as a share of salaries: L&amp;M and school-based staff</h2>
<p class="note">The employer's PERS contribution (object 210) divided by salaries (objects 100-199) charged to the same functions, from ODE's
2024-25 actual spending (all governmental funds), so this table stays at 2024-25 whatever year is selected. L&amp;M follows the
definition selected above; school-based is every function the crosswalk counts as school-based (instruction, student and
instructional staff support, school administration); all functions is the whole district. A district pays one set of PERS rates on
every eligible salary, so differences between columns come from who is paid in those functions (members in the older, costlier PERS
tiers; substitutes, stipends and extra-duty pay that aren't PERS-eligible), not from different rates. Click a number for the functions
behind it.</p>
<div class="tw"><table id="perstab"></table></div>
<div id="persfoot"></div>

<h2 id="plots">Plots</h2>
<div class="legend"><span><span class="sw" style="background:var(--pps)"></span>PPS</span>
<span><span class="sw" style="background:var(--sk)"></span>Salem-Keizer</span>
<span><span class="sw" style="background:var(--bsd)"></span>Beaverton</span>
<span><span class="sw" style="background:var(--bar)"></span>other Oregon districts</span>
<span id="walegend" style="display:none"><span class="sw" style="background:var(--wa)"></span>Washington districts</span>
<span><span class="ln" style="border-color:var(--avg)"></span>average</span>
<span><span class="ln" style="border-color:var(--med)"></span>median</span></div>
<div class="charts" id="charts"></div>

<h2 id="method">Definitions and sources</h2>
<div id="method-body"></div>
</main>

<dialog id="dlg"><div class="dh"><h2 id="dlg-t"></h2><button onclick="document.getElementById(&quot;dlg&quot;).close()">Close</button></div>
<div class="db" id="dlg-b"></div></dialog>

<script>
const D = __DATA__;
const st = { dol: 'staff', def: 'narrow', fund: 'gf', sort: 'lm', dir: -1, year: D.default_year, scen: false, share: null, wa: false };
const PPS = () => D.districts.find(d => d.slug === 'pps');
// PPS's 2027-28 proposed reductions applied to its 2026-27 adopted budget (an estimate; shown in the 2026-27 view)
// How PPS's 2026-27 non-school cuts (2025-26 adopted to 2026-27 adopted, same book) split: the L&M (crosswalk) share
// of the FTE cut in L&M, shared-services and operations functions, and the narrow functions' share of the L&M cut.
function lastCuts(fund) {
  const p = PPS(), a = ((p.by_year[2026] || {})[fund] || {}).rows || [], b = ((p.by_year[2027] || {})[fund] || {}).rows || [];
  const sum = (rows, f) => rows.filter(f).reduce((x, r) => x + r.fte, 0);
  const d = f => sum(a, f) - sum(b, f);
  const lm = d(r => r.cat === 'lm'), nar = d(r => r.narrow), ss = d(r => r.cat === 'shared_services'), op = d(r => r.cat === 'operations');
  return { lm, nar, ss, op, share: lm / (lm + ss + op), narrowFrac: nar / lm };
}
function scenShare(fund) { return st.share ?? lastCuts(fund).share; }
function scenCalc(def, fund) {
  if (st.year !== 2027 || !st.scen) return null;
  const p = PPS(), base = calc(p, def, fund);
  if (!base) return null;
  const lc = lastCuts(fund), share = scenShare(fund);
  const crossCut = share * D.scen.central_cut, cut = def === 'narrow' ? crossCut * lc.narrowFrac : crossCut;
  const enr = p.enr * D.scen.enr_factor, S = base.S - D.scen.school_cut, L = base.L - cut;
  const A = adjAvg(enr, p.schools_regular, def, fund);
  return { v: { fy: 2028, version: 'estimate' }, base, lc, share, crossCut, cut, enr, L, S, lm: 1000 * L / enr, sch: 1000 * S / enr, ratio: S / L,
           perSch: L / p.schools_regular, A, adj: L / A };
}
function scenDistrict() {
  const p = PPS();
  return { slug: 'pps28', name: 'PPS 2027-28 proposed (est.)', lea: 'Portland SD 1J: 2027-28 proposed reductions (estimate)', cluster: true, est: true,
           enr: p.enr * D.scen.enr_factor, enr_ccd: p.enr_ccd, schools_regular: p.schools_regular, views: {} };
}
const real = rows => rows.filter(x => !x.d.est);
const YL = y => (y - 1) + '-' + String(y).slice(2);
function applyYear() {   // the current year's book figures and enrollment become d.views and d.enr
  for (const d of D.districts) { d.views = (d.state === 'WA' && !st.wa) ? {} : (d.by_year[st.year] || {}); d.enr = d.enr_by[st.year] ?? null; }
}
const esc = s => String(s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const f1 = v => v == null || !isFinite(v) ? '–' : v.toLocaleString('en-US', {minimumFractionDigits: 1, maximumFractionDigits: 1});
const f0 = v => v == null || !isFinite(v) ? '–' : Math.round(v).toLocaleString('en-US');
const f2 = v => v == null || !isFinite(v) ? '–' : v.toLocaleString('en-US', {minimumFractionDigits: 2, maximumFractionDigits: 2});
const COLOR = { pps: 'var(--pps)', pps28: 'var(--pps)', salem_keizer: 'var(--sk)', beaverton: 'var(--bsd)' };
const VERS = { adopted: 'adopted', amended: 'amended', actual: 'actual', budget: 'budget', proposed: 'proposed' };
const isLM = (r, def) => def === 'narrow' ? r.narrow : r.cat === 'lm';
const DEFNAME = { narrow: 'narrow L&M functions', crosswalk: 'crosswalk L&M functions' };
const FUNDNAME = { gf: 'General Fund', all: 'all funds' };
const M = {
  lm: { h: 'L&M FTE per 1,000 students', short: 'L&M per 1,000', fmt: v => f2(v) },
  sch: { h: 'School-based FTE per 1,000 students', short: 'School-based per 1,000', fmt: v => f1(v) },
  ratio: { h: 'School-based FTE per L&M FTE', short: 'School-based per L&M', fmt: v => f1(v) },
  perSch: { h: 'L&M FTE per school', short: 'L&M per school', fmt: v => f2(v) },
  adj: { h: 'L&M &divide; adjusted average L&M', short: 'L&M / adjusted average', fmt: v => f2(v) },
};
const SCH_NOTE = 'Regular schools the district runs, as reported to ODE (ODE passes them to NCES\u2019s Common Core of Data), 2024-25: alternative, special-education, virtual and charter schools not counted';
const KEYNAME = { L: 'L&M FTE', S: 'School-based FTE', A: 'Adjusted average L&M FTE' };

// size-adjusted average L&M: k x enrollment^a x schools^b, with a and b from the five-state fit and k set so that the
// districts in this view (year, definition, funds; not the estimate) average 1 (geometric mean of L&M / adjusted average)
const _k = {};
function kFor(def, fund) {
  const key = st.year + '|' + def + '|' + fund;
  if (!(key in _k)) {
    const cs = D.districts.map(d => ({ d, c: calcBase(d, def, fund) })).filter(x => x.c && x.c.L > 0);
    _k[key] = { logk: cs.reduce((a, x) => a + Math.log(x.c.L) - D.scale.a * Math.log(x.d.enr) - D.scale.b * Math.log(x.d.schools_regular), 0) / cs.length,
                n: cs.length, names: cs.map(x => x.d.name) };
  }
  return _k[key];
}
const adjAvg = (enr, sch, def, fund) => Math.exp(kFor(def, fund).logk + D.scale.a * Math.log(enr) + D.scale.b * Math.log(sch));
function calc(d, def, fund) {
  const c = calcBase(d, def, fund);
  if (!c) return null;
  c.perSch = c.L / d.schools_regular;
  c.A = adjAvg(d.enr, d.schools_regular, def, fund);
  c.adj = c.L / c.A;
  return c;
}

function calcBase(d, def, fund) {
  const v = d.views[fund];
  if (!v) return null;
  const lm = v.rows.filter(r => isLM(r, def)), sch = v.rows.filter(r => r.cat === 'school');
  const L = lm.reduce((a, r) => a + r.fte, 0), S = sch.reduce((a, r) => a + r.fte, 0);
  return { v, lmRows: lm, schRows: sch, L, S, lm: 1000 * L / d.enr, sch: 1000 * S / d.enr, ratio: L ? S / L : null };
}
function stats(vals) {
  const a = vals.filter(x => x != null && isFinite(x)).sort((x, y) => x - y);
  if (!a.length) return { avg: null, med: null };
  const m = a.length >> 1;
  return { avg: a.reduce((s, x) => s + x, 0) / a.length, med: a.length % 2 ? a[m] : (a[m - 1] + a[m]) / 2 };
}
function yearTag(c) {
  if (!c) return '';
  const t = [];
  if (c.v.fy !== st.year) t.push(YL(c.v.fy));
  if (!['adopted', 'amended'].includes(c.v.version)) t.push(c.v.version);
  return t.length ? '<span class="tag">' + esc(t.join(' ')) + '</span>' : '';
}
function cell(d, key, c, fmt) {
  if (!c || c[key] == null) return '–';
  return '<a class="num" data-s="' + d.slug + '" data-k="' + key + '" data-def="' + st.def + '" data-fund="' + st.fund + '">' + fmt(c[key]) + '</a>';
}
function rowsFor() {
  const rows = D.districts.map(d => ({ d, c: calc(d, st.def, st.fund) })).filter(x => x.c);
  const sc = scenCalc(st.def, st.fund);
  if (sc) rows.push({ d: scenDistrict(), c: sc });
  return rows;
}

function renderAll() {
  const rows = rowsFor();
  const k = st.sort;
  rows.sort((a, b) => k === 'name' ? st.dir * a.d.name.localeCompare(b.d.name) :
    k === 'enr' ? st.dir * (a.d.enr - b.d.enr) : st.dir * ((a.c[k] ?? -1e9) - (b.c[k] ?? -1e9)));
  let h = '<thead><tr><th data-k="name">District</th><th data-k="enr">Students</th><th title="' + SCH_NOTE + '">Schools</th><th>Avg school size</th>' +
    '<th data-k="L" title="Leadership and management: FTE budgeted in the L&amp;M functions selected above (see Definitions)">L&amp;M FTE</th>' +
    '<th data-k="S" title="FTE budgeted in school functions: instruction, student support, libraries, principals&#39; offices (see Definitions)">School-based FTE</th>' +
    ['lm', 'sch', 'ratio', 'perSch'].map(key => '<th data-k="' + key + '">' + M[key].h + '</th>').join('') +
    '<th data-k="A" title="L&amp;M a district would have at the Oregon average for its enrollment and number of schools (see Definitions)">Adjusted average L&amp;M FTE</th>' +
    '<th data-k="adj" title="Actual L&amp;M divided by the adjusted average: 1.00 is average for its size and school count (see Definitions)">' + M.adj.h + '</th></tr></thead><tbody>';
  for (const { d, c } of rows) {
    h += '<tr class="' + (d.cluster ? 'cl' : '') + (d.est ? ' est' : '') + '"><th><a href="#" class="dist" data-s="' + d.slug + '">' + esc(d.name) + '</a>' + yearTag(c) + '</th>' +
      '<td><a class="num" data-s="' + d.slug + '" data-k="enr">' + f0(d.enr) + '</a></td><td>' + d.schools_regular + '</td><td>' + f0(d.enr_ccd / d.schools_regular) + '</td>' +
      '<td>' + cell(d, 'L', c, f1) + '</td><td>' + cell(d, 'S', c, f0) + '</td>' +
      '<td>' + cell(d, 'lm', c, f2) + '</td><td>' + cell(d, 'sch', c, f1) + '</td><td>' + cell(d, 'ratio', c, f1) + '</td><td>' + cell(d, 'perSch', c, f2) +
      '</td><td>' + cell(d, 'A', c, f1) + '</td><td>' + cell(d, 'adj', c, f2) + '</td></tr>';
  }
  for (const [lab, fn] of [['Average', 'avg'], ['Median', 'med']]) {
    const rr = real(rows), s = key => stats(rr.map(x => x.c[key]))[fn];
    h += '<tr class="stat"><th>' + lab + ' (' + rr.length + ' districts' + (rr.length < rows.length ? ', not the estimate' : '') + ')</th><td>' + f0(stats(rr.map(x => x.d.enr))[fn]) + '</td><td></td><td></td>' +
      '<td>' + f1(s('L')) + '</td><td>' + f0(s('S')) + '</td><td>' + f2(s('lm')) + '</td><td>' + f1(s('sch')) + '</td><td>' + f1(s('ratio')) + '</td><td>' +
      f2(s('perSch')) + '</td><td></td><td>' + f2(s('adj')) + '</td></tr>';
  }
  document.getElementById('alltab').innerHTML = h + '</tbody>';
  const missing = D.districts.filter(d => (d.state === 'OR' || st.wa) && !d.views[st.fund]).map(d => d.name);
  const prop = real(rows).filter(x => x.c.v.version === 'proposed').map(x => x.d.name);
  document.getElementById('ctlnote').textContent = (st.fund === 'all' ?
    'All funds: the ' + rows.length + ' districts whose book covers every fund for ' + YL(st.year) + '. ' :
    (missing.length ? 'Not in this view: ' + missing.join(', ') + '. ' : '')) +
    (prop.length ? 'Proposed, not adopted: ' + prop.join(', ') + '. ' : '') + (st.year === 2027 ? 'Enrollment: 2025-26 (the 2026-27 count is not used yet).' : '');
}

function renderCluster() {
  const cl = D.districts.filter(d => d.cluster);
  const all = D.districts.map(d => calc(d, st.def, st.fund)).filter(Boolean);
  const med = key => stats(all.map(c => c[key])).med;
  let h = '<thead><tr><th>Measure (' + esc(DEFNAME[st.def]) + ')</th>' + cl.map(d => '<th>' + esc(d.name) + '</th>').join('') +
    '<th>Median, all districts</th></tr></thead><tbody>';
  const line = (lab, fund, key, fmt) => {
    h += '<tr><th>' + lab + '</th>' + cl.map(d => { const c = calc(d, st.def, fund);
      return '<td>' + (c ? '<a class="num" data-s="' + d.slug + '" data-k="' + key + '" data-def="' + st.def + '" data-fund="' + fund + '">' + fmt(c[key]) + '</a>' + yearTag(c) : '<span class="note">' + (fund === 'all' ? 'no all-funds table' : 'not in the book') + '</span>') + '</td>'; }).join('');
    const a = D.districts.map(d => calc(d, st.def, fund)).filter(Boolean);
    h += '<td>' + fmt(stats(a.map(c => c[key])).med) + '</td></tr>';
  };
  h += '<tr class="stat"><th colspan="5">General Fund, ' + YL(st.year) + '</th></tr>';
  for (const [key, m] of Object.entries(M)) line(m.h, 'gf', key, m.fmt);
  h += '<tr class="stat"><th colspan="5">All funds (General Fund plus grants and other funds), ' + YL(st.year) + '</th></tr>';
  for (const [key, m] of Object.entries(M)) line(m.h, 'all', key, m.fmt);
  h += '<tr><th>Students</th>' + cl.map(d => '<td><a class="num" data-s="' + d.slug + '" data-k="enr">' + f0(d.enr) + '</a></td>').join('') + '<td></td></tr>';
  h += '<tr><th title="' + SCH_NOTE + '">Schools (regular, district-run)<br><span class="note">as reported to ODE, 2024-25</span></th>' + cl.map(d => '<td>' + d.schools_regular + '</td>').join('') + '<td></td></tr>';
  document.getElementById('cltab').innerHTML = h + '</tbody>';
  const p = calc(cl[0], st.def, 'gf'), s = calc(cl[1], st.def, 'gf'), b = calc(cl[2], st.def, 'gf');
  if (!(p && s && b)) {
    document.getElementById('clnote').textContent = 'Not every one of the three districts\' books gives ' + YL(st.year) + ' General Fund figures yet: ' +
      cl.filter(d => !calc(d, st.def, 'gf')).map(d => d.name).join(', ') + '.';
  } else
  document.getElementById('clnote').innerHTML = 'In ' + YL(st.year) + ', on the General Fund and ' + esc(DEFNAME[st.def]) + ', PPS budgets <b>' + f2(p.lm) +
    '</b> L&amp;M FTE per 1,000 students against ' + f2(s.lm) + ' at Salem-Keizer and ' + f2(b.lm) + ' at Beaverton (' +
    f1(p.lm / s.lm) + ' and ' + f1(p.lm / b.lm) + ' times), while its school-based staffing per student is ' + f1(p.sch) + ' against ' +
    f1(s.sch) + ' and ' + f1(b.sch) + '. Each L&amp;M position at PPS is matched by ' + f1(p.ratio) + ' school-based FTE, against ' +
    f1(s.ratio) + ' and ' + f1(b.ratio) + '. Salem-Keizer\'s book gives the General Fund only, so it has no all-funds figures.' + rankTest();
  document.getElementById('clcards').innerHTML = cl.map(d => { const gv = d.views.gf || d.views.all; return '<div class="card"><h3><a href="#" class="dist" data-s="' + d.slug + '">' + esc(d.lea) +
    '</a></h3><div class="kv"><span>Book</span><span>' + (gv ? esc(gv.version) + ' ' + YL(gv.fy) + ' (' + esc(gv.doc) + ')' : 'none for ' + YL(st.year)) +
    '</span></div><div class="kv"><span>Funds in the book</span><span>' + (d.views.all ? 'all funds and General Fund' : 'General Fund') + '</span></div>' +
    '<div class="kv"><span>Where the book was found</span><span style="text-align:right">' + esc(gv ? gv.found : d.found) + '</span></div></div>'; }).join('');
}

function rankTest() {
  const sc = scenCalc(st.def, 'gf');
  if (!sc) return '';
  const others = D.districts.filter(d => d.slug !== 'pps').map(d => calc(d, st.def, 'gf')).filter(Boolean);
  const rk = (v, key, hi) => 1 + others.filter(c => hi ? c[key] > v : c[key] < v).length, n = others.length + 1;
  const now = calc(PPS(), st.def, 'gf');
  return '<br><b>PPS\'s proposed 2027-28 cuts against the 2026-27 rankings</b> (<a href="#" class="num" data-s="pps28" data-k="lm" data-def="' + st.def + '" data-fund="gf">estimate</a>, General Fund, ' +
    esc(DEFNAME[st.def]) + ', ' + Math.round(100 * sc.share) + '% of the ' + D.scen.central_cut + ' central FTE in L&amp;M functions, other districts held at 2026-27): ' +
    'L&amp;M per 1,000 students ' + f2(now.lm) + ' &rarr; ' + f2(sc.lm) + ', rank ' + rk(now.lm, 'lm', true) + ' &rarr; ' + rk(sc.lm, 'lm', true) + ' of ' + n + ' (1 = most L&amp;M); ' +
    'school-based FTE per L&amp;M FTE ' + f1(now.ratio) + ' &rarr; ' + f1(sc.ratio) + ', rank ' + rk(now.ratio, 'ratio', false) + ' &rarr; ' + rk(sc.ratio, 'ratio', false) +
    ' (1 = fewest school staff per L&amp;M); school-based FTE per 1,000 students ' + f1(now.sch) + ' &rarr; ' + f1(sc.sch) + ', rank ' + rk(now.sch, 'sch', true) + ' &rarr; ' + rk(sc.sch, 'sch', true) + ' (1 = most); ' +
    'L&amp;M per school ' + f2(now.perSch) + ' &rarr; ' + f2(sc.perSch) + ', rank ' + rk(now.perSch, 'perSch', true) + ' &rarr; ' + rk(sc.perSch, 'perSch', true) + '; ' +
    'L&amp;M &divide; adjusted average ' + f2(now.adj) + ' &rarr; ' + f2(sc.adj) + ', rank ' + rk(now.adj, 'adj', true) + ' &rarr; ' + rk(sc.adj, 'adj', true) + '.';
}

function scenDrill(key, def, fund) {
  def = def || st.def; fund = fund || st.fund;
  const sc = scenCalc(def, fund), S = D.scen, p = PPS();
  if (!sc) { openDlg('PPS 2027-28 proposed (estimate)', '<p>The estimate is shown in the 2026-27 view with "Include PPS\'s proposed 2027-28 cuts" on.</p>'); return; }
  const b = sc.base, lc = sc.lc, dollarFTE = S.central_target / S.lm_rate;
  let h = '<p class="note">An estimate: PPS\'s 2026-27 adopted budget (' + esc(FUNDNAME[fund]) + ', ' + esc(DEFNAME[def]) + ') less the superintendent\'s proposed ' +
    '2027-28 reductions, with enrollment scaled to PPS\'s 2027-28 projection. Other districts stay at their 2026-27 budgets. It is not a 2027-28 budget: PPS ' +
    'has proposed targets, not FTE by function.</p>';
  h += '<div class="calc">Students = ' + f0(p.enr) + ' (2025-26, used for 2026-27) &times; ' + f0(S.admr['2027-28']) + ' / ' + f0(S.admr['2026-27']) +
    ' (PPS\'s projected average daily membership, 2027-28 / 2026-27) = <b>' + f0(sc.enr) + '</b></div>';
  h += '<div class="calc">School-based FTE = ' + f0(b.S) + ' (2026-27 adopted) &minus; ' + S.school_cut + ' (the school-based part of PPS\'s up-to-' + S.total_cut +
    ' FTE reduction) = <b>' + f0(sc.S) + '</b></div>';
  h += '<div class="calc">L&amp;M cut = ' + Math.round(100 * sc.share) + '% (slider) &times; ' + S.central_cut + ' central FTE = ' + f1(sc.crossCut) + ' FTE in the crosswalk\'s L&amp;M functions' +
    (def === 'narrow' ? ' &times; ' + f2(lc.narrowFrac) + ' (the narrow functions\' share of last year\'s L&amp;M cut) = ' + f1(sc.cut) + ' FTE in the narrow functions' : '') +
    '<br>L&amp;M FTE = ' + f1(b.L) + ' (2026-27 adopted) &minus; ' + f1(sc.cut) + ' = <b>' + f1(sc.L) + '</b></div>';
  h += '<ul><li><b>The slider</b> sets the share of the superintendent\'s "roughly about a ' + S.central_cut + ' FTE" outside schools (central office and operations; ' +
    'November 2, 2026) that falls in L&amp;M functions; the rest is taken as shared services and operations, which these measures leave out. Its default is last year\'s split: ' +
    'from 2025-26 to 2026-27 PPS\'s budget (' + esc(FUNDNAME[fund]) + ') cut ' + f1(lc.lm) + ' FTE in L&amp;M functions, ' + f1(lc.ss) + ' in shared services and ' + f1(lc.op) +
    ' in operations, so L&amp;M took <b>' + Math.round(100 * lc.share) + '%</b>; ' + f1(lc.nar) + ' of the ' + f1(lc.lm) + ' (' + Math.round(100 * lc.narrowFrac) + '%) were in the narrow functions.</li>';
  h += '<li>A check from dollars: PPS\'s central office target is $' + f0(S.central_target) + ' (operations $' + f0(S.operations_target) + ') of the $' + f0(S.total_target) + '. At $' +
    f0(S.lm_rate) + ' per L&amp;M FTE (2026-27 General Fund salary plus ' + (100 * S.load).toFixed(1) + '% benefits and payroll costs, weighted by ERS\'s mix of Portland\'s L&amp;M positions) ' +
    'the central office target is ' + f1(dollarFTE) + ' FTE, ' + Math.round(100 * dollarFTE / S.central_cut) + '% of ' + S.central_cut + '.</li>';
  h += '<li>The targets are General Fund dollars; the all-funds view takes the same FTE cuts (its default share uses the all-funds split of last year\'s cuts).</li></ul>';
  h += '<div class="calc">' + M.lm.h + ' = ' + f1(sc.L) + ' / ' + f0(sc.enr) + ' &times; 1,000 = <b>' + f2(sc.lm) + '</b><br>' +
    M.sch.h + ' = ' + f0(sc.S) + ' / ' + f0(sc.enr) + ' &times; 1,000 = <b>' + f1(sc.sch) + '</b><br>' +
    M.ratio.h + ' = ' + f0(sc.S) + ' / ' + f1(sc.L) + ' = <b>' + f1(sc.ratio) + '</b><br>' +
    M.perSch.h + ' = ' + f1(sc.L) + ' / ' + p.schools_regular + ' schools (no closures assumed) = <b>' + f2(sc.perSch) + '</b><br>' +
    'Adjusted average L&amp;M FTE at ' + f0(sc.enr) + ' students and ' + p.schools_regular + ' schools = <b>' + f1(sc.A) + '</b>; L&amp;M &divide; adjusted average = <b>' + f2(sc.adj) + '</b></div>';
  h += '<h3>Original sources</h3><ul class="src"><li>' + esc(S.source) + ': <a href="' + esc(S.report_url) + '" target="_blank" rel="noopener">October 20, 2026 Superintendent\'s Report on BoardBook</a>.</li>' +
    '<li>Top-line FTE: ' + esc(S.top_source) + '.</li><li>Last year\'s split: PPS 2026-27 budget, Vol. 1, requirements by function (2025-26 and 2026-27 adopted FTE). Rates: PPS 2026-27 Adopted Budget, Vol. 1, p. 105; ERS Fall 2026 deck, slide 13. Data: <span class="f">data/pps/budget_2027_28_reductions.json</span>.</li>' +
    '<li>2026-27 base: see PPS\'s own figures (<a href="#" class="num" data-s="pps" data-k="' + (['lm', 'sch', 'ratio', 'L', 'S'].includes(key) ? key : 'lm') + '" data-def="' + def + '" data-fund="' + fund + '">open</a>).</li></ul>';
  openDlg('PPS 2027-28 proposed reductions (estimate)', h);
}

function bars(key, title, fmt) {
  const rows = rowsFor().sort((a, b) => (b.c[key] ?? 0) - (a.c[key] ?? 0));
  const W = 520, lh = 20, top = 26, left = 150, right = 54, H = top + rows.length * lh + 26;
  const max = Math.max(...rows.map(x => x.c[key] ?? 0)) * 1.05;
  const X = v => left + (W - left - right) * v / max;
  const s = stats(real(rows).map(x => x.c[key]));
  let g = '<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="' + esc(title) + '">';
  g += '<text x="0" y="14" style="font-weight:600;font-size:12px">' + esc(title) + '</text>';
  rows.forEach((x, i) => {
    const y = top + i * lh, v = x.c[key] ?? 0, col = COLOR[x.d.slug] || (x.d.state === 'WA' ? 'var(--wa)' : 'var(--bar)');
    g += '<text x="' + (left - 6) + '" y="' + (y + 13) + '" text-anchor="end"' + (x.d.cluster ? ' style="font-weight:600"' : '') + '>' + esc(x.d.name) + '</text>';
    g += '<rect class="barclick" data-s="' + x.d.slug + '" data-k="' + key + '" x="' + left + '" y="' + (y + 3) + '" width="' + (X(v) - left) + '" height="' + (lh - 6) + '" fill="' + col + '"' + (x.d.est ? ' fill-opacity="0.35" stroke="var(--pps)" stroke-dasharray="3 2"' : '') + ' style="cursor:pointer"><title>' + esc(x.d.name + ': ' + fmt(v)) + '</title></rect>';
    g += '<text x="' + (X(v) + 4) + '" y="' + (y + 13) + '" class="muted">' + fmt(v) + '</text>';
  });
  const yb = top + rows.length * lh;
  const lo = s.avg <= s.med;   // the lower value's label goes left of its line, the higher one's right
  for (const [nm, v, col, left] of [['average', s.avg, 'var(--avg)', lo], ['median', s.med, 'var(--med)', !lo]]) {
    if (v == null) continue;
    g += '<line x1="' + X(v) + '" x2="' + X(v) + '" y1="' + (top - 2) + '" y2="' + yb + '" stroke="' + col + '" stroke-width="2" stroke-dasharray="5 4"/>';
    g += '<text x="' + (X(v) + (left ? -3 : 3)) + '" y="' + (yb + 14) + '" text-anchor="' + (left ? 'end' : 'start') + '" style="fill:' + col + '">' + nm + ' ' + fmt(v) + '</text>';
  }
  return '<div class="chart">' + g + '</svg></div>';
}

function scatter() {
  const rows = rowsFor();
  const W = 520, H = 380, l = 52, r = 16, t = 28, b = 44;
  const xs = rows.map(x => x.c.sch), ys = rows.map(x => x.c.lm);
  const x0 = Math.min(...xs) * 0.92, x1 = Math.max(...xs) * 1.05, y1 = Math.max(...ys) * 1.1;
  const X = v => l + (W - l - r) * (v - x0) / (x1 - x0), Y = v => H - b - (H - t - b) * v / y1;
  let g = '<svg viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="L&M against school-based FTE per 1,000 students">';
  g += '<text x="0" y="14" style="font-weight:600;font-size:12px">L&amp;M against school-based FTE, per 1,000 students</text>';
  for (let i = 0; i <= 4; i++) { const v = y1 * i / 4; g += '<line x1="' + l + '" x2="' + (W - r) + '" y1="' + Y(v) + '" y2="' + Y(v) + '" stroke="var(--line)"/><text x="' + (l - 6) + '" y="' + (Y(v) + 4) + '" text-anchor="end" class="muted">' + f1(v) + '</text>'; }
  for (let i = 0; i <= 4; i++) { const v = x0 + (x1 - x0) * i / 4; g += '<text x="' + X(v) + '" y="' + (H - b + 16) + '" text-anchor="middle" class="muted">' + f0(v) + '</text>'; }
  g += '<text x="' + ((l + W - r) / 2) + '" y="' + (H - 8) + '" text-anchor="middle" class="muted">School-based FTE per 1,000 students</text>';
  g += '<text x="12" y="' + ((t + H - b) / 2) + '" text-anchor="middle" class="muted" transform="rotate(-90 12 ' + ((t + H - b) / 2) + ')">L&amp;M FTE per 1,000 students</text>';
  for (const [key, axis] of [['sch', 'x'], ['lm', 'y']]) {
    const s = stats(real(rows).map(x => x.c[key]));
    for (const [v, col] of [[s.avg, 'var(--avg)'], [s.med, 'var(--med)']]) {
      g += axis === 'x' ? '<line x1="' + X(v) + '" x2="' + X(v) + '" y1="' + t + '" y2="' + (H - b) + '" stroke="' + col + '" stroke-dasharray="5 4"/>'
                        : '<line x1="' + l + '" x2="' + (W - r) + '" y1="' + Y(v) + '" y2="' + Y(v) + '" stroke="' + col + '" stroke-dasharray="5 4"/>';
    }
  }
  for (const x of rows) {
    const col = COLOR[x.d.slug] || (x.d.state === 'WA' ? 'var(--wa)' : 'var(--bar)'), rr = x.d.cluster ? 7 : 5;
    g += '<circle class="barclick" data-s="' + x.d.slug + '" data-k="lm" cx="' + X(x.c.sch) + '" cy="' + Y(x.c.lm) + '" r="' + rr + '" fill="' + col + '"' + (x.d.est ? ' fill-opacity="0.35" stroke="var(--pps)" stroke-dasharray="3 2"' : '') + ' style="cursor:pointer"><title>' +
      esc(x.d.name + ': ' + f2(x.c.lm) + ' L&M, ' + f1(x.c.sch) + ' school-based per 1,000') + '</title></circle>';
    if (x.d.cluster || x.c.lm > stats(real(rows).map(z => z.c.lm)).avg * 1.3)
      g += '<text x="' + (X(x.c.sch) + 9) + '" y="' + (Y(x.c.lm) + 4) + '">' + esc(x.d.name) + '</text>';
  }
  return '<div class="chart">' + g + '</svg></div>';
}

function renderCharts() {
  document.getElementById('charts').innerHTML = bars('lm', M.lm.h + ' (' + DEFNAME[st.def] + ', ' + FUNDNAME[st.fund] + ')', f2) +
    bars('sch', M.sch.h + ' (' + FUNDNAME[st.fund] + ')', f1) + bars('ratio', M.ratio.h + ' (' + DEFNAME[st.def] + ', ' + FUNDNAME[st.fund] + ')', f1) +
    bars('perSch', M.perSch.h + ' (' + DEFNAME[st.def] + ', ' + FUNDNAME[st.fund] + ')', f2) +
    bars('adj', 'L&M ÷ adjusted average L&M (' + DEFNAME[st.def] + ', ' + FUNDNAME[st.fund] + '; 1 = average for its size and schools)', f2) + scatter();
}

function srcList(d, v) {
  const pages = [...new Set((v ? v.rows : []).map(r => r.page))].sort((a, b) => a - b);
  let h = '<h3>Original sources</h3><ul class="src">';
  if (v && v.wa) h += '<li>Staff: OSPI’s <a href="' + esc(v.url) + '" target="_blank" rel="noopener">S-275 Personnel Database</a>, ' + esc(v.doc) +
    ': every assignment’s FTE with its activity and building, summed by activity (base-contract assignments). Read by ' +
    '<span class="f">tools/fetch_state_staff_wa.py</span> into <span class="f">data/derived/state_salaries/WA.csv</span>; no person-level rows are kept.</li>';
  else if (v) h += '<li>Budget book: ' + (v.url ? '<a href="' + esc(v.url) + '" target="_blank" rel="noopener">' + esc(d.lea + ', ' + v.doc) + '</a>' : esc(v.doc)) +
    ' (' + esc(v.found || d.found) + '). Table pages: ' + pages.map(p => v.url && !/drive\.google/.test(v.url) ? '<a href="' + esc(v.url) + '#page=' + p + '" target="_blank" rel="noopener">' + p + '</a>' : p).join(', ') +
    '. Read by <span class="f">tools/fetch_or_budget_fte.py</span> into <span class="f">data/derived/or_budget_fte.csv</span>.</li>';
  h += '<li>Enrollment: NCES Common Core of Data school directory 2024-25, via the Urban Institute Education Data Portal: <a href="' + esc(d.enr_url) +
    '" target="_blank" rel="noopener">' + esc(d.enr_url) + '</a> (NCES: <a href="https://nces.ed.gov/ccd/" target="_blank" rel="noopener">nces.ed.gov/ccd</a>).</li>';
  h += (v && v.wa ? '<li>Activity categories: Washington’s accounting manual activities, mapped to Oregon’s functions as described under ' +
    '<a href="#wa-def" onclick="document.getElementById(&quot;dlg&quot;).close()">Washington districts</a> in Definitions.</li></ul>' :
    '<li>Function categories: Oregon Program Budgeting and Accounting Manual function codes, assigned in <span class="f">data/ers/function_crosswalk_OR.csv</span> (<a href="https://www.oregon.gov/ode/schools-and-districts/grants/Pages/Program-Budgeting-and-Accounting-Manual.aspx" target="_blank" rel="noopener">ODE PBAM</a>).</li></ul>');
  return h;
}

function fnTable(rows, title, showSet) {
  const byFund = new Set(rows.map(r => r.fund)).size > 1;
  const nz = rows.filter(r => r.fte !== 0), zero = rows.length - nz.length;
  let h = '<h3>' + title + '</h3><div class="tw"><table><thead><tr><th>Function</th>' + (byFund ? '<th>Fund</th>' : '') +
    (showSet ? '<th>Narrow set</th>' : '') + '<th>FTE</th><th>Book page</th></tr></thead><tbody>';
  const sorted = [...nz].sort((a, b) => a.code.localeCompare(b.code) || a.fund.localeCompare(b.fund));
  for (const r of sorted) h += '<tr><td style="white-space:normal">' + r.code + ' ' + esc(r.name) + '</td>' + (byFund ? '<td>' + esc(r.fund) + '</td>' : '') +
    (showSet ? '<td>' + (r.narrow ? 'yes' : 'no (crosswalk only)') + '</td>' : '') + '<td>' + f2(r.fte) + '</td><td>' + (r.page ?? '&ndash;') + '</td></tr>';
  h += '<tr class="stat"><td>Total</td>' + (byFund ? '<td></td>' : '') + (showSet ? '<td></td>' : '') + '<td>' + f2(rows.reduce((a, r) => a + r.fte, 0)) + '</td><td></td></tr>';
  return h + '</tbody></table></div>' + (zero ? '<p class="note">' + zero + ' function line' + (zero > 1 ? 's' : '') + ' with no FTE left out.</p>' : '');
}

function enrBlock(d) {
  const src = d.enr_src[st.year];
  let h = '<div class="calc">Enrollment used for ' + YL(st.year) + ' = <b>' + f0(d.enr) + '</b>: ' + esc(src.label) + ' (<a href="' + esc(src.url) +
    '" target="_blank" rel="noopener">source</a>).</div>';
  h += '<p class="note">By year: ' + Object.entries(d.enr_by).map(([y, v]) => YL(+y) + ' ' + f0(v) + ' (' + esc(d.enr_src[y].year) + ' count)').join('; ') + '.</p>';
  h += '<div class="calc">The 2024-25 count = students in the district\'s own schools (charters left out) = <b>' + f0(d.enr_ccd) + '</b> in ' + d.schools_counted +
    ' schools' + (d.charter_enr ? '; ' + f0(d.charter_enr) + ' charter students not counted' : '') + '. Schools in the table = ' + d.schools_regular +
    ' regular district-run schools in 2024-25 as reported to ODE (alternative, virtual and charter schools not counted); the school list below is 2024-25.</div>';
  h += '<div class="tw"><table><thead><tr><th>School</th><th>Type</th><th>Students</th><th>In enrollment</th></tr></thead><tbody>';
  for (const s of d.school_list) h += '<tr class="' + (s.counted ? '' : 'out') + '"><td>' + esc(s.name) + '</td><td>' + esc(s.type + (s.charter ? ', charter' : '')) +
    '</td><td>' + f0(s.enr) + '</td><td>' + (s.counted ? 'yes' : 'no') + '</td></tr>';
  return h + '</tbody></table></div>';
}

function drill(slug, key, def, fund) {
  if (slug === 'pps28') { scenDrill(key, def, fund); return; }
  const d = D.districts.find(x => x.slug === slug);
  def = def || st.def; fund = fund || st.fund;
  if (key === 'enr') { openDlg(d.lea + ': enrollment', enrBlock(d) + srcList(d, null)); return; }
  const c = calc(d, def, fund), v = c.v;
  const yr = (v.fy - 1) + '-' + String(v.fy).slice(2) + ' ' + v.version;
  let h = '<p class="note">' + esc(d.lea) + ', ' + esc(FUNDNAME[fund]) + ', ' + esc(DEFNAME[def]) + (v.wa ? ', staff file: ' + esc(v.doc) : ', budget book ' + esc(yr)) +
    (v.fy !== st.year ? ' (the book gives no ' + YL(st.year) + ' figure for this view)' : '') + '.</p>';
  const L = '<span class="f">' + f2(c.L) + '</span>', S = '<span class="f">' + f2(c.S) + '</span>', E = '<span class="f">' + f0(d.enr) + '</span>';
  if (key === 'lm' || key === 'L') h += '<div class="calc">L&amp;M FTE per 1,000 students = L&amp;M FTE ' + L + ' / students ' + E + ' x 1,000 = <b>' + f2(c.lm) + '</b></div>';
  if (key === 'sch' || key === 'S') h += '<div class="calc">School-based FTE per 1,000 students = school-based FTE ' + S + ' / students ' + E + ' x 1,000 = <b>' + f1(c.sch) + '</b></div>';
  if (key === 'ratio') h += '<div class="calc">School-based FTE per L&amp;M FTE = school-based FTE ' + S + ' / L&amp;M FTE ' + L + ' = <b>' + f1(c.ratio) + '</b></div>';
  if (key === 'perSch') h += '<div class="calc">L&amp;M FTE per school = L&amp;M FTE ' + L + ' / ' + d.schools_regular + ' regular district-run schools (2024-25) = <b>' + f2(c.perSch) + '</b></div>';
  if (key === 'A' || key === 'adj') h += adjBlock(d, c, def, fund);
  if (key !== 'sch' && key !== 'S') {
    h += fnTable(c.lmRows, 'L&amp;M FTE: ' + DEFNAME[def], def === 'crosswalk');
    const other = def === 'narrow' ? v.rows.filter(r => r.cat === 'lm' && !r.narrow && r.fte !== 0) : [];
    if (other.length) h += '<p class="note">Not counted under the narrow definition (counted under the crosswalk): ' +
      other.map(r => r.code + ' ' + esc(r.name) + ' ' + f2(r.fte)).join('; ') + '.</p>';
  }
  if (!['lm', 'L', 'perSch', 'A', 'adj'].includes(key)) h += fnTable(c.schRows, 'School-based FTE', false);
  h += '<h3>Enrollment</h3><div class="calc">' + f0(d.enr) + ' students: ' + esc(d.enr_src[st.year].label) + '. <a href="#" onclick="drill(\'' + slug + '\',\'enr\');return false">Details and school list</a></div>';
  openDlg(d.lea + ': ' + (M[key] ? M[key].h.replace('&divide;', '÷') : KEYNAME[key]), h + srcList(d, v) + (['A', 'adj'].includes(key) ? fitSources() : ''));
}

function adjBlock(d, c, def, fund) {
  const k = kFor(def, fund), S = D.scale;
  return '<div class="calc">Adjusted average L&amp;M FTE = k &times; students<sup>' + S.a + '</sup> &times; schools<sup>' + S.b + '</sup> = ' +
    f2(Math.exp(k.logk)) + ' &times; ' + f0(d.enr) + '<sup>' + S.a + '</sup> &times; ' + d.schools_regular + '<sup>' + S.b + '</sup> = <b>' + f1(c.A) + '</b><br>' +
    'L&amp;M &divide; adjusted average = ' + f1(c.L) + ' / ' + f1(c.A) + ' = <b>' + f2(c.adj) + '</b> (1 = what the average district in this view has for its enrollment and number of schools)</div>' +
    '<ul><li>The exponents say how L&amp;M grows: with schools held fixed, 10% more students goes with ' + (100 * (Math.pow(1.1, S.a) - 1)).toFixed(1) + '% more L&amp;M; with students held fixed, ' +
    '10% more schools goes with ' + (100 * (Math.pow(1.1, S.b) - 1)).toFixed(1) + '% more. They are fitted on ' + S.n + ' districts over 5,000 students in ' +
    Object.entries(S.states).map(([k, n]) => k + ' (' + n + ', ' + S.years[k] + ')').join(', ') + ', whose state staffing files give each district\'s L&amp;M FTE ' +
    '(log L&amp;M on log students and log schools, with a separate level for each state; R&sup2; ' + S.r2 + '). Oregon has no such file.</li>' +
    '<li>k sets the level: the ' + k.n + ' districts in this view (' + YL(st.year) + ', ' + esc(FUNDNAME[fund]) + ', ' + esc(DEFNAME[def]) + ') average 1 ' +
    '(geometric mean). The estimate row, if shown, is not part of it: ' + esc(k.names.join(', ')) + '.</li>' +
    '<li>Schools are 2024-25 regular district-run schools (NCES), so a district that closes schools later keeps its 2024-25 count.</li></ul>';
}
function fitSources() {
  return '<ul class="src"><li>Scaling fit: <span class="f">analysis/build_or_comparison_page.py</span> from <span class="f">data/derived/ers_style_staffing.csv</span> ' +
    '(state staffing files: Washington S-275, Massachusetts DESE, Oklahoma, Michigan, Wisconsin; see the repository README) and <span class="f">data/derived/district_profiles.csv</span> (NCES enrollment and schools).</li></ul>';
}

function yearsTable(d) {
  const keep = st.year;
  let h = '<h3>By year (' + esc(DEFNAME[st.def]) + ')</h3><div class="tw"><table class="stack"><thead><tr><th>Year</th><th>Funds</th><th>Book</th><th>Students</th><th>L&amp;M FTE</th>' +
    '<th>School-based FTE</th><th>' + M.lm.h + '</th><th>' + M.sch.h + '</th><th>' + M.ratio.h + '</th><th>' + M.perSch.h + '</th><th>' + M.adj.h + '</th></tr></thead><tbody>';
  for (const y of D.years) {
    st.year = y; applyYear();
    for (const fund of ['gf', 'all']) {
      const c = calc(d, st.def, fund);
      if (!c) continue;
      h += '<tr><td>' + YL(y) + '</td><td>' + FUNDNAME[fund] + '</td><td>' + esc(c.v.version + ' ' + YL(c.v.fy)) + '</td><td>' + f0(d.enr) + '</td><td>' +
        f1(c.L) + '</td><td>' + f0(c.S) + '</td><td>' + f2(c.lm) + '</td><td>' + f1(c.sch) + '</td><td>' + f1(c.ratio) + '</td><td>' + f2(c.perSch) + '</td><td>' + f2(c.adj) + '</td></tr>';
    }
  }
  st.year = keep; applyYear();
  return h + '</tbody></table></div>';
}

function districtDetail(slug) {
  if (slug === 'pps28') { scenDrill('lm'); return; }
  const d = D.districts.find(x => x.slug === slug);
  let h = '<p class="note">' + esc(d.found) + '. ' + YL(st.year) + ': students ' + f0(d.enr) + '. ' + d.schools_regular + ' regular schools in 2024-25 (as reported to ODE), average ' +
    f0(d.enr_ccd / d.schools_regular) + ' students per school.</p><div class="tw"><table class="stack"><thead><tr><th>Funds</th><th>L&amp;M functions</th><th>Book</th>' +
    '<th>L&amp;M FTE</th><th>School-based FTE</th><th>' + M.lm.h + '</th><th>' + M.sch.h + '</th><th>' + M.ratio.h + '</th><th>' + M.perSch.h + '</th><th>' + M.adj.h + '</th></tr></thead><tbody>';
  const allC = { };
  for (const fund of ['gf', 'all']) for (const def of ['narrow', 'crosswalk']) {
    const c = calc(d, def, fund);
    const a = (k, fmt) => c ? '<a class="num" data-s="' + slug + '" data-k="' + k + '" data-def="' + def + '" data-fund="' + fund + '">' + fmt(c[k]) + '</a>' : '–';
    const others = D.districts.map(x => calc(x, def, fund)).filter(Boolean);
    const med = k => stats(others.map(z => z[k])).med;
    h += '<tr><td>' + FUNDNAME[fund] + '</td><td>' + def + '</td><td>' + (c ? esc((c.v.fy - 1) + '-' + String(c.v.fy).slice(2) + ' ' + c.v.version) : 'not in the book') +
      '</td><td>' + a('L', f1) + '</td><td>' + a('S', f0) + '</td><td>' + a('lm', f2) + ' <span class="note">(median ' + f2(med('lm')) + ')</span></td><td>' +
      a('sch', f1) + ' <span class="note">(' + f1(med('sch')) + ')</span></td><td>' + a('ratio', f1) + ' <span class="note">(' + f1(med('ratio')) + ')</span></td><td>' +
      a('perSch', f2) + ' <span class="note">(' + f2(med('perSch')) + ')</span></td><td>' + a('adj', f2) + ' <span class="note">(' + f2(med('adj')) + ')</span></td></tr>';
  }
  h += '</tbody></table></div><p class="note">Medians in brackets are across all districts with that view.</p>';
  h += yearsTable(d);
  const v = d.views.gf || d.views.all;
  if (!v) { openDlg(d.lea, h + '<p>No book figures for ' + YL(st.year) + '.</p>' + enrBlock(d)); return; }
  const fund = d.views.gf ? 'gf' : 'all';
  const rows = v.rows.filter(r => r.cat === 'lm');
  h += fnTable(rows, 'L&amp;M functions (crosswalk), ' + FUNDNAME[fund], true);
  const cats = {};
  for (const r of v.rows) cats[r.cat || 'other'] = (cats[r.cat || 'other'] || 0) + r.fte;
  h += '<h3>All budgeted FTE in the book\'s ' + FUNDNAME[fund] + ' table, by category</h3><div class="tw"><table><tbody>' +
    Object.entries(cats).sort((a, b) => b[1] - a[1]).map(([k, x]) => '<tr><td>' + esc({ lm: 'L&M (crosswalk)', school: 'school-based', shared_services: 'shared services (IT, curriculum, staff development, assessment, translation)', operations: 'operations (maintenance, transportation, food)', excluded: 'excluded (pre-K, extracurricular, community, construction)', other: 'other' }[k] || k) +
    '</td><td>' + f1(x) + '</td></tr>').join('') + '</tbody></table></div>';
  h += '<h3>Enrollment</h3>' + enrBlock(d) + srcList(d, v);
  openDlg(d.lea, h);
}

function openDlg(t, h) {
  document.getElementById('dlg-t').textContent = t;
  document.getElementById('dlg-b').innerHTML = h;
  for (const t of document.querySelectorAll('#dlg-b table.stack')) {   // labels for the stacked phone layout
    const heads = [...t.querySelectorAll('thead th')].map(th => th.textContent);
    for (const tr of t.querySelectorAll('tbody tr')) [...tr.children].forEach((td, i) => td.dataset.label = heads[i] || '');
  }
  const g = document.getElementById('dlg');
  if (!g.open) g.showModal();
  document.getElementById('dlg-b').scrollTop = 0;
}

function method() {
  const nm = c => c + ' ' + esc(D.fnames[c] || '');
  let h = '<p>Every figure is budgeted FTE from the district\'s own budget book, read by function code. Oregon districts budget by the ' +
    'state\'s Program Budgeting and Accounting Manual (PBAM) functions, the same codes ODE\'s spending reports use. A sub-function ' +
    '(such as 2321 or 2542) counts with its function (2320, 2540).</p>';
  h += '<h3 id="lm-def">Leadership and management (L&amp;M)</h3><p><b>L&amp;M</b> is the staff who lead and run the district as a whole rather ' +
    'than work with students or in a particular school: the board and superintendent\'s office, finance and budget, payroll, HR, records, and the ' +
    'directors and managers of district-wide departments, with the clerical staff who support them. The term is Education Resource Strategies\' ' +
    '(ERS), whose benchmarks PPS uses; ERS counts L&amp;M as the staff whose day-to-day work sits at the central office.</p>' +
    '<p>Oregon publishes no staff list by role, so here L&amp;M is counted from budget books by <b>function</b>: the FTE budgeted in the functions ' +
    'that hold this work. Two sets of functions are offered:</p><ul>' +
    '<li><b>Narrow</b> (default), the functions that are L&amp;M in every district: ' + D.narrow.map(nm).join('; ') + '.</li>' +
    '<li><b>Crosswalk</b> (<span class="f">data/ers/function_crosswalk_OR.csv</span>), closer to ERS: the narrow set plus ' +
    D.crosswalk.filter(c => !D.narrow.includes(c)).map(nm).join('; ') + '.</li></ul>' +
    '<p>Not L&amp;M under either set: school-based staff, including principals\' offices (2410) even when budgeted centrally; shared services that ' +
    'support schools as needed (curriculum and coaching 2210, staff development 2240, assessment 2230, IT 2660, translation 2680); and operations ' +
    '(maintenance 2540, transportation 2550, food 3100). ERS\'s location-based count also takes in central staff budgeted under other functions, so ' +
    'it runs higher than either set: for PPS in 2026-27, ERS counts about 311 L&amp;M FTE (all funds), against 251 in the crosswalk functions and ' +
    '129 in the narrow ones.</p>';
  h += '<p>The functions the crosswalk adds are judgement calls, which is why the narrow set is the default: 2190 can hold program coordinators ' +
    'and specialists as well as directors; 2630 holds communications in most districts but IT in Medford; 2570 is purchasing, warehouse and printing; ' +
    '2620 is research, planning and grant writing.</p>';
  h += '<h3>School-based functions</h3><p>' + D.school.map(nm).join('; ') + '. Staff count by the work their function describes, wherever ' +
    'they are budgeted: a speech therapist budgeted at the district office counts as school-based.</p>';
  h += '<h3>Funds and years</h3><p>The General Fund by default; every book read but Corvallis\'s gives it. All funds where the book covers ' +
    'every fund (PPS, Beaverton, Bend-La Pine, Medford, Reynolds, Corvallis). Each district\'s 2024-25 adopted or amended budget, else the ' +
    'nearest year its book gives (marked in the tables): Hillsboro and North Clackamas give FTE for 2025-26 only; Medford\'s General Fund ' +
    'split is its 2025-26 proposed budget.</p>';
  const S = D.scale, pct = e => (100 * (Math.pow(1.1, e) - 1)).toFixed(1);
  h += '<h3 id="adj-def">L&amp;M per school and adjusted average L&amp;M</h3><p><b>L&amp;M FTE per school</b> is L&amp;M FTE divided by the ' +
    'district\'s regular district-run schools: the schools as reported to ODE for 2024-25, which ODE passes to NCES\'s Common Core of Data ' +
    '(alternative, special-education, virtual and charter schools not counted).</p>' +
    '<p><b>Adjusted average L&amp;M FTE</b> is the L&amp;M a district would have if it matched the average of the Oregon districts in view, ' +
    'given its enrollment and number of schools: k &times; students<sup>' + S.a + '</sup> &times; schools<sup>' + S.b + '</sup>. ' +
    '<b>L&amp;M &divide; adjusted average L&amp;M</b> compares a district\'s actual L&amp;M with that: 1.00 is average for its size and school count, ' +
    '1.20 is 20% more L&amp;M than that, 0.80 is 20% less.</p><ul>' +
    '<li>Why adjust: central offices grow with both students and schools. More students means more payroll, HR and finance work; more schools ' +
    'means more principals to supervise and buildings to run. Comparing per student alone ignores school count, and per school alone ignores size.</li>' +
    '<li>The exponents come from districts that report L&amp;M staff directly: ' + S.n + ' districts over 5,000 students in ' +
    Object.entries(S.states).map(([k, n]) => k + ' (' + n + ')').join(', ') + ', from their state staffing files, fitting log L&amp;M FTE on log ' +
    'students and log schools with a separate level for each state (R&sup2; ' + S.r2 + '). With schools held fixed, 10% more students goes with ' +
    pct(S.a) + '% more L&amp;M; with students held fixed, 10% more schools goes with ' + pct(S.b) + '% more. Oregon publishes no such staffing ' +
    'file, so its districts can\'t be fitted directly.</li>' +
    '<li>k sets the level so that the districts in view average 1.00 (geometric mean), recalculated for each year, L&amp;M definition and funds ' +
    'setting. "Average" therefore means the average of these Oregon districts, not a standard or a target.</li>' +
    '<li>Because the exponents add to more than 1 (' + (S.a + S.b).toFixed(2) + '), the adjusted average expects somewhat more L&amp;M per student in ' +
    'larger districts with more schools. The other states measure L&amp;M by where staff work (as ERS does), while Oregon\'s figures are by budget ' +
    'function, so only the exponents carry over.</li></ul>';
  h += '<h3 id="wa-def">Washington districts (option)</h3><p>Washington’s staff file, OSPI’s S-275, records every assignment’s ' +
    '<b>activity</b>, Washington’s counterpart of Oregon’s budget functions, so its districts can be counted the same way. The option adds every ' +
    'Washington district over 15,000 students:</p><ul>' +
    '<li><b>Narrow L&amp;M</b>: activities 11 Board of Directors, 12 Superintendent’s Office, 13 Business Office and 14 Human Resources ' +
    '(Oregon 2310, 2320, 2510/2520 and 2640).</li><li><b>Crosswalk</b> adds 15 Public Relations and 21 Supervision (Instruction), roughly Oregon ' +
    '2630 and 2190; 21 also takes in curriculum directors, so it runs a little broader than 2190.</li>' +
    '<li><b>School-based</b>: 22 Learning Resources, 23 Principal’s Office, 24 Guidance and Counseling, 25 Pupil Management, 26 Health/Related ' +
    'Services and 27 Teaching.</li>' +
    '<li>Differences from Oregon: Washington counts <b>actual staff</b> on its October 1 count, not budgets (2024-25 final; 2025-26 preliminary; ' +
    'no 2026-27 file yet, so the 2026-27 view shows 2025-26, marked). Washington’s General Fund carries its federal and state grants, so the ' +
    'same count serves both fund views. Business Office (13) may hold purchasing and planning, which Oregon’s narrow set leaves out. ' +
    'Enrollment: NCES for 2024-25, OSPI for 2025-26.</li></ul>';
  h += '<h3>Not comparable to ERS</h3><p>Budgeted FTE by function is not ERS\'s measure: ERS counts staff by where they work and draws L&amp;M ' +
    'more widely. The figures here rank Oregon districts against each other on the same definitions.</p>';
  h += '<h3>Budget books</h3><div class="tw"><table><thead><tr><th>District</th><th>Book</th><th>Funds</th><th>Where found</th></tr></thead><tbody>';
  for (const d of D.districts.filter(x => x.state === 'OR')) {
    const docs = {};
    for (const y of D.years) for (const f of ['gf', 'all']) { const v = (d.by_year[y] || {})[f]; if (v) (docs[v.doc] = docs[v.doc] || { v, yrs: new Set(), funds: new Set() }).yrs.add(YL(v.fy) + ' ' + v.version), docs[v.doc].funds.add(FUNDNAME[f]); }
    for (const [doc, x] of Object.entries(docs))
      h += '<tr><td>' + esc(d.lea) + '</td><td>' + (x.v.url ? '<a href="' + esc(x.v.url) + '" target="_blank" rel="noopener">' + esc(doc) + '</a>' : esc(doc)) +
        '<br><span class="note">' + esc([...x.yrs].join(', ')) + '</span></td><td>' + esc([...x.funds].join(', ')) + '</td><td style="white-space:normal">' + esc(x.v.found || d.found) + '</td></tr>';
  }
  h += '</tbody></table></div><p class="note">Not read: Eugene and McMinnville (FTE by employee group or position type only), Gresham-Barlow ' +
    '(broad function groups only), David Douglas (not parsed), Klamath County, Grants Pass and Forest Grove (not found or not searched). ' +
    'Built by <span class="f">analysis/build_or_comparison_page.py</span>.</p>';
  document.getElementById('method-body').innerHTML = h;
}

// ---------- L&M by function ----------
const FGROUPS = [
  { k: 'exec', h: 'Executive administration', or: ['2320'], wa: ['12'], narrow: true,
    def: 'Oregon 2320 Executive Administration Services (2321 Office of the Superintendent and other sub-functions): the superintendent, deputy and assistant superintendents, chiefs and their office staff. Washington 12 Superintendent\u2019s Office.' },
  { k: 'board', h: 'Board, business and central direction, records', or: ['2310', '2510', '2610', '2670'], wa: ['11'], narrow: true,
    def: 'Oregon 2310 Board of Education Services (board members\u2019 support, board secretary, elections); 2510 Direction of Business Support Services (the chief financial/business officer\u2019s office); 2610 Direction of Central Support Services (the head of central services); 2670 Records Management. Washington 11 Board of Directors.' },
  { k: 'fiscal', h: 'Fiscal / business office', or: ['2520'], wa: ['13'], narrow: true,
    def: 'Oregon 2520 Fiscal Services: budgeting, accounting, payroll, accounts payable and receivable, internal audit. Washington 13 Business Office (which can also hold purchasing and planning).' },
  { k: 'hr', h: 'Human resources', or: ['2640'], wa: ['14'], narrow: true,
    def: 'Oregon 2640 Staff Services: recruitment and hiring, placement, benefits administration, staff relations and negotiations, licensing. Washington 14 Human Resources.' },
  { k: 'sss', h: 'Student support direction (WA: supervision of instruction)', or: ['2190'], wa: ['21'], narrow: false,
    def: 'Oregon 2190 Service Direction, Student Support Services: directing and managing student support programs (special education, counseling, health, attendance, related services); can hold program coordinators and specialists as well as directors. Washington 21 Supervision (Instruction): directors and supervisors of instruction, special education and curriculum (broader).' },
  { k: 'comms', h: 'Communications', or: ['2630'], wa: ['15'], narrow: false,
    def: 'Oregon 2630 Information Services: public information, communications, community and media relations (Medford codes IT here). Washington 15 Public Relations.' },
  { k: 'research', h: 'Research and planning', or: ['2620'], wa: [], narrow: false,
    def: 'Oregon 2620 Planning, Research, Development, Evaluation Services, Grant Writing and Statistical Services: research and evaluation offices, planning, grant writing, data analysis.' },
  { k: 'purch', h: 'Purchasing, warehouse, printing', or: ['2570'], wa: [], narrow: false,
    def: 'Oregon 2570 Internal Services: purchasing, warehousing and distribution, printing and duplicating, mail.' },
  { k: 'other', h: 'Other central support', or: ['2690'], wa: [], narrow: false,
    def: 'Oregon 2690 Other Support Services - Central: central support not classified elsewhere.' },
];
const fgOf = r => { const c = r.code.startsWith('WA') ? r.code.slice(2) : r.code.slice(0, 3) + '0';
  return FGROUPS.find(g => (r.code.startsWith('WA') ? g.wa : g.or).includes(c)); };
const fgShown = () => FGROUPS.filter(g => st.def === 'crosswalk' || g.narrow);
function fnCalc(d, c) {
  const out = {};
  for (const g of fgShown()) out[g.k] = 0;
  for (const r of c.lmRows) { const g = fgOf(r); if (g && g.k in out) out[g.k] += r.fte; }
  for (const k in out) out[k] = 1000 * out[k] / d.enr;
  return out;
}
const fnSort = { k: 'lm', dir: -1 }, costSort = { k: 'tot', dir: -1 };
const arrow = (s, k) => s.k === k ? (s.dir < 0 ? ' \u25BE' : ' \u25B4') : '';
const sortBy = (rows, s, get) => rows.sort((a, b) => s.k === 'name' ? s.dir * a.d.name.localeCompare(b.d.name) : s.dir * ((get(a, s.k) ?? -1e9) - (get(b, s.k) ?? -1e9)));
function fnTip(rows) {   // hover summary: the lines behind a cell
  if (!rows.length) return 'No FTE in these lines. Click for detail.';
  return rows.filter(r => r.fte).map(r => (r.code.startsWith('WA') ? 'activity ' + r.code.slice(2) : r.code) + ' ' + r.name + (r.fund ? ' [' + r.fund + ']' : '') + ': ' + f2(r.fte) + ' FTE').join('\n') + '\nClick for the full detail and sources.';
}
function renderFn() {
  const gs = fgShown();
  const rows = rowsFor().filter(x => !x.d.est).map(x => ({ ...x, v: fnCalc(x.d, x.c) }));
  sortBy(rows, fnSort, (x, k) => k === 'lm' ? x.c.lm : x.v[k]);
  let h = '<thead><tr><th data-fk="name" title="Sort by district">District' + arrow(fnSort, 'name') + '</th>' +
    gs.map(g => '<th data-fk="' + g.k + '" title="' + esc(g.def + ' (click to sort)') + '">' + esc(g.h) + arrow(fnSort, g.k) + '</th>').join('') +
    '<th data-fk="lm" title="All L&amp;M FTE per 1,000 students (the sum of the columns to the left); click to sort">' + M.lm.h + arrow(fnSort, 'lm') + '</th></tr></thead><tbody>';
  const vals = rows.map(x => x.v);
  rows.forEach((x, i) => {
    h += '<tr class="' + (x.d.cluster ? 'cl' : '') + '"><th><a href="#" class="dist" data-s="' + x.d.slug + '">' + esc(x.d.name) + '</a>' + yearTag(x.c) + '</th>' +
      gs.map(g => '<td><a class="fn" data-s="' + x.d.slug + '" data-g="' + g.k + '" title="' + esc(fnTip(x.c.lmRows.filter(r => fgOf(r) === g))) + '">' + f2(vals[i][g.k]) + '</a></td>').join('') +
      '<td>' + cell(x.d, 'lm', x.c, f2) + '</td></tr>';
  });
  for (const [lab, fn] of [['Average', 'avg'], ['Median', 'med']])
    h += '<tr class="stat"><th>' + lab + '</th>' + gs.map(g => '<td>' + f2(stats(vals.map(v => v[g.k]))[fn]) + '</td>').join('') +
      '<td>' + f2(stats(rows.map(x => x.c.lm))[fn]) + '</td></tr>';
  document.getElementById('fntab').innerHTML = h + '</tbody>';
}
function drillFn(slug, gk) {
  const d = D.districts.find(x => x.slug === slug), c = calc(d, st.def, st.fund), g = FGROUPS.find(x => x.k === gk);
  const rows = c.lmRows.filter(r => fgOf(r) === g), L = rows.reduce((a, r) => a + r.fte, 0);
  let h = '<p class="note">' + esc(d.lea) + ', ' + esc(FUNDNAME[st.fund]) + ', ' + (c.v.wa ? 'staff file: ' + esc(c.v.doc) : 'budget book ' + esc(YL(c.v.fy) + ' ' + c.v.version)) + '.</p>' +
    '<div class="calc">' + esc(g.h) + ' FTE per 1,000 students = ' + f2(L) + ' / ' + f0(d.enr) + ' &times; 1,000 = <b>' + f2(1000 * L / d.enr) + '</b></div>' +
    '<p class="note">' + (c.v.wa ? 'Washington activities: ' + g.wa.join(', ') : 'Oregon functions: ' + g.or.join(', ') + ' (with their sub-functions)') + '.</p>';
  h += rows.length ? fnTable(rows, esc(g.h), false) : '<p>No FTE budgeted in these lines.</p>';
  openDlg(d.lea + ': ' + g.h, h + srcList(d, c.v));
}

// ---------- Budgeted L&M dollars by function (budget books) ----------
// st.dol: 'staff' = salaries and benefits (objects 100 and 200: from the book's function x object detail, or estimated
// from 2024-25 actual spending where the book gives none), 'all' = every object.
const dolSort = { k: 'tot', dir: -1 };
const usd = v => v == null || !isFinite(v) ? '&ndash;' : '$' + f0(v);
const pct = v => v == null || !isFinite(v) ? '&ndash;' : (100 * v).toFixed(1) + '%';
const dolView = d => (d.dol && d.dol[st.year] && d.dol[st.year][st.fund]) || null;
const dolRows = (v, gk) => v.rows.filter(r => (st.def === 'crosswalk' || r.narrow) && (gk === 'all' || fgOf(r) === FGROUPS.find(g => g.k === gk)));
const staffOf = r => 'sal' in r ? r.sal + r.ben : 'est' in r ? r.amt * r.est : null;
const valOf = r => st.dol === 'staff' ? staffOf(r) : r.amt;
const sumOf = rs => rs.reduce((a, r) => a + valOf(r), 0);
const DOLWHAT = () => st.dol === 'staff' ? 'salaries and benefits' : 'dollars';
function dolCalc(d) {
  const v = dolView(d);
  if (!v || !d.enr || (st.dol === 'staff' && !v.split)) return null;
  const per = {};
  for (const g of fgShown()) per[g.k] = sumOf(dolRows(v, g.k)) / d.enr;
  const tot = sumOf(dolRows(v, 'all'));
  const f = calc(d, st.def, st.fund), fte = f && f.v.fy === v.fy && (f.v.doc === v.doc || f.v.version === v.version) ? f : null;
  return { v, per, totAmt: tot, tot: tot / d.enr, share: v.ops ? tot / v.ops : null, fte, perFte: fte && fte.L ? tot / fte.L : null,
           est: st.dol === 'staff' && v.split === 'est' };
}
function dolTip(d, v, gk) {
  const rs = dolRows(v, gk).filter(r => valOf(r)).sort((a, b) => valOf(b) - valOf(a));
  if (!rs.length) return 'Nothing budgeted in these lines. Click for detail.';
  return rs.slice(0, 8).map(r => r.code + ' ' + r.name + (r.fund && !/general|all funds/i.test(r.fund) ? ' [' + r.fund + ']' : '') + ': $' + f0(valOf(r)) +
      (st.dol === 'staff' ? ' of $' + f0(r.amt) + ('est' in r ? ' (estimated)' : '') : '')).join('\n') +
    (rs.length > 8 ? '\n...and ' + (rs.length - 8) + ' more' : '') + '\nClick for the full detail and sources.';
}
const estTag = c => c.est ? '<span class="tag" title="Estimated: this book gives no split by object; see the footnote">est.</span>' : '';

// footnoted non-staff lines (D.dol_notes), shown with all dollars: the note for a district's figure in this view, if any
function dolNote(d, c) {
  if (st.dol !== 'all') return null;
  const n = D.dol_notes[d.slug], y = n && n.years[c.v.fy];
  if (!y || y.doc !== c.v.doc) return null;
  const items = y.items.filter(([fn]) => dolRows(c.v, 'all').some(r => r.code === fn));
  if (!items.length) return null;
  const amt = items.reduce((a, x) => a + x[2], 0), without = c.totAmt - amt;
  return { n, y, items, amt, without, perStudent: without / d.enr, share: c.v.ops ? without / c.v.ops : null };
}
function noteTip(d, c, x) {
  return x.n.head + ' (' + YL(c.v.fy) + '): ' + x.items.map(([fn, ob, a]) => fn + ' ' + ob + ' $' + f0(a)).join('; ') +
    '. Without them: $' + f0(x.perStudent) + ' per student' + (x.share == null ? '' : ', ' + (100 * x.share).toFixed(1) + '% of the budget') +
    '. Click for details; see the footnote below the table.';
}
const astLink = (d, c, x) => '<a class="ast" data-s="' + d.slug + '" title="' + esc(noteTip(d, c, x)) + '">*</a>';
function drillNote(slug) {
  const d = D.districts.find(x => x.slug === slug), c = dolCalc(d), x = dolNote(d, c), v = c.v;
  let h = '<p>' + esc(x.n.text) + '</p><div class="tw"><table class="stack"><thead><tr><th>Function</th><th>Object</th><th>Dollars</th><th>Per student</th></tr></thead><tbody>' +
    x.items.map(([fn, ob, a]) => '<tr><td style="white-space:normal">' + fn + ' ' + esc(D.fnames[fn] || D.fnames[fn.slice(0, 3) + '0'] || '') + '</td><td>' + esc(ob) +
      '</td><td>$' + f0(a) + '</td><td>$' + f0(a / d.enr) + '</td></tr>').join('') +
    '<tr class="stat"><td>Total</td><td></td><td>$' + f0(x.amt) + '</td><td>$' + f0(x.amt / d.enr) + '</td></tr></tbody></table></div>' +
    '<div class="calc">L&amp;M dollars (' + esc(DEFNAME[st.def]) + ', ' + esc(YL(v.fy) + ' ' + v.version) + ') = $' + f0(c.totAmt) + ' = <b>$' + f0(c.tot) + '</b> per student' +
    (c.share == null ? '' : ', ' + (100 * c.share).toFixed(1) + '% of the budget') + '<br>Without these lines: $' + f0(c.totAmt) + ' &minus; $' + f0(x.amt) + ' = $' + f0(x.without) +
    ' = <b>$' + f0(x.perStudent) + '</b> per student' + (x.share == null ? '' : ', <b>' + (100 * x.share).toFixed(1) + '%</b> of the budget') + '</div>' +
    '<p class="note">With all dollars the table keeps the book’s figures as printed; this note shows what the lines are. The default view, ' +
    'salaries and benefits, leaves them out.</p>';
  h += '<h3>Original sources</h3><ul class="src"><li>Budget book: ' + (v.url ? '<a href="' + esc(v.url) + '" target="_blank" rel="noopener">' + esc(d.lea + ', ' + v.doc) + '</a>' : esc(v.doc)) +
    ', General Fund detail by function and object, pages ' + x.y.pages.map(p => v.url && !/drive\.google/.test(v.url) ? '<a href="' + esc(v.url) + '#page=' + p + '" target="_blank" rel="noopener">' + p + '</a>' : p).join(', ') +
    ' (the 2026-27 book also gives the 2022-23 to 2024-25 actuals behind the trend).</li></ul>';
  openDlg(d.lea + ': non-staff lines in L&M, ' + YL(v.fy), h);
}
function estNote() {   // how the estimate is made, and how close it comes where the book gives the split
  const ck = D.est_check, diffs = ck.map(x => 100 * (x.est - x.book)), within = diffs.filter(x => Math.abs(x) <= 4).length;
  return 'The district’s book prints spending by function and by object only in separate tables, so its salaries and benefits are estimated: ' +
    'each function’s budget times that function’s share of salaries and benefits in the district’s 2024-25 actual General Fund spending ' +
    '(ODE). Tested on the ' + ck.length + ' districts whose 2026-27 books give the split (narrow L&amp;M, General Fund), the estimate came within 4 points of ' +
    'the book’s share for ' + within + ' of them; it runs high where a district has added non-staff lines since 2024-25 (' +
    ck.filter((x, i) => diffs[i] > 4).map(x => esc(x.name) + ' ' + pct(x.est) + ' against ' + pct(x.book)).join(', ') + '). Estimates are left out of the average and median.';
}
function renderDol() {
  const gs = fgShown(), W = DOLWHAT();
  const rows = D.districts.filter(d => d.state === 'OR').map(d => ({ d, c: dolCalc(d) })).filter(x => x.c);
  sortBy(rows, dolSort, (x, k) => k === 'tot' ? x.c.tot : k === 'share' ? x.c.share : k === 'perFte' ? x.c.perFte : x.c.per[k]);
  const perFteDef = st.dol === 'staff' ?
    'L&amp;M salaries and benefits divided by the L&amp;M FTE the same book budgets in the same functions: the average cost of an L&amp;M position (it also picks up stipends, substitutes and temporary staff paid in these functions); click to sort' :
    'L&amp;M dollars divided by the L&amp;M FTE the same book budgets in the same functions. Salary and benefits for a central position run about $150,000-$350,000; a much higher figure means the functions also hold non-staff costs (district-wide insurance, legal, contracts, benefit pools); click to sort';
  let h = '<thead><tr><th data-dk="name" title="Sort by district">District' + arrow(dolSort, 'name') + '</th>' +
    gs.map(g => '<th data-dk="' + g.k + '" title="' + esc(g.def + ' ' + (st.dol === 'staff' ? 'Salaries and benefits' : 'Dollars') + ' per student (click to sort).') + '">' + esc(g.h) + ' ($/student)' + arrow(dolSort, g.k) + '</th>').join('') +
    '<th data-dk="tot" title="All ' + W + ' budgeted in the L&amp;M functions selected above, per student (the sum of the columns to the left); click to sort">L&amp;M ' + W + ' ($/student)' + arrow(dolSort, 'tot') + '</th>' +
    '<th data-dk="share" title="L&amp;M ' + W + ' divided by the whole budget for functions 1000-4999 in the same table (all objects; debt service, transfers and contingency left out); click to sort">Share of budget' + arrow(dolSort, 'share') + '</th>' +
    '<th data-dk="perFte" title="' + perFteDef + '">' + (st.dol === 'staff' ? 'Salaries and benefits per L&amp;M FTE' : 'Dollars per L&amp;M FTE') + arrow(dolSort, 'perFte') + '</th></tr></thead><tbody>';
  const notes = [];
  for (const { d, c } of rows) {
    const x = dolNote(d, c), ast = x ? astLink(d, c, x) : '';
    if (x) notes.push({ d, c, x });
    h += '<tr class="' + (d.cluster ? 'cl' : '') + '"><th><a href="#" class="dist" data-s="' + d.slug + '">' + esc(d.name) + '</a>' + ast + estTag(c) + yearTag(c) + '</th>' +
      gs.map(g => '<td><a class="dol" data-s="' + d.slug + '" data-g="' + g.k + '" title="' + esc(dolTip(d, c.v, g.k)) + '">' + usd(c.per[g.k]) + '</a></td>').join('') +
      '<td><a class="dol" data-s="' + d.slug + '" data-g="all" title="' + esc(dolTip(d, c.v, 'all')) + '">' + usd(c.tot) + '</a>' + ast + '</td><td>' +
      pct(c.share) + ast + '</td><td>' + usd(c.perFte) + ast + '</td></tr>';
  }
  const sr = rows.filter(x => !x.c.est);
  for (const [lab, fn] of [['Average', 'avg'], ['Median', 'med']])
    h += '<tr class="stat"><th>' + lab + ' (' + sr.length + ' districts' + (sr.length < rows.length ? ', not the estimates' : '') + ')</th>' +
      gs.map(g => '<td>' + usd(stats(sr.map(x => x.c.per[g.k]))[fn]) + '</td>').join('') +
      '<td>' + usd(stats(sr.map(x => x.c.tot))[fn]) + '</td><td>' + pct(stats(sr.map(x => x.c.share))[fn]) + '</td><td>' +
      usd(stats(sr.map(x => x.c.perFte))[fn]) + '</td></tr>';
  document.getElementById('doltab').innerHTML = h + '</tbody>';
  const ests = rows.filter(x => x.c.est).map(x => x.d.name);
  document.getElementById('dolfoot').innerHTML =
    (ests.length ? '<p><span class="tag">est.</span> ' + esc(ests.join(', ')) + ': ' + estNote() + '</p>' : '') +
    notes.map(({ d, c, x }) => '<p>' + astLink(d, c, x) + ' ' + esc(d.name) + ', ' + esc(YL(c.v.fy)) + ': ' +
    x.items.map(([fn, ob, a]) => esc(fn + ' ' + ob) + ' $' + f0(a)).join('; ') + ' (total $' + f0(x.amt) + ', $' + f0(x.amt / d.enr) + ' per student) are non-staff costs: very likely ' +
    'a contract for substitute staff booked centrally in Staff Services, and district-wide technology purchases in the superintendent’s office. ' +
    'Without them, L&amp;M is $' + f0(x.perStudent) + ' per student' + (x.share == null ? '' : ' and ' + (100 * x.share).toFixed(1) + '% of the budget') +
    '. <a class="ast" data-s="' + d.slug + '">Details and sources</a>.</p>').join('');
  const out = D.districts.filter(d => d.state === 'OR' && !dolView(d)).map(d => d.name);
  const nosplit = D.districts.filter(d => d.state === 'OR' && dolView(d) && st.dol === 'staff' && !dolView(d).split).map(d => d.name);
  const prop = rows.filter(x => !['adopted', 'amended'].includes(x.c.v.version)).map(x => x.d.name + ' (' + x.c.v.version + ')');
  document.getElementById('dolnote').textContent = YL(st.year) + ', ' + FUNDNAME[st.fund] + ', ' + DEFNAME[st.def] + ', ' + (st.dol === 'staff' ? 'salaries and benefits' : 'all dollars') + '. ' +
    (out.length ? 'Not in this view: ' + out.join(', ') + (st.fund === 'all' ? ' (no all-funds dollar table read)' : '') +
      '. Medford, Corvallis, Bend-La Pine and Lake Oswego: dollar tables not read yet. ' : '') +
    (nosplit.length ? 'No split by object for these funds (and no estimate outside the General Fund): ' + nosplit.join(', ') + '. ' : '') +
    (prop.length ? 'Not adopted: ' + prop.join(', ') + '. ' : '') + 'Washington districts are not included (their budgets are not in this layout).';
}
function drillDol(slug, gk) {
  const d = D.districts.find(x => x.slug === slug), c = dolCalc(d), v = c.v, g = FGROUPS.find(x => x.k === gk);
  const rows = dolRows(v, gk), tot = sumOf(rows), all = rows.reduce((a, r) => a + r.amt, 0), src = d.enr_src[st.year];
  const S = st.dol === 'staff', W = S ? 'salaries and benefits' : 'dollars';
  let h = '<p class="note">' + esc(d.lea) + ', ' + esc(FUNDNAME[st.fund]) + ', ' + esc(DEFNAME[st.def]) + ', budget book ' + esc(YL(v.fy) + ' ' + v.version) +
    (v.fy !== st.year ? ' (the book gives no ' + YL(st.year) + ' figure for this view)' : '') + '.</p>' +
    '<div class="calc">' + (g ? esc(g.h) : 'L&amp;M') + ' ' + W + ' per student = $' + f0(tot) + ' / ' + f0(d.enr) + ' students = <b>$' + f0(tot / d.enr) + '</b>' +
    (gk === 'all' && v.ops ? '<br>Share of budget = $' + f0(tot) + ' / $' + f0(v.ops) + ' (functions 1000-4999) = <b>' + (100 * tot / v.ops).toFixed(1) + '%</b>' : '') +
    (S ? '<br>All dollars in these lines: $' + f0(all) + '; salaries and benefits are ' + (all ? (100 * tot / all).toFixed(1) : '&ndash;') + '% of them' + (c.est ? ' (estimated)' : '') : '') + '</div>';
  if (g) h += '<p class="note">Oregon functions: ' + g.or.join(', ') + ' (with their sub-functions).</p>';
  const byFund = new Set(rows.map(r => r.fund)).size > 1, ns = gk === 'all' && st.def === 'crosswalk', book = v.split === 'book', est = v.split === 'est';
  // FTE the same book budgets in each line (FTE tables give one line per function and fund; the all-funds FTE table may not split by fund)
  const fteRows = c.fte ? c.fte.v.rows : [], fteOf = r => { const m = fteRows.filter(x => x.code === r.code && (!byFund || x.fund === r.fund || !x.fund));
    return m.length ? m.reduce((a, x) => a + x.fte, 0) : null; };
  const FT = rows.reduce((a, r) => a + (fteOf(r) || 0), 0);
  const sum = k => rows.reduce((a, r) => a + (r[k] || 0), 0);
  h += rows.length ? '<div class="tw"><table class="stack"><thead><tr><th>Function</th>' + (byFund ? '<th>Fund</th>' : '') + (ns ? '<th>Narrow set</th>' : '') +
    (book ? '<th>Salaries (100)</th><th>Benefits (200)</th><th>Other objects</th>' : est ? '<th>Estimated staff share</th>' : '') +
    '<th>All dollars</th><th>' + (S ? 'Salaries and benefits per student' : 'Per student') + '</th><th>FTE</th><th>' + (S ? 'Salaries and benefits per FTE' : 'Dollars per FTE') + '</th><th>Book page</th></tr></thead><tbody>' +
    [...rows].sort((a, b) => a.code.localeCompare(b.code) || a.fund.localeCompare(b.fund)).map(r => { const fe = c.fte ? fteOf(r) : null, x = valOf(r);
      return '<tr><td style="white-space:normal">' + r.code + ' ' + esc(r.name) + '</td>' +
      (byFund ? '<td style="white-space:normal">' + esc(r.fund) + '</td>' : '') + (ns ? '<td>' + (r.narrow ? 'yes' : 'no (crosswalk only)') + '</td>' : '') +
      (book ? '<td>' + usd(r.sal) + '</td><td>' + usd(r.ben) + '</td><td>' + usd(r.oth) + '</td>' : est ? '<td>' + pct(r.est) + '</td>' : '') +
      '<td>$' + f0(r.amt) + '</td><td>' + usd(x / d.enr) + '</td><td>' + (fe == null ? '&ndash;' : f2(fe)) + '</td><td>' + (fe ? usd(x / fe) : '&ndash;') +
      '</td><td>' + r.page + '</td></tr>'; }).join('') +
    '<tr class="stat"><td>Total</td>' + (byFund ? '<td></td>' : '') + (ns ? '<td></td>' : '') +
    (book ? '<td>' + usd(sum('sal')) + '</td><td>' + usd(sum('ben')) + '</td><td>' + usd(sum('oth')) + '</td>' : est ? '<td>' + pct(all ? rows.reduce((a, r) => a + staffOf(r), 0) / all : null) + '</td>' : '') +
    '<td>$' + f0(all) + '</td><td>' + usd(tot / d.enr) + '</td><td>' +
    (c.fte ? f2(FT) : '&ndash;') + '</td><td>' + (c.fte && FT ? usd(tot / FT) : '&ndash;') + '</td><td></td></tr></tbody></table></div>' +
    '<p class="note">' + (book ? 'Salaries are objects 100-199 (licensed, classified, administrators, managers, substitutes, temporary staff, overtime, stipends); ' +
      'benefits are 200-299 (PERS and pension bonds, Social Security, insurance and other payroll costs); other objects are purchased services, supplies, ' +
      'capital and other objects (contracts, insurance, legal costs, technology, dues). ' : est ? estNote() + ' ' : 'This book gives no split by object for these funds. ') +
    'A negative line is a credit, such as indirect costs recovered from grants. ' +
    (c.fte ? 'FTE: the same book’s FTE table, ' + esc(YL(c.fte.v.fy) + ' ' + c.fte.v.version) + '.' : 'FTE: this book gives no FTE for this view and year.') + '</p>'
    : '<p>Nothing budgeted in these lines.</p>';
  const objp = v.obj_pages || [], link = p => v.url && !/drive\.google/.test(v.url) ? '<a href="' + esc(v.url) + '#page=' + p + '" target="_blank" rel="noopener">' + p + '</a>' : p;
  h += '<h3>Original sources</h3><ul class="src"><li>Budget book: ' + (v.url ? '<a href="' + esc(v.url) + '" target="_blank" rel="noopener">' + esc(d.lea + ', ' + v.doc) + '</a>' : esc(v.doc)) +
    ' (' + esc(v.found || d.found) + '). Expenditure-by-function table pages: ' + v.pages.map(link).join(', ') +
    '. Read by <span class="f">tools/fetch_or_budget_dollars.py</span> into <span class="f">data/derived/or_budget_dollars.csv</span>.</li>' +
    (book && objp.length ? '<li>Detail by function and object: pages ' + objp.map(link).join(', ') + '. Read by <span class="f">tools/fetch_or_budget_objects.py</span> ' +
      '(<span class="f">tools/or_objects/' + esc(d.slug) + '.py</span>) into <span class="f">data/derived/or_budget_objects.csv</span>; each function’s objects add up to its total.</li>' : '') +
    (est ? '<li>Estimate: ODE, <a href="' + esc(D.ode_url) + '" target="_blank" rel="noopener">' + esc(D.ode_file) + '</a>, the district’s General Fund (fund 100) spending by function and object.</li>' : '') +
    '<li>Enrollment for ' + YL(st.year) + ': ' + esc(src.label) + ' (<a href="' + esc(src.url) + '" target="_blank" rel="noopener">source</a>).</li>' +
    '<li>Function categories: Oregon Program Budgeting and Accounting Manual function codes, assigned in <span class="f">data/ers/function_crosswalk_OR.csv</span>.</li></ul>';
  openDlg(d.lea + ': ' + (g ? g.h : 'L&M') + ' ' + W + ', ' + YL(v.fy), h);
}

// ---------- Non-staff L&M dollars by type (budget books) ----------
const NSG = [
  { k: 'svc', h: 'Purchased services (300)', def: 'Payments to outside parties: professional and technical services (consultants, legal, audit, software and IT services, staffing agencies), property services (repairs, rentals), travel, communication (phones, postage, advertising), tuition.' },
  { k: 'sup', h: 'Supplies (400)', def: 'Supplies and materials: consumables, books and periodicals, software and computer hardware below the capital threshold, fuel and utilities where coded here.' },
  { k: 'cap', h: 'Capital (500)', def: 'Capital outlay: equipment, vehicles, buildings and improvements above the capital threshold.' },
  { k: 'oth', h: 'Other objects (600+)', def: 'Objects 600 and up: insurance and judgments (650), dues and fees (640), taxes, interest and other objects.' },
];
const MAJNAME = { '300': 'Purchased services', '400': 'Supplies and materials', '500': 'Capital outlay', '600': 'Other objects', '500-700': 'Other objects (500-700)',
  '381': 'Audit Services', '382': 'Legal Services', '383': 'Architect/Engineering Services', '384': 'Negotiation Services', '385': 'Management Services',
  '386': 'Data Processing Services', '387': 'Statistical Services', '388': 'Election Services', '389': 'Other Non-Instructional Professional and Technical Services' };
const objName = o => MAJNAME[o] || D.obj_names[o] || D.obj_names[o.replace(/^0/, '')] || '';
const nsSort = { k: 'tot', dir: -1 };
const actTag = '<span class="tag" title="2024-25 actual spending (ODE), not the selected year\u2019s budget; see the footnote">2024-25 actual</span>';
const nsOf = (r, t) => r.ns ? (r.ns[t] || 0) : r.estns ? r.amt * (r.estns[t] || 0) : 0;
const nsActRows = d => d.nsact[st.fund].filter(r => st.def === 'crosswalk' || r.narrow);
function nsCalc(d) {
  if (d.nsact && d.enr_ccd) {   // actual spending (ODE) in place of an estimate on the budget
    const rs = nsActRows(d), raw = {}, per = {};
    for (const g of NSG) { raw[g.k] = rs.filter(r => r.t === g.k).reduce((a, r) => a + r.amt, 0); per[g.k] = raw[g.k] / d.enr_ccd; }
    const amt = Object.values(raw).reduce((a, x) => a + x, 0), all = rs.reduce((a, r) => a + r.amt, 0);
    return { v: null, act: true, raw, per, amt, tot: amt / d.enr_ccd, share: all ? amt / all : null, all, est: false };
  }
  const v = dolView(d);
  if (!v || !d.enr || !v.split) return null;
  const rs = dolRows(v, 'all'), raw = {}, per = {};
  for (const g of NSG) { raw[g.k] = rs.reduce((a, r) => a + nsOf(r, g.k), 0); per[g.k] = raw[g.k] / d.enr; }
  const amt = Object.values(raw).reduce((a, x) => a + x, 0), all = rs.reduce((a, r) => a + r.amt, 0);
  return { v, raw, per, amt, tot: amt / d.enr, share: all ? amt / all : null, est: v.split === 'est' };
}
function nsLines(d, v, t) {   // [{code, name, fund, obj, amt, page, est}] behind a cell, largest first
  const out = [];
  if (d.nsact) {
    for (const r of nsActRows(d)) if ((t === 'all' && r.t !== 'staff') || r.t === t)
      out.push({ r: { code: r.fn, name: (D.fnames[r.fn] || '').trim(), fund: '', page: '' }, t: r.t, obj: r.obj, amt: r.amt });
    return out.filter(x => x.amt).sort((a, b) => b.amt - a.amt);
  }
  for (const r of dolRows(v, 'all')) {
    const ts = t === 'all' ? NSG.map(g => g.k) : [t];
    for (const k of ts) {
      if (r.objs) for (const [o, a] of Object.entries(r.objs[k] || {})) out.push({ r, t: k, obj: o, amt: a });
      else if (r.estns && r.estns[k]) out.push({ r, t: k, obj: null, amt: r.amt * r.estns[k], est: r.estns[k] });
    }
  }
  return out.filter(x => x.amt).sort((a, b) => b.amt - a.amt);
}
const lineLab = x => x.r.code + ' ' + x.r.name + (x.r.fund && !/general|all funds/i.test(x.r.fund) ? ' [' + x.r.fund + ']' : '') +
  (x.obj ? ' / ' + x.obj + ' ' + objName(x.obj) : ' / ' + NSG.find(g => g.k === x.t).h + ' (estimated)');
function nsTip(d, v, t) {
  const ls = nsLines(d, v, t);
  if (!ls.length) return 'Nothing budgeted in these lines. Click for detail.';
  return ls.slice(0, 8).map(x => lineLab(x) + ': $' + f0(x.amt)).join('\n') + (ls.length > 8 ? '\n...and ' + (ls.length - 8) + ' more' : '') + '\nClick for the full detail and sources.';
}
function renderNs() {
  const rows = D.districts.filter(d => d.state === 'OR').map(d => ({ d, c: nsCalc(d) })).filter(x => x.c);
  sortBy(rows, nsSort, (x, k) => k === 'tot' ? x.c.tot : k === 'share' ? x.c.share : k === 'amt' ? x.c.amt : x.c.per[k]);
  let h = '<thead><tr><th data-nk="name" title="Sort by district">District' + arrow(nsSort, 'name') + '</th>' +
    NSG.map(g => '<th data-nk="' + g.k + '" title="' + esc(g.def + ' Per student (click to sort).') + '">' + esc(g.h) + ' ($/student)' + arrow(nsSort, g.k) + '</th>').join('') +
    '<th data-nk="tot" title="All non-staff dollars in the L&amp;M functions selected above, per student (the sum of the columns to the left); click to sort">Non-staff total ($/student)' + arrow(nsSort, 'tot') + '</th>' +
    '<th data-nk="share" title="Non-staff dollars as a share of all dollars in the same L&amp;M lines; click to sort">Share of L&amp;M dollars' + arrow(nsSort, 'share') + '</th>' +
    '<th data-nk="amt" title="Non-staff dollars in these lines, in total; click to sort">Non-staff dollars' + arrow(nsSort, 'amt') + '</th></tr></thead><tbody>';
  for (const { d, c } of rows)
    h += '<tr class="' + (d.cluster ? 'cl' : '') + '"><th><a href="#" class="dist" data-s="' + d.slug + '">' + esc(d.name) + '</a>' + (c.act ? actTag : estTag(c) + yearTag(c)) + '</th>' +
      NSG.map(g => '<td><a class="ns" data-s="' + d.slug + '" data-t="' + g.k + '" title="' + esc(nsTip(d, c.v, g.k)) + '">' + usd(c.per[g.k]) + '</a></td>').join('') +
      '<td><a class="ns" data-s="' + d.slug + '" data-t="all" title="' + esc(nsTip(d, c.v, 'all')) + '">' + usd(c.tot) + '</a></td><td>' + pct(c.share) + '</td><td>' + usd(c.amt) + '</td></tr>';
  const sr = rows.filter(x => !x.c.est && !x.c.act);
  for (const [lab, fn] of [['Average', 'avg'], ['Median', 'med']])
    h += '<tr class="stat"><th>' + lab + ' (' + sr.length + ' districts' + (sr.length < rows.length ? ', budgets only, not the ' + [rows.some(x => x.c.est) && 'estimates', rows.some(x => x.c.act) && '2024-25 actuals'].filter(Boolean).join(' or ') : '') + ')</th>' +
      NSG.map(g => '<td>' + usd(stats(sr.map(x => x.c.per[g.k]))[fn]) + '</td>').join('') +
      '<td>' + usd(stats(sr.map(x => x.c.tot))[fn]) + '</td><td>' + pct(stats(sr.map(x => x.c.share))[fn]) + '</td><td>' + usd(stats(sr.map(x => x.c.amt))[fn]) + '</td></tr>';
  document.getElementById('nstab').innerHTML = h + '</tbody>';
  const ests = rows.filter(x => x.c.est).map(x => x.d.name), acts = rows.filter(x => x.c.act).map(x => x.d.name);
  document.getElementById('nsfoot').innerHTML = (acts.length ? '<p>' + actTag + ' ' + esc(acts.join(', ')) + ': the budget book prints spending by function ' +
    'and by object only in separate tables, so this row is the latest actual spending instead: ODE’s 2024-25 year-end figures for the same ' +
    'L&amp;M functions (' + (st.fund === 'gf' ? 'General Fund, fund 100' : 'all governmental funds, 100-499') + ', less grant indirect charges), ' +
    'per 2024-25 student (NCES), whatever year is selected. It is left out of the average and median.</p>' : '') +
    (ests.length ? '<p><span class="tag">est.</span> ' + esc(ests.join(', ')) + ': the book prints spending by ' +
    'function and by object only in separate tables, so each function’s non-staff dollars are estimated from its 2024-25 actual General Fund ' +
    'spending (ODE): the function’s budget times the share of that spending in each type. Estimates are left out of the average and median.</p>' : '');
  const out = D.districts.filter(d => d.state === 'OR' && !dolView(d)).map(d => d.name);
  const nosplit = D.districts.filter(d => d.state === 'OR' && !d.nsact && dolView(d) && !dolView(d).split).map(d => d.name);
  document.getElementById('nsnote').textContent = YL(st.year) + ', ' + FUNDNAME[st.fund] + ', ' + DEFNAME[st.def] + '. ' +
    (out.length ? 'Not in this view: ' + out.join(', ') + (st.fund === 'all' ? ' (no all-funds dollar table read)' : '') + '. ' : '') +
    (nosplit.length ? 'No split by object for these funds (and no estimate outside the General Fund): ' + nosplit.join(', ') + '. ' : '') +
    'Beaverton, Greater Albany, West Linn-Wilsonville, Redmond, Reynolds and Salem-Keizer print major objects only, so their detail stops at the type.';
}
function drillNs(slug, t) {
  const d = D.districts.find(x => x.slug === slug), c = nsCalc(d), v = c.v, g = NSG.find(x => x.k === t);
  if (c.act) return drillNsAct(d, c, t, g);
  const ls = nsLines(d, v, t), tot = ls.reduce((a, x) => a + x.amt, 0);
  const byFund = new Set(ls.map(x => x.r.fund)).size > 1;
  let h = '<p class="note">' + esc(d.lea) + ', ' + esc(FUNDNAME[st.fund]) + ', ' + esc(DEFNAME[st.def]) + ', budget book ' + esc(YL(v.fy) + ' ' + v.version) +
    (v.fy !== st.year ? ' (the book gives no ' + YL(st.year) + ' figure for this view)' : '') + '.</p>' +
    '<div class="calc">' + (g ? esc(g.h) : 'Non-staff dollars') + ' per student = $' + f0(tot) + ' / ' + f0(d.enr) + ' students = <b>$' + f0(tot / d.enr) + '</b>' +
    (t === 'all' && c.share != null ? '<br>Share of L&amp;M dollars = $' + f0(tot) + ' / $' + f0(c.amt / c.share) + ' = <b>' + pct(c.share) + '</b>' : '') + (c.est ? ' (estimated)' : '') + '</div>';
  h += ls.length ? '<div class="tw"><table class="stack"><thead><tr><th>Function</th>' + (byFund ? '<th>Fund</th>' : '') + '<th>Object</th>' +
    (c.est ? '<th>Function’s dollars</th><th>Estimated share</th>' : '') + '<th>Dollars</th><th>Per student</th><th>Book page</th></tr></thead><tbody>' +
    ls.map(x => '<tr><td style="white-space:normal">' + x.r.code + ' ' + esc(x.r.name) + '</td>' + (byFund ? '<td style="white-space:normal">' + esc(x.r.fund) + '</td>' : '') +
      '<td style="white-space:normal">' + (x.obj ? x.obj + ' ' + esc(objName(x.obj)) : esc(NSG.find(q => q.k === x.t).h)) + '</td>' +
      (c.est ? '<td>$' + f0(x.r.amt) + '</td><td>' + pct(x.est) + '</td>' : '') +
      '<td>$' + f0(x.amt) + '</td><td>' + usd(x.amt / d.enr) + '</td><td>' + x.r.page + '</td></tr>').join('') +
    '<tr class="stat"><td>Total</td>' + (byFund ? '<td></td>' : '') + '<td></td>' + (c.est ? '<td></td><td></td>' : '') + '<td>$' + f0(tot) + '</td><td>' + usd(tot / d.enr) + '</td><td></td></tr></tbody></table></div>' +
    '<p class="note">A negative line is a credit. Object names are Oregon’s chart of accounts (ODE’s object descriptions).</p>'
    : '<p>Nothing budgeted in these lines.</p>';
  const objp = v.obj_pages || [], link = p => v.url && !/drive\.google/.test(v.url) ? '<a href="' + esc(v.url) + '#page=' + p + '" target="_blank" rel="noopener">' + p + '</a>' : p;
  h += '<h3>Original sources</h3><ul class="src"><li>Budget book: ' + (v.url ? '<a href="' + esc(v.url) + '" target="_blank" rel="noopener">' + esc(d.lea + ', ' + v.doc) + '</a>' : esc(v.doc)) +
    ' (' + esc(v.found || d.found) + '). Expenditure-by-function table pages: ' + v.pages.map(link).join(', ') + '.</li>' +
    (!c.est && objp.length ? '<li>Detail by function and object: pages ' + objp.map(link).join(', ') + '. Read by <span class="f">tools/fetch_or_budget_objects.py</span> ' +
      '(<span class="f">tools/or_objects/' + esc(d.slug) + '.py</span>) into <span class="f">data/derived/or_budget_objects.csv</span>; each function’s objects add up to its total.</li>' : '') +
    (c.est ? '<li>Estimate: ODE, <a href="' + esc(D.ode_url) + '" target="_blank" rel="noopener">' + esc(D.ode_file) + '</a>, the district’s General Fund (fund 100) spending by function and object.</li>' : '') +
    '<li>Enrollment for ' + YL(st.year) + ': ' + esc(d.enr_src[st.year].label) + ' (<a href="' + esc(d.enr_src[st.year].url) + '" target="_blank" rel="noopener">source</a>).</li></ul>';
  openDlg(d.lea + ': ' + (g ? g.h : 'non-staff L&M dollars') + ', ' + YL(v.fy), h);
}

function drillNsAct(d, c, t, g) {   // a row from actual spending (ODE)
  const ls = nsLines(d, null, t), tot = ls.reduce((a, x) => a + x.amt, 0), n = d.enr_ccd;
  let h = '<p class="note">' + esc(d.lea) + ', ' + esc(DEFNAME[st.def]) + ', ' + (st.fund === 'gf' ? 'General Fund (fund 100)' : 'all governmental funds (100-499)') +
    ': <b>2024-25 actual spending</b> (ODE), shown whatever year is selected, because the district’s budget book prints spending by function and by object only ' +
    'in separate tables. Grant indirect charges (object 690) are left out.</p>' +
    '<div class="calc">' + (g ? esc(g.h) : 'Non-staff dollars') + ' per student = $' + f0(tot) + ' / ' + f0(n) + ' students (2024-25, NCES) = <b>$' + f0(tot / n) + '</b>' +
    (t === 'all' && c.share != null ? '<br>Share of L&amp;M dollars = $' + f0(tot) + ' / $' + f0(c.all) + ' (all objects in these functions) = <b>' + pct(c.share) + '</b>' : '') + '</div>';
  h += ls.length ? '<div class="tw"><table class="stack"><thead><tr><th>Function</th><th>Object</th><th>Dollars</th><th>Per student</th></tr></thead><tbody>' +
    ls.map(x => '<tr><td style="white-space:normal">' + x.r.code + ' ' + esc(x.r.name) + '</td><td style="white-space:normal">' + x.obj + ' ' + esc(objName(x.obj)) + '</td>' +
      '<td>$' + f0(x.amt) + '</td><td>' + usd(x.amt / n) + '</td></tr>').join('') +
    '<tr class="stat"><td>Total</td><td></td><td>$' + f0(tot) + '</td><td>' + usd(tot / n) + '</td></tr></tbody></table></div>' +
    '<p class="note">A negative line is a credit. Object names are ODE’s object descriptions.</p>' : '<p>Nothing spent in these lines.</p>';
  h += '<h3>Original sources</h3><ul class="src"><li>ODE, <a href="' + esc(D.ode_url) + '" target="_blank" rel="noopener">' + esc(D.ode_file) +
    '</a> (Detailed District Revenue and Expenditure data), read by <span class="f">tools/fetch_state_finance_or.py</span>.</li>' +
    '<li>Enrollment: NCES Common Core of Data, 2024-25 (<a href="' + esc(d.enr_url) + '" target="_blank" rel="noopener">source</a>).</li>' +
    '<li>Function categories: <span class="f">data/ers/function_crosswalk_OR.csv</span>.</li></ul>';
  openDlg(d.lea + ': ' + (g ? g.h : 'non-staff L&M dollars') + ', 2024-25 actual', h);
}

// ---------- L&M cost breakdown (ODE 2024-25 actual) ----------
const OGS = [
  { k: 'adm', h: 'Administrator salaries (113)', def: 'Object 113 Administrators: salaries of staff on administrator contracts (superintendent, deputies, directors, principals and the like).' },
  { k: 'mgr', h: 'Managerial / confidential salaries (114)', def: 'Object 114 Managerial/Confidential: non-represented managers and confidential staff (e.g. HR and payroll staff outside bargaining units). Districts use 113 and 114 differently; read them together.' },
  { k: 'cls', h: 'Classified salaries (112)', def: 'Object 112 Classified: non-licensed staff, such as clerical, technical and support staff; some districts (PPS among them) also code non-represented professionals and analysts here.' },
  { k: 'lic', h: 'Licensed salaries (111)', def: 'Object 111 Licensed: staff on licensed (teacher) contracts working in these functions, e.g. teachers on special assignment.' },
  { k: 'sal', h: 'Other salaries (1xx)', def: 'Other 100-series salaries: substitutes (121, 122), temporary staff (123, 124), overtime and extra duty (13x).' },
  { k: 'pers', h: 'PERS (210)', def: 'Object 210 Public Employees Retirement System: the employer\u2019s pension contributions charged to these functions. Districts that pay pension-bond debt through a debt service fund (PPS) show less here.' },
  { k: 'ben', h: 'Other benefits (220-270)', def: 'Object 220 Social Security and Medicare; 230 other required payroll costs (workers\u2019 compensation, unemployment, Paid Leave Oregon); 240 contractual benefits (health, dental, life insurance); 270 post-retirement health benefits.' },
  { k: 'svc', h: 'Purchased services (3xx)', def: 'Payments to outside parties: 310 instructional, professional and technical services; 320 property services (repairs, rentals); 340 travel; 350 communication (phones, postage, advertising); 380 non-instructional professional and technical services (consultants, legal, audit, software and IT services); 390 other professional services.' },
  { k: 'sup', h: 'Supplies (4xx)', def: 'Object 400 series: consumable supplies, books and periodicals, non-consumable items, software and computer hardware below the capital threshold.' },
  { k: 'oth', h: 'Capital and other (5xx-6xx)', def: 'Object 500 series capital outlay (equipment, buildings) and 600 series other objects (dues and fees, insurance, judgments, taxes).' },
];
const costRows = d => (d.cost ? d.cost.rows.filter(r => st.def === 'crosswalk' || r.narrow) : null);
function costCalc(d) {
  const rs = costRows(d);
  if (!rs) return null;
  const o = {}, n = d.enr_ccd;
  for (const g of OGS) o[g.k] = 0;
  for (const r of rs) o[r.og] += r.amt;
  const tot = Object.values(o).reduce((a, v) => a + v, 0), sal = o.adm + o.mgr + o.cls + o.lic + o.sal;
  const per = {}; for (const k in o) per[k] = o[k] / n;
  return { per, tot: tot / n, sal: sal / n, persPct: sal ? o.pers / sal : null, raw: o };
}
function costTip(d, ok) {   // hover summary: the largest function x object lines behind a cost cell
  const rs = costRows(d).filter(r => ok === 'all' || r.og === ok), by = {};
  for (const r of rs) { const k = r.fn + ' ' + (D.fnames[r.fn] || '').trim() + (ok === 'all' ? '' : ' / ' + r.obj + ' ' + (D.obj_names[r.obj] || '')); by[k] = (by[k] || 0) + r.amt; }
  const top = Object.entries(by).sort((a, b) => b[1] - a[1]);
  if (!top.length) return 'Nothing in these lines. Click for detail.';
  return top.slice(0, 8).map(([k, v]) => k + ': $' + f0(v) + ' ($' + f0(v / d.enr_ccd) + ' per student)').join('\n') + (top.length > 8 ? '\n...and ' + (top.length - 8) + ' more' : '') + '\nClick for the full detail and sources.';
}
function renderCost() {
  const rows = D.districts.filter(d => d.state === 'OR' && d.cost).map(d => ({ d, c: costCalc(d) }));
  sortBy(rows, costSort, (x, k) => k === 'tot' ? x.c.tot : k === 'pers%' ? x.c.persPct : x.c.per[k]);
  let h = '<thead><tr><th data-ck="name" title="Sort by district">District' + arrow(costSort, 'name') + '</th>' +
    OGS.map(g => '<th data-ck="' + g.k + '" title="' + esc(g.def + ' (click to sort)') + '">' + esc(g.h) + arrow(costSort, g.k) + '</th>').join('') +
    '<th data-ck="tot" title="All spending in the L&amp;M functions selected above, per student (2024-25 NCES enrollment); click to sort">Total per student' + arrow(costSort, 'tot') + '</th></tr></thead><tbody>';
  for (const { d, c } of rows)
    h += '<tr class="' + (d.cluster ? 'cl' : '') + '"><th><a href="#" class="dist" data-s="' + d.slug + '">' + esc(d.name) + '</a></th>' +
      OGS.map(g => '<td><a class="cost" data-s="' + d.slug + '" data-o="' + g.k + '" title="' + esc(costTip(d, g.k)) + '">' + usd(c.per[g.k]) + '</a></td>').join('') +
      '<td><a class="cost" data-s="' + d.slug + '" data-o="all" title="' + esc(costTip(d, 'all')) + '">' + usd(c.tot) + '</a></td></tr>';
  for (const [lab, fn] of [['Average', 'avg'], ['Median', 'med']])
    h += '<tr class="stat"><th>' + lab + ' (' + rows.length + ' districts)</th>' + OGS.map(g => '<td>' + usd(stats(rows.map(x => x.c.per[g.k]))[fn]) + '</td>').join('') +
      '<td>' + usd(stats(rows.map(x => x.c.tot))[fn]) + '</td></tr>';
  document.getElementById('costtab').innerHTML = h + '</tbody>';
}

// ---------- PERS as a share of salaries (ODE 2024-25 actual) ----------
const PG = [
  { k: 'lm', h: 'L&M functions', def: 'The L&M functions selected above.', f: r => r.cat === 'lm' && (st.def === 'crosswalk' || r.narrow) },
  { k: 'school', h: 'School-based functions', def: 'Every function the crosswalk counts as school-based.', f: r => r.cat === 'school' },
  { k: 'all', h: 'All functions', def: 'The whole district, every function.', f: r => true },
];
const persSort = { k: 'lm', dir: -1 };
function persCalc(d) {
  if (!d.pers) return null;
  const o = {};
  for (const g of PG) {
    const rs = d.pers.rows.filter(g.f), sal = rs.reduce((a, r) => a + r.sal, 0), pers = rs.reduce((a, r) => a + r.pers, 0);
    o[g.k] = { sal, pers, pct: sal > 0 ? pers / sal : null };
  }
  o.diff = o.lm.pct != null && o.school.pct != null ? o.lm.pct - o.school.pct : null;
  return o;
}
const pp = x => x == null ? '&ndash;' : (100 * x).toFixed(1) + '%';
const pts = x => x == null ? '&ndash;' : (x > 0 ? '+' : x < 0 ? '&minus;' : '') + Math.abs(100 * x).toFixed(1);
function renderPers() {
  const rows = D.districts.filter(d => d.state === 'OR' && d.pers).map(d => ({ d, c: persCalc(d) }));
  sortBy(rows, persSort, (x, k) => k === 'diff' ? x.c.diff : x.c[k].pct);
  let h = '<thead><tr><th data-pk="name" title="Sort by district">District' + arrow(persSort, 'name') + '</th>' +
    PG.map(g => '<th data-pk="' + g.k + '" title="' + esc(g.def + ' PERS (210) / salaries (100-199); click to sort') + '">' + esc(g.h) + arrow(persSort, g.k) + '</th>').join('') +
    '<th data-pk="diff" title="L&amp;M minus school-based, in percentage points; click to sort">L&amp;M minus school-based (points)' + arrow(persSort, 'diff') + '</th></tr></thead><tbody>';
  for (const { d, c } of rows)
    h += '<tr class="' + (d.cluster ? 'cl' : '') + '"><th><a href="#" class="dist" data-s="' + d.slug + '">' + esc(d.name) + '</a></th>' +
      PG.map(g => '<td>' + (c[g.k].pct == null ? '&ndash;' : '<a class="pers" data-s="' + d.slug + '" data-g="' + g.k + '" title="' +
        esc('PERS $' + f0(c[g.k].pers) + ' / salaries $' + f0(c[g.k].sal) + '\nClick for the functions behind it.') + '">' + pp(c[g.k].pct) + '</a>') + '</td>').join('') +
      '<td>' + pts(c.diff) + '</td></tr>';
  for (const [lab, fn] of [['Average', 'avg'], ['Median', 'med']])
    h += '<tr class="stat"><th>' + lab + ' (' + rows.length + ' districts)</th>' + PG.map(g => '<td>' + pp(stats(rows.map(x => x.c[g.k].pct))[fn]) + '</td>').join('') +
      '<td>' + pts(stats(rows.map(x => x.c.diff))[fn]) + '</td></tr>';
  document.getElementById('perstab').innerHTML = h + '</tbody>';
  document.getElementById('persfoot').innerHTML = '<p class="note">PPS is low in every column because it pays much of its pension cost as debt service ' +
    'on pension bonds, through a separate debt service fund (its PERS UAL Debt Service Fund), not as PERS charged to functions. Its rates are not ' +
    'comparable with the other districts\u2019; compare PPS\u2019s columns with each other.</p>';
}
function drillPers(slug, gk) {
  const d = D.districts.find(x => x.slug === slug), g = PG.find(x => x.k === gk), c = persCalc(d)[gk];
  const rs = d.pers.rows.filter(g.f).sort((a, b) => b.sal - a.sal);
  let h = '<p class="note">' + esc(d.lea) + ', ' + esc(g.h) + (gk === 'lm' ? ' (' + esc(DEFNAME[st.def]) + ')' : '') +
    ', ODE 2024-25 actual spending, all governmental funds (100-499).</p>' +
    '<div class="calc">PERS as a share of salaries = $' + f0(c.pers) + ' (object 210) / $' + f0(c.sal) + ' (objects 100-199) = <b>' + pp(c.pct) + '</b></div>';
  h += '<div class="tw"><table class="stack"><thead><tr><th>Function</th><th>Salaries</th><th>PERS</th><th>PERS / salaries</th></tr></thead><tbody>' +
    rs.map(r => '<tr><td style="white-space:normal">' + r.fn + ' ' + esc((D.fnames[r.fn] || '').trim()) + '</td><td>$' + f0(r.sal) + '</td><td>$' + f0(r.pers) +
      '</td><td>' + (r.sal > 0 ? pp(r.pers / r.sal) : '&ndash;') + '</td></tr>').join('') +
    '<tr class="stat"><td>Total</td><td>$' + f0(c.sal) + '</td><td>$' + f0(c.pers) + '</td><td>' + pp(c.pct) + '</td></tr></tbody></table></div>';
  h += '<h3>Original sources</h3><ul class="src"><li>ODE, <a href="' + esc(D.ode_url) + '" target="_blank" rel="noopener">' + esc(D.ode_file) +
    '</a> (Detailed District Revenue and Expenditure data), read by <span class="f">tools/fetch_state_finance_or.py</span>.</li>' +
    '<li>Function categories: <span class="f">data/ers/function_crosswalk_OR.csv</span>.</li></ul>';
  openDlg(d.lea + ': PERS as a share of salaries, ' + g.h, h);
}
function drillCost(slug, ok) {
  const d = D.districts.find(x => x.slug === slug), rs = costRows(d).filter(r => ok === 'all' || r.og === ok);
  const g = OGS.find(x => x.k === ok), tot = rs.reduce((a, r) => a + r.amt, 0);
  const byFn = {};
  for (const r of rs) { (byFn[r.fn] = byFn[r.fn] || { amt: 0, objs: {} }).amt += r.amt; byFn[r.fn].objs[r.obj] = (byFn[r.fn].objs[r.obj] || 0) + r.amt; }
  let h = '<div class="calc">' + (g ? esc(g.h) : 'All L&amp;M costs') + ' per student = $' + f0(tot) + ' / ' + f0(d.enr_ccd) +
    ' students (2024-25, NCES) = <b>$' + f0(tot / d.enr_ccd) + '</b></div><p class="note">' + esc(d.lea) + ', ' + esc(DEFNAME[st.def]) +
    ', ODE 2024-25 actual spending, all governmental funds (100-499), less grant indirect charges (object 690).</p>';
  h += '<div class="tw"><table><thead><tr><th>Function</th><th>Objects</th><th>Dollars</th></tr></thead><tbody>' +
    Object.entries(byFn).sort((a, b) => b[1].amt - a[1].amt).map(([fn, x]) => '<tr><td style="white-space:normal">' + fn + ' ' + esc(D.fnames[fn] || '') +
      '</td><td style="white-space:normal">' + Object.entries(x.objs).sort((a, b) => b[1] - a[1]).map(([o, v]) => o + ' ' + esc(D.obj_names[o] || '') + ' $' + f0(v)).join('; ') +
      '</td><td>$' + f0(x.amt) + '</td></tr>').join('') + '<tr class="stat"><td>Total</td><td></td><td>$' + f0(tot) + '</td></tr></tbody></table></div>';
  h += '<h3>Original sources</h3><ul class="src"><li>ODE, <a href="' + esc(D.ode_url) + '" target="_blank" rel="noopener">' + esc(D.ode_file) +
    '</a> (Detailed District Revenue and Expenditure data), read by <span class="f">tools/fetch_state_finance_or.py</span>.</li>' +
    '<li>Enrollment: NCES Common Core of Data, 2024-25 (<a href="' + esc(d.enr_url) + '" target="_blank" rel="noopener">source</a>).</li>' +
    '<li>PERS (object 210) is the employer’s pension contribution charged to these functions. Districts charge PERS differently: some ' +
    'pay pension-bond debt through a separate debt service fund (PPS: its PERS UAL Debt Service Fund), which is not in these functions.</li></ul>';
  openDlg(d.lea + ': ' + (g ? g.h : 'L&M costs'), h);
}

function render() { applyYear(); syncScen(); renderCluster(); renderAll(); renderFn(); renderDol(); renderNs(); renderCost(); renderPers(); renderCharts(); }
document.getElementById('yearseg').innerHTML = D.years.map(y => '<button data-v="' + y + '"' + (y === st.year ? ' class="on"' : '') + '>' + YL(y) + '</button>').join('');
for (const [id, key] of [['defseg', 'def'], ['fundseg', 'fund'], ['yearseg', 'year']])
  document.getElementById(id).addEventListener('click', e => {
    const b = e.target.closest('button'); if (!b) return;
    st[key] = key === 'year' ? +b.dataset.v : b.dataset.v;
    for (const x of b.parentNode.children) x.classList.toggle('on', x === b);
    render();
  });
document.addEventListener('click', e => {
  const n = e.target.closest('a.num, .barclick');
  if (n) { e.preventDefault(); drill(n.dataset.s, n.dataset.k, n.dataset.def, n.dataset.fund); return; }
  const fth = e.target.closest('#fntab thead th');
  if (fth && fth.dataset.fk) { const k = fth.dataset.fk; fnSort.dir = fnSort.k === k ? -fnSort.dir : (k === 'name' ? 1 : -1); fnSort.k = k; renderFn(); return; }
  const dth = e.target.closest('#doltab thead th');
  if (dth && dth.dataset.dk) { const k = dth.dataset.dk; dolSort.dir = dolSort.k === k ? -dolSort.dir : (k === 'name' ? 1 : -1); dolSort.k = k; renderDol(); return; }
  const nth = e.target.closest('#nstab thead th');
  if (nth && nth.dataset.nk) { const k = nth.dataset.nk; nsSort.dir = nsSort.k === k ? -nsSort.dir : (k === 'name' ? 1 : -1); nsSort.k = k; renderNs(); return; }
  const na = e.target.closest('a.ns');
  if (na) { e.preventDefault(); drillNs(na.dataset.s, na.dataset.t); return; }
  const an = e.target.closest('a.ast');
  if (an) { e.preventDefault(); drillNote(an.dataset.s); return; }
  const da = e.target.closest('a.dol');
  if (da) { e.preventDefault(); drillDol(da.dataset.s, da.dataset.g); return; }
  const cth = e.target.closest('#costtab thead th');
  if (cth && cth.dataset.ck) { const k = cth.dataset.ck; costSort.dir = costSort.k === k ? -costSort.dir : (k === 'name' ? 1 : -1); costSort.k = k; renderCost(); return; }
  const pth = e.target.closest('#perstab thead th');
  if (pth && pth.dataset.pk) { const k = pth.dataset.pk; persSort.dir = persSort.k === k ? -persSort.dir : (k === 'name' ? 1 : -1); persSort.k = k; renderPers(); return; }
  const pa = e.target.closest('a.pers');
  if (pa) { e.preventDefault(); drillPers(pa.dataset.s, pa.dataset.g); return; }
  const fa = e.target.closest('a.fn');
  if (fa) { e.preventDefault(); drillFn(fa.dataset.s, fa.dataset.g); return; }
  const ca = e.target.closest('a.cost');
  if (ca) { e.preventDefault(); drillCost(ca.dataset.s, ca.dataset.o); return; }
  const dd = e.target.closest('a.dist');
  if (dd) { e.preventDefault(); districtDetail(dd.dataset.s); return; }
  const th = e.target.closest('#alltab thead th');
  if (th && th.dataset.k) { st.dir = st.sort === th.dataset.k ? -st.dir : (th.dataset.k === 'name' ? 1 : -1); st.sort = th.dataset.k; renderAll(); }
});
document.getElementById('dolseg').addEventListener('click', e => {
  const b = e.target.closest('button'); if (!b) return;
  st.dol = b.dataset.v;
  for (const x of b.parentNode.children) x.classList.toggle('on', x === b);
  renderDol();
});
document.getElementById('scenbox').addEventListener('change', e => { st.scen = e.target.checked; render(); });
document.getElementById('wabox').addEventListener('change', e => { st.wa = e.target.checked; document.getElementById('walegend').style.display = st.wa ? '' : 'none'; render(); });
document.getElementById('scenshare').addEventListener('input', e => { st.share = +e.target.value / 100; render(); });
document.getElementById('scenreset').addEventListener('click', () => { st.share = null; render(); });
function syncScen() {   // the slider shows the share in use; its default is last year's split for the fund view
  const on = st.year === 2027, sh = scenShare(st.fund), lc = lastCuts(st.fund);
  document.getElementById('scenctl').classList.toggle('off', !on);
  document.getElementById('scenbox').disabled = !on;
  document.getElementById('scenbox').checked = st.scen;
  for (const id of ['scenshare', 'scenreset']) document.getElementById(id).disabled = !on || !st.scen;
  document.querySelector('#scenctl .slider').style.opacity = on && st.scen ? '' : '.45';
  document.getElementById('scenshare').value = Math.round(100 * sh);
  document.getElementById('scenval').textContent = Math.round(100 * sh) + '% = ' + f0(sh * D.scen.central_cut) + ' of ' + D.scen.central_cut + ' FTE' +
    (st.share == null ? ' (last year\'s split)' : ' (last year: ' + Math.round(100 * lc.share) + '%)');
}
document.getElementById('dlg').addEventListener('click', e => { if (e.target.id === 'dlg') e.target.close(); });
applyYear(); method(); render();
</script>
</body>
</html>
"""

out = os.path.join(OUT, 'index.html')
with open(out, 'w', encoding='utf-8', newline='\n') as f:
    f.write(PAGE.replace('__DATA__', json.dumps(data, separators=(',', ':')).replace('</', '<\\/')))
print('wrote', out, f'({os.path.getsize(out) // 1024} KB,', len(districts), 'districts)')
for year in YEARS:
    for d in districts:
        for v in ('gf', 'all'):
            x = d['by_year'][year].get(v)
            if not x or d['enr_by'].get(year) is None:
                continue
            e = d['enr_by'][year]
            L = sum(r['fte'] for r in x['rows'] if r['narrow'])
            S = sum(r['fte'] for r in x['rows'] if r['cat'] == 'school')
            print(f"  {year} {d['name']:22} {v:3} FY{x['fy']} {x['version']:8} enr {e:6} narrow L&M {L:6.1f} school {S:7.1f} | "
                  f"{1000 * L / e:4.2f} / {1000 * S / e:5.1f} per 1,000, ratio {S / L if L else 0:5.1f}")
