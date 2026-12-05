"""Massachusetts: every district's spending by function code, year-end actual, from DESE's End of Year Financial
Report (EOYR) as published on the Education-to-Career data hub: "District Expenditures by Function Code"
(https://educationtocareer.data.mass.gov/d/cnfs-edqq; the same figures as DESE's per-pupil expenditure reports).

One row per district, fiscal year and function (1110 school committee ... 9400 tuition to collaboratives), with
general fund ('gen_fund': school committee and municipal appropriations for schools) and grants, revolving and other
funds ('grnts_revolv') in separate columns: written as two fund_scope values. The data set also has a row per
function category (ADMN, LDRS, ...) and in/out-of-district totals (IIII, OODD, TTPP); those are not written, except
where a category exceeds its itemized functions (out-of-district transportation, ODTR, is mostly not itemized; a
few districts report other categories without their functions): the difference is written as '<category>-other'.

The EOYR's function schedule has no object split: object_group is 'total' throughout. Benefits and fixed charges
are their own functions (5100 retirement, 5200 insurance for active employees, ...), not spread over the other
functions, so L&M dollars here are salaries and non-salary costs without benefits. program_or_location 'all'.

ERS categories (data/ers/function_crosswalk_MA.csv): 1110-1430 L&M; 1450 district-wide administrative technology
shared services; 2110 (supervisory curriculum directors and department heads, district-wide and in schools) is
school_on_central and the summary's upper bound for L&M; operations (transportation, food, custodial, maintenance,
security, utilities), benefits/fixed charges (not by function), substitutes, athletics and out-of-district tuition
are left out of the denominator.

    python -I tools/fetch_state_finance_ma.py [--refresh] [--years 2025]
"""
import argparse, json, os, sys, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
from common import RAW, get
from state_finance_common import write_outputs, summarize, leaid_map

API = 'https://educationtocareer.data.mass.gov/resource/cnfs-edqq.json'
DIR = os.path.join(RAW, 'state_finance', 'MA')
SCOPE = {'gen_fund': 'general fund (school committee and municipal)', 'grnts_revolv': 'grants, revolving and other funds'}

XW = {  # function code: (ERS category, note)
    '1110': ('lm', 'school committee'), '1210': ('lm', 'superintendent'), '1220': ('lm', 'assistant superintendents'),
    '1230': ('lm', 'other district-wide administration'), '1410': ('lm', 'business and finance'),
    '1420': ('lm', 'human resources and benefits administration'), '1430': ('lm', 'legal services for the school committee'),
    '1435': ('excluded', 'legal settlements: one-time'),
    '1450': ('shared_services', 'district-wide administrative technology (IT)'),
    '2110': ('school_on_central', 'curriculum directors and department heads, supervisory: district-wide directors (ERS: L&M) and school '
                                  'department heads together; upper bound for L&M in the summary'),
    '2120': ('school', 'curriculum directors and department heads, non-supervisory'),
    '2130': ('shared_services', 'instructional technology leadership and training'),
    '2210': ('school', 'school leadership (principals, assistant principals, school office)'),
    '2250': ('shared_services', 'administrative technology and support in schools'),
    '2320': ('shared_services', 'medical/therapeutic services (ERS places therapists in shared services)'),
    '2324': ('excluded', 'substitutes (ERS excludes)'), '2325': ('excluded', 'substitutes (ERS excludes)'),
    '2351': ('school_on_central', 'professional development leadership'), '2352': ('school_on_central', 'instructional coaches'),
    '2354': ('school_on_central', 'stipends for teacher coaches'), '2356': ('school_on_central', 'professional development costs'),
    '2358': ('school_on_central', 'outside professional development providers'),
    '2720': ('school_on_central', 'testing and assessment'), '2800': ('shared_services', 'psychological services'),
    '3300': ('operations', 'transportation'), '3400': ('operations', 'food services'),
    '3510': ('excluded', 'athletics (ERS excludes)'), '3520': ('excluded', 'other student activities'),
    '3600': ('operations', 'school security'), '4400': ('shared_services', 'technology infrastructure and support, salaries'),
    '4450': ('shared_services', 'technology infrastructure and support, other'),
    '5550': ('operations', 'school crossing guards'),
    # category totals in excess of their itemized functions (ODTR in most districts; others in a few)
    'ODTR-other': ('operations', 'out-of-district transportation not itemized'),
    'COMM-other': ('excluded', 'community activities'),
    'ADMN-other': ('lm', 'administration not itemized by function (a few districts)'),
    'LDRS-other': ('school', 'instructional leadership not itemized'), 'TCHR-other': ('school', 'teachers not itemized'),
    'TSER-other': ('school', 'other teaching services not itemized'), 'MATL-other': ('school', 'instructional materials not itemized'),
    'GUID-other': ('school', 'guidance not itemized'), 'PDEV-other': ('school_on_central', 'professional development not itemized'),
    'SERV-other': ('excluded', 'pupil services not itemized (mixes transportation, food, health)'),
    'OPMN-other': ('operations', 'operations not itemized'), 'BENE-other': ('excluded', 'fixed charges not itemized'),
    'TUIT-other': ('excluded', 'tuition not itemized'),
}


