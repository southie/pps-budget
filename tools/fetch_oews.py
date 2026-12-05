"""National fallback for average salaries: BLS Occupational Employment and Wage Statistics (OEWS), latest May estimates,
for the occupations central offices and schools employ, in the metro areas of PPS and its peers.

bls.gov's download pages refuse scripts (403), so this reads BLS's public data API (api.bls.gov, version 1: no key,
25 series per query, 25 queries a day), which serves OEWS series by area for all industries, and nationally by
industry. Each API response is cached in data/raw/oews/ (a rerun doesn't spend queries). Fetched here: the annual
mean wage of every occupation below in each area, and for the nation in NAICS 611100 (Elementary and Secondary
Schools) also employment and the annual median.

If the special-request files have been saved by browser into data/raw/oews/ (docs/finance-browser-recipe.md:
oesm25ma.zip metropolitan areas, oesm25st.zip states, oesm25in4.zip national industries, and the state x industry
research estimates for sector 61), they are read too, and give employment, mean and median for every area, and
state rows for industry 611100.

    python -I tools/fetch_oews.py [--refresh]
writes data/derived/state_salaries/OEWS.csv (area_type msa|state|national, area_code, area_name, occ_code, occ_name,
industry, tot_emp, a_mean, a_median, year) and data/derived/state_salaries/OEWS_district_msa.csv (PPS and the peers:
leaid, district, state, county, CCD's CBSA code and name)
"""
import argparse, glob, hashlib, json, os, sys, urllib.request, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
from common import RAW, DERIVED, UA

DIR = os.path.join(RAW, 'oews')
OUT = os.path.join(DERIVED, 'state_salaries')
API = 'https://api.bls.gov/publicAPI/v1/timeseries/data/'
OCC = {'119032': 'Education Administrators, Kindergarten through Secondary', '119039': 'Education Administrators, All Other',
       '113031': 'Financial Managers', '113121': 'Human Resources Managers', '113021': 'Computer and Information Systems Managers',
       '131071': 'Human Resources Specialists', '132011': 'Accountants and Auditors', '151211': 'Computer Systems Analysts',
       '151232': 'Computer User Support Specialists',
       '436014': 'Secretaries and Administrative Assistants, Except Legal, Medical, and Executive',
       '436011': 'Executive Secretaries and Executive Administrative Assistants', '433031': 'Bookkeeping, Accounting, and Auditing Clerks',
       '252021': 'Elementary School Teachers, Except Special Education',
       '252031': 'Secondary School Teachers, Except Special and Career/Technical Education'}
# CBSA (2023 delineation, as OEWS uses from May 2024) of PPS and each peer
MSA = {'38900': 'Portland-Vancouver-Hillsboro, OR-WA', '42660': 'Seattle-Tacoma-Bellevue, WA', '44060': 'Spokane-Spokane Valley, WA',
       '46140': 'Tulsa, OK', '36420': 'Oklahoma City, OK', '41700': 'San Antonio-New Braunfels, TX',
       '26420': 'Houston-Pasadena-The Woodlands, TX', '12420': 'Austin-Round Rock-San Marcos, TX', '17410': 'Cleveland, OH',
       '18140': 'Columbus, OH', '17140': 'Cincinnati, OH-KY-IN', '19740': 'Denver-Aurora-Centennial, CO', '14500': 'Boulder, CO',
       '19820': 'Detroit-Warren-Dearborn, MI', '14460': 'Boston-Cambridge-Newton, MA-NH', '12580': 'Baltimore-Columbia-Towson, MD',
       '47900': 'Washington-Arlington-Alexandria, DC-VA-MD-WV', '33340': 'Milwaukee-Waukesha, WI'}
STATES = {'41': 'Oregon', '53': 'Washington', '40': 'Oklahoma', '48': 'Texas', '39': 'Ohio', '08': 'Colorado', '26': 'Michigan',
          '25': 'Massachusetts', '24': 'Maryland', '55': 'Wisconsin'}
PEERS = ['4110040', '5307710', '5308250', '5308700', '4030240', '4022770', '4832940', '4819650', '4808940', '3904378', '3904380',
         '3904375', '0803360', '0802490', '2601103', '2502790', '2400090', '2400330', '2400420', '2400390', '5509600']
DTYPE = {'01': 'tot_emp', '04': 'a_mean', '13': 'a_median'}

ap = argparse.ArgumentParser()
ap.add_argument('--refresh', action='store_true')
a = ap.parse_args()
os.makedirs(DIR, exist_ok=True); os.makedirs(OUT, exist_ok=True)

# series: (area_type, area_code, industry, occ, datatype)
S = [('msa', m, '000000', o, '04') for m in MSA for o in OCC] + [('state', s, '000000', o, '04') for s in STATES for o in OCC]
S += [('national', '0000000', ind, o, dt) for ind in ('000000', '611100') for o in OCC for dt in (('01', '04', '13') if ind == '611100' else ('04',))]
sid = lambda t, area, ind, o, dt: 'OEU' + {'msa': 'M', 'state': 'S', 'national': 'N'}[t] + (area.zfill(7) if t == 'msa' else (area + '00000') if t == 'state' else area) + ind + o + dt
ids = {sid(*s): s for s in S}


def api(batch):
    key = hashlib.sha1(','.join(batch).encode()).hexdigest()[:16]
    f = os.path.join(DIR, f'api_{key}.json')
    if os.path.exists(f) and not a.refresh:
        return json.load(open(f, encoding='utf-8'))
    req = urllib.request.Request(API, data=json.dumps({'seriesid': batch}).encode(), headers={'User-Agent': UA, 'Content-Type': 'application/json'})
    r = json.loads(urllib.request.urlopen(req, timeout=120).read())
    if r.get('status') != 'REQUEST_SUCCEEDED':
        raise SystemExit(f'BLS API: {r.get("status")} {r.get("message")}')   # e.g. the daily query limit: rerun tomorrow (cached batches are kept)
    json.dump(r, open(f, 'w', encoding='utf-8'))
    return r