def category(code):
    if code in XW: return XW[code]
    if code[:2] in ('23', '24', '27') or code[:1] == '2' or code in ('3100', '3200'):
        return 'school', 'instruction and student services in schools'
    if code[:1] == '4': return 'operations', 'operations and maintenance'
    if code[:1] == '5': return 'excluded', 'benefits and fixed charges for all staff (not by function)'
    if code[:1] == '9': return 'excluded', 'out-of-district tuition (charters, choice, special education placements)'
    return 'excluded', 'other'


ap = argparse.ArgumentParser()
ap.add_argument('--refresh', action='store_true')
ap.add_argument('--years', default='2025', help='fiscal (spring) years, 2025 = 2024-25')
a = ap.parse_args()

frames = []
for y in [int(v) for v in a.years.split(',')]:
    dest = os.path.join(DIR, f'cnfs-edqq_{y}.json')
    if os.path.exists(dest) and not a.refresh:
        R = json.load(open(dest, encoding='utf-8'))
    else:
        R, off = [], 0
        while True:
            q = urllib.parse.urlencode({'sy': str(y), '$limit': 50000, '$offset': off, '$order': ':id'})
            page = json.loads(get(f'{API}?{q}'))
            R += page; off += len(page)
            if len(page) < 50000: break
        os.makedirs(DIR, exist_ok=True)
        json.dump(R, open(dest, 'w', encoding='utf-8'))
    D = pd.DataFrame(R)
    assert len(D), f'no rows for {y}'
    for c in ('gen_fund', 'grnts_revolv', 'tot_exp'):
        D[c] = pd.to_numeric(D[c], errors='coerce').fillna(0.0)
    assert ((D.gen_fund + D.grnts_revolv - D.tot_exp).abs() <= 2).all(), 'funds do not add to the total'
    fn = D[D.func_code.str.fullmatch(r'\d{4}')]
    cat = D[D.func_code == D.func_cat_code].set_index(['dist_code', 'func_cat_code'])
    # residual of a category over its itemized functions
    s = fn.groupby(['dist_code', 'func_cat_code'])[['gen_fund', 'grnts_revolv']].sum()
    res = cat[['gen_fund', 'grnts_revolv']].sub(s.reindex(cat.index).fillna(0))  # tuition (TUIT) has no category row
    res = res[(res.abs() > 1).any(axis=1)].reset_index()
    res = res[~res.func_cat_code.isin(['IIII', 'OODD', 'TTPP'])]
    res['func_code'] = res.func_cat_code + '-other'
    assert set(res.func_code) <= set(XW), set(res.func_code) - set(XW)
    cname = D[D.func_code == D.func_cat_code].drop_duplicates('func_cat_code').set_index('func_cat_code').func_desc
    res['func_desc'] = res.func_cat_code.map(cname) + ' (not itemized)'
    res = res.merge(D[['dist_code', 'dist_name']].drop_duplicates('dist_code'), on='dist_code')
    fn = pd.concat([fn, res])
    tot = D[D.func_code == 'TTPP'].set_index('dist_code')
    chk = fn.groupby('dist_code')[['gen_fund', 'grnts_revolv']].sum().sum(axis=1) - tot[['gen_fund', 'grnts_revolv']].sum(axis=1)
    assert chk.abs().max() <= 50, f'functions do not add to TTPP (rounded to dollars): {chk.abs().max()}'
    L = fn.melt(id_vars=['dist_code', 'dist_name', 'func_code', 'func_desc'], value_vars=['gen_fund', 'grnts_revolv'],
                var_name='fund', value_name='amount')
    L = L[L.amount.abs() > 0.004]
    L['fiscal_year'] = y
    print(f'MA actual FY{y}: ${D[D.func_code == "TTPP"].tot_exp.sum() / 1e9:,.2f}B in {D.dist_code.nunique()} districts')
    frames.append(L)

L = pd.concat(frames)
M = {k.zfill(4): v for k, v in leaid_map('MA').items()}  # CCD's MA state ID is DESE's org code's first 4 digits
F = pd.DataFrame({'state': 'MA', 'fiscal_year': L.fiscal_year, 'basis': 'actual', 'state_dist_code': L.dist_code,
                  'leaid': L.dist_code.map(lambda c: M.get(c[:4], (None, None))[0]), 'district': L.dist_name,
                  'fund_scope': L.fund.map(SCOPE), 'function_code': L.func_code, 'function_name': L.func_desc,
                  'object_group': 'total', 'program_or_location': 'all', 'amount': L.amount})
names = F.drop_duplicates('function_code').set_index('function_code').function_name
X = pd.DataFrame([dict(state='MA', function_code=c, function_name=names[c], ers_category=category(c)[0], note=category(c)[1])
                  for c in names.index])
F = write_outputs(F, X, 'MA')
print('\nPriority districts (CCD 2024-25 enrollment; no object split, so L&M is total dollars without benefits):')
summarize(F, X, 'MA', lm_high=('2110',))