vals = {}
L = sorted(ids)
for i in range(0, len(L), 25):
    for s in api(L[i:i + 25])['Results']['series']:
        d = [x for x in s['data'] if x['period'] == 'A01']
        if d:
            x = max(d, key=lambda x: x['year'])
            vals[s['seriesID']] = (x['year'], x['value'])
rows = {}
for k, (t, area, ind, o, dt) in ids.items():
    r = rows.setdefault((t, area, ind, o), dict(area_type=t, area_code=area, industry=ind, occ_code=f'{o[:2]}-{o[2:]}', occ_name=OCC[o],
                                                 area_name=MSA.get(area) if t == 'msa' else STATES.get(area) if t == 'state' else 'United States'))
    if k in vals:
        y, v = vals[k]
        r['year'] = int(y)
        r[DTYPE[dt]] = pd.to_numeric(v, errors='coerce')   # '-' or '*' (suppressed) -> NaN
O = pd.DataFrame(rows.values())
O['source'] = 'BLS OEWS via api.bls.gov (annual mean; national 611100 also employment and median)'

# special-request files saved by browser, if any (all columns, every area)
def special_files():
    """(label, file object or path) for each data table: in a zip, every *_dl.xlsx except the owner-type tables
    (oesm25ma holds the metro and the balance-of-state tables; oesm25in4 the 3- and 4-digit industry tables)."""
    for z in sorted(glob.glob(os.path.join(DIR, 'oes*.zip'))):
        with zipfile.ZipFile(z) as f:
            for n in f.namelist():
                b = os.path.basename(n).lower()
                if b.endswith('_dl.xlsx') and 'owner' not in b:
                    yield os.path.basename(z), n, f.read(n)
    for x in sorted(glob.glob(os.path.join(DIR, 'oes_research*.xlsx'))):
        yield os.path.basename(x), os.path.basename(x), x


import io, re
for zname, n, src in special_files():
    try:
        X = pd.read_excel(io.BytesIO(src) if isinstance(src, bytes) else src, sheet_name=0, dtype=str)
    except Exception as e:
        print('could not read', zname, n, e); continue
    z = zname
    X.columns = [c.strip().upper() for c in X.columns]
    X = X[X.OCC_CODE.str.replace('-', '').isin(OCC)]
    at = X.get('AREA_TYPE', pd.Series('', index=X.index)).map({'1': 'national', '2': 'state', '3': 'msa', '4': 'msa', '6': 'msa'}).fillna('state')
    num = lambda c: pd.to_numeric(X[c].str.replace(',', ''), errors='coerce') if c in X else None
    F = pd.DataFrame(dict(area_type=at, area_code=X.get('AREA', X.get('PRIM_STATE')), area_name=X.get('AREA_TITLE'),
                          occ_code=X.OCC_CODE, occ_name=X.OCC_TITLE, industry=X.get('NAICS', '000000'),
                          tot_emp=num('TOT_EMP'), a_mean=num('A_MEAN'), a_median=num('A_MEDIAN'),
                          year=(int(re.search(r'20\d\d', z).group()) if re.search(r'20\d\d', z)
                                else 2000 + int(z[4:6]) if z[4:6].isdigit() else None),
                          source='BLS OEWS ' + z + ('' if n == z else ' ' + os.path.basename(n))))
    print(z, os.path.basename(n), len(F), 'rows')
    O = pd.concat([O, F], ignore_index=True)
cols = ['area_type', 'area_code', 'area_name', 'occ_code', 'occ_name', 'industry', 'tot_emp', 'a_mean', 'a_median', 'year', 'source']
for c in cols:
    if c not in O: O[c] = None
O = O[cols].drop_duplicates(['area_type', 'area_code', 'industry', 'occ_code', 'year', 'source'])
O.to_csv(os.path.join(OUT, 'OEWS.csv'), index=False, lineterminator='\n', float_format='%.0f')
print(len(O), 'rows,', O.a_mean.notna().sum(), 'with a mean wage ->', os.path.join(OUT, 'OEWS.csv'))

# PPS's and the peers' metro areas (CCD's CBSA)
cc = max(glob.glob(os.path.join(RAW, 'ccd_districts_20??.json')), key=lambda p: int(p[-9:-5]))
D = pd.DataFrame(json.load(open(cc, encoding='utf-8')))
D = D[D.leaid.isin(PEERS)][['leaid', 'lea_name', 'state_location', 'county_code', 'county_name', 'cbsa']].copy()
D['cbsa'] = D.cbsa.astype(str).str.replace(r'\.0$', '', regex=True)
D['cbsa_name'] = D.cbsa.map(MSA)
D.rename(columns={'lea_name': 'district', 'state_location': 'state'}).to_csv(os.path.join(OUT, 'OEWS_district_msa.csv'), index=False, lineterminator='\n')
miss = sorted(set(PEERS) - set(D.leaid))
print(len(D), 'districts mapped to CBSAs', '(not in CCD: ' + ', '.join(miss) + ')' if miss else '')
p = O[(O.area_type == 'msa') & (O.area_code == '38900') & (O.industry.fillna('000000') == '000000')]
p = p.sort_values('year').drop_duplicates('occ_code', keep='last').set_index('occ_code').sort_index().a_mean
print('Portland MSA annual mean:', ', '.join(f'{k} ${v:,.0f}' for k, v in p.items() if pd.notna(v)))
