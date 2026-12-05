"""Estimated ERS-style Leadership & Management (L&M) share and staffing per 1,000 students, from state files that report
staff by position for each district without separating schools from the district office (TX, OH, VA, KS, CA:
data/raw/state_staff/<ST>/, see docs/state-staff-downloads.csv).

Without a building split, L&M is the positions that sit at the district office by their title (superintendents and
deputies, directors, central business, HR, legal and communications staff, central clerical). Operations (food,
custodial, maintenance, trades, transportation, security), substitutes and extracurricular staff are left out of
the total, as ERS leaves them out. Each state's rules are in RULES below; a "low" and "high" L&M bracket the
positions whose place (central or school, L&M or operations) the state's categories don't settle.

    python -I analysis/lm_by_position.py
writes data/derived/lm_by_position.csv and prints the A-H candidates these states cover against slides 6, 10 and 14
"""
import json, os, re, sys, warnings
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools'))
import pandas as pd
from common import ROOT, DERIVED

warnings.filterwarnings('ignore')
RAW = os.path.join(ROOT, 'data', 'raw', 'state_staff')
out = []


def add(st, code, name, total, lm_low, lm_high, exec_dir, note=''):
    out.append(dict(state=st, state_dist_code=code, district=name, total_fte=total, lm_low=lm_low, lm_high=lm_high,
                    exec_director=exec_dir, note=note))


# ---- Texas: PEIMS staff FTE by role, 2025-26 (campus and central roles are separate codes)
t = pd.read_csv(os.path.join(RAW, 'TX', 'Staff Salary FTE Report_Statewide_Districts_2025-2026.csv'), skiprows=6, dtype=str)
t.columns = [c.strip() for c in t.columns]
t = t[t.Staff_Category.notna() & ~t.Staff.fillna('').str.startswith('TOTAL')]
t['fte'] = pd.to_numeric(t['FTE Count'].str.replace(',', ''), errors='coerce').fillna(0)
TX_OPS = {'CHILD NUTRITION', 'CUSTODIAL-STAFF SRV IN AUX/SPT', 'ELECTRICIAN', 'HVAC', 'MAINTENANCE-STF SRV IN AUX/SPT', 'PAINTER',
          'PLUMBER', 'SAFETY/SECURITY', 'TRANSPORTATION', 'OTHR NON-EXEMPT AUX INC VOLUNT', 'FOOD SERVICE PROFESSIONAL',
          'MAINTENANCE-SRV IN PRF/MGT RLE', 'SECURITY', 'ATHLETICS - OTHR THAN ATHL DIR'}
TX_LM = {'SUPERINTENDENT/CAO/CEO/PRESDNT', 'ASST/ASSOC/DEPUTY SUPERINTEND.', 'BUSINESS MANAGER', 'DIST INSTR PGM DIR OR EXC DIR',
         'BUSNESS/FINANCE CLERICAL', 'CENTRAL OFFICE/CLERICAL', 'HUMAN RESOURCES (CRT-HR SPECIA', 'BUSINESS SERVICES PROFESSIONAL',
         'COMMUNICATIONS PROFESSIONAL', 'LEGAL SERVICES'}
TX_LM_MAYBE = {'OTHR LEA EXEMPT PROFESSNAL AUX'}   # district-level exempt professionals: coordinators and specialists, some in operations or IT
for (code, name), g in t.groupby(['District', 'District Name']):
    f = g.groupby('Staff').fte.sum()
    tot = f[~f.index.isin(TX_OPS)].sum()
    lo = f[f.index.isin(TX_LM)].sum()
    add('TX', code, name, tot, lo, lo + f[f.index.isin(TX_LM_MAYBE)].sum(),
        f.get('ASST/ASSOC/DEPUTY SUPERINTEND.', 0) + f.get('DIST INSTR PGM DIR OR EXC DIR', 0))

# ---- Ohio: EMIS FTE by position code, FY2025 (district totals only)
o = pd.read_csv(os.path.join(RAW, 'OH', 'Ave Salary Median Salary Total FTE by Position-Export.csv'), encoding='utf-16', sep='\t')
o.columns = ['entity', 'position', 'date', 'avg', 'median', 'fte']
o['fte'] = pd.to_numeric(o.fte.astype(str).str.replace(',', ''), errors='coerce').fillna(0)
o['code'] = pd.to_numeric(o.position.str.extract(r'\((\d{3})\)\s*$')[0], errors='coerce')
o['irn'] = o.entity.str.extract(r'\((\d{6})\)\s*$')[0]
for (irn, ent), g in o[o.irn.notna()].groupby(['irn', 'entity']):
    c = g.groupby('code').fte.sum()
    ops = c[(c.index >= 600) | c.index.isin([225, 801, 802])].sum()   # trades, operative, service; substitutes; advisors, coaches
    tot = g.fte.sum() - ops
    adm = c[(c.index >= 100) & (c.index < 200) & ~c.index.isin([104, 108, 116])].sum()   # administrators other than principals and APs
    lo = adm + c.get(301, 0) + c.get(319, 0)                                            # + accounting, public relations
    hi = lo + 0.15 * c.get(502, 0) + c.get(501, 0) * 0.5                                # + a share of clerical and bookkeeping (schools' and central's are one code)
    add('OH', irn, re.sub(r'\s*\(\d{6}\)$', '', ent), tot, lo, hi, c.get(103, 0) + c.get(115, 0),
        'supervisors/managers (110) counted as L&M though some run operations; clerical not split')

# ---- Virginia: Superintendent's Annual Report, tables 18-19, FY2025 (2024-25)
t18 = pd.read_excel(os.path.join(RAW, 'VA', 'table-18-fy25.xlsx'), header=None).iloc[6:]
t19 = pd.read_excel(os.path.join(RAW, 'VA', 'table-19-fy25.xlsx'), header=None).iloc[7:]
num = lambda s: pd.to_numeric(s, errors='coerce').fillna(0)
t18 = t18[pd.to_numeric(t18[0], errors='coerce').notna()]; t19 = t19[pd.to_numeric(t19[0], errors='coerce').notna()]
t19 = t19.set_index(t19[0].astype(int))
for _, r in t18.iterrows():
    code = int(r[0]); v = num(r)
    if code not in t19.index:
        continue
    s = num(t19.loc[code])
    instr = s[6] + s[12] + s[20] + s[22]                            # principals, APs, all instructional positions, teacher aides
    t18keep = v[2:6].sum() + v[6:9].sum() + v[9:12].sum()           # instruction, administration/attendance/health, technology
    lo = v[2] + v[6] + v[7]                                         # instruction administrators; administration's administrators and clerical
    add('VA', str(code).zfill(3), str(r[1]).strip(), instr + t18keep, lo, lo + v[8], v[6],
        "high adds administration's other professionals, which include health staff")

# ---- Kansas: KSDE licensed and nonlicensed personnel FTE, 2025-26
kl = pd.read_excel(os.path.join(RAW, 'KS', 'school_fin_rpt_licensed_2025-26.xls'), header=3)
kl.columns = [str(c).replace('\n', ' ').strip() for c in kl.columns]
kn = pd.read_excel(os.path.join(RAW, 'KS', 'school_fin_rpt_nonlicensed_2025-26.xls'), header=None, skiprows=7)
kn = kn[[0, 1, 2, 4]]; kn.columns = ['org', 'name', 'type', 'fte']
kn['fte'] = pd.to_numeric(kn.fte.astype(str).str.replace(',', ''), errors='coerce').fillna(0)
kn = kn[kn.org.astype(str).str.match(r'D\d{4}$') & (kn.type != 'TOTAL')]
KS_OPS = lambda ty: bool(re.match(r'(Maintenance and Operation|Food Service|Transportation):', ty)) or ty in (
    'All Other:Security Officers', 'All Other:School Resource Officer', 'All Other: Rule 10 Coaches')
for _, r in kl[kl['Org #'].astype(str).str.match(r'D\d{4}$')].iterrows():
    org = r['Org #']; n = kn[kn.org == org].groupby('type').fte.sum()
    lic_lm = sum(r[c] for c in ['Supt', 'Asst Supt', 'Admin Asst', 'Special Ed Dir', 'Health Dir', 'CTE Dir', 'Instruction Coord', 'Other Dir'])
    non_lm = sum(n.get(k, 0) for k in ['Assistant Superintendents', 'Business Managers', 'Business Services (A):Directors/Coordinators/Supervisors (B)',
                                         'Business Services (A):All Other Personnel', 'Other:Directors/Coordinators/Supervisors (B)',
                                         'All Other:Secretarial/Clerical (Central Admin.)'])
    tot = r['Total'] + n[[k for k in n.index if not KS_OPS(k)]].sum()
    add('KS', org, r['Organization Name'], tot, lic_lm + non_lm,
        lic_lm + non_lm + r['Curriculum Spec'] + n.get('Technology:Directors/Coordinators/Supervisors (B)', 0)
        + n.get('All Other:Secretarial/Clerical (Student Support Service)', 0),
        r['Asst Supt'] + n.get('Assistant Superintendents', 0) + r['Special Ed Dir'] + r['Other Dir'], 'exec: assistant superintendents and directors')

# ---- California: certificated staff (headcount, 2025-26) and classified staff FTE (2025-26), district-run schools
s = pd.read_csv(os.path.join(RAW, 'CA', 'stre2526.txt'), sep='\t', dtype=str, encoding='latin-1')
s = s[(s['Staff Gender'] == 'ALL') & (s['School Grade Span'] == 'ALL') & (s['DASS'] == 'ALL')]
s['n'] = pd.to_numeric(s['Total Staff'], errors='coerce').fillna(0)
s['cd'] = s['County Code'].str.zfill(2) + s['District Code'].str.zfill(5)
dist = s[(s['Aggregate Level'] == 'D') & (s['Charter School'] == 'N')].pivot_table(index='cd', columns='Staff Type', values='n', aggfunc='sum').fillna(0)
sch = s[(s['Aggregate Level'] == 'S') & (s['Charter School'] == 'N')].pivot_table(index='cd', columns='Staff Type', values='n', aggfunc='sum').fillna(0)
charter_schools = set((s[(s['Aggregate Level'] == 'S') & (s['Charter School'] == 'Y')]['cd'] + s['School Code'].fillna('').str.zfill(7)))
names = s[s['Aggregate Level'] == 'D'].drop_duplicates('cd').set_index('cd')['District Name']
c = pd.read_csv(os.path.join(RAW, 'CA', 'cbedsora25a.txt'), sep='\t', dtype=str, encoding='latin-1')
c = c[~c.CdsCode.isin(charter_schools) & (c.Description != 'Rider Demographics')]
c['fte'] = pd.to_numeric(c.Total, errors='coerce').fillna(0); c['cd'] = c.CdsCode.str[:7]
c['kind'] = c.Description.str.replace(r'^(Male|Female|Nonbinary) ', '', regex=True)
cl = c.pivot_table(index=['cd', 'Level'], columns='kind', values='fte', aggfunc='sum').fillna(0)
for cd in dist.index:
    d = dist.loc[cd]; sc = sch.loc[cd] if cd in sch.index else pd.Series(0, index=dist.columns)
    office_adm = max(0, d.get('ADM', 0) - sc.get('ADM', 0))
    D = cl.loc[(cd, 'D')] if (cd, 'D') in cl.index else pd.Series(dtype=float)
    S = cl.loc[(cd, 'S')] if (cd, 'S') in cl.index else pd.Series(dtype=float)
    tot = d.get('ALL', 0) + D.get('Paraprofessionals', 0) + S.get('Paraprofessionals', 0) + D.get('Office/Clerical Staff', 0) + S.get('Office/Clerical Staff', 0)
    lo = office_adm + D.get('Office/Clerical Staff', 0)
    add('CA', cd, names.get(cd, cd), tot, lo, lo + max(0, d.get('OTH', 0) - sc.get('OTH', 0)) * 0.5, None,
        "certificated are headcounts; other classified staff (operations, IT, business) left out of the total; high adds half the office's 'other' certificated")

# ---- Florida: Staff in Florida's Public Schools, 2025-26 survey 2 (full-time headcounts by EEO category; teachers
# from the average salary file). Other instructional staff (counselors, media specialists) aren't in these files.
def fl_sheet(f, sheet, cols):
    d = pd.read_excel(os.path.join(RAW, 'FL', f), sheet_name=sheet, header=None)
    hi = next(i for i in range(8) if str(d.iloc[i, 0]).strip().upper().startswith('DIST'))
    d = d.iloc[hi + 1:]; d = d[pd.to_numeric(d[0], errors='coerce') > 0]
    return d.set_index(d[0].astype(int))[cols].apply(pd.to_numeric, errors='coerce').fillna(0).assign(name=d[1].values)
fa = fl_sheet('ARAdminDistStaff2526.xlsx', 'Admin_Staff_by_Assignment', list(range(2, 11)))
fs = fl_sheet('ARSSupportDistStaff2526.xlsx', 'Support_Staff_by_Assignment', list(range(2, 10)))
ft = fl_sheet('2526FLDistStSalaries.xlsx', 'Teachers', [3])
fx = fl_sheet('2526FLDistStSalaries.xlsx', 'Supt_Asst_Sch', [5])
for k in fa.index:
    if k not in fs.index:
        continue
    a, s = fa.loc[k], fs.loc[k]
    lo = a[4] + a[5]                                          # officials, administrators and managers; supervisors of instruction
    tot = a[10] + s[9] - s[6] - s[7] - s[8] + (ft.loc[k, 3] if k in ft.index else 0)   # less service, crafts, laborers
    add('FL', str(k), a['name'], tot, lo, lo + 0.25 * s[5], fx.loc[k, 5] if k in fx.index else None,
        'full-time headcounts; high adds a quarter of administrative support workers (schools and central are one category)')

# ---- Idaho: All Staff Salary Summary, 2025-26 (FTE by activity, certified and non-certified)
ix = pd.read_excel(os.path.join(RAW, 'ID', '2025-2026-All-Staff-Salary-Summary.xlsx'), sheet_name=None, header=None)
ii = pd.concat([ix[s].iloc[2:, [0, 1, 2, 4]] for s in ('Certified Assign Location', 'Non-Certified Assign Location')])
ii.columns = ['id', 'name', 'act', 'fte']
ii = ii[pd.to_numeric(ii.id, errors='coerce').notna()]
ii['fte'] = pd.to_numeric(ii.fte, errors='coerce').fillna(0)
ii['act'] = ii.act.astype(str).str.replace(r'[^\x20-\x7e]', '-', regex=True).str.strip()
ID_OPS = r'^(Building/Grounds|Child Nutrition|Custodia|Pupil Transportation|Bus |Safe Environment|Athletic)'
ID_LM = {'Superintendent', 'Asst. Superintendent', 'Director', 'Supervisor/Coordinator', 'Business Manager/District Clerk',
         'Clerk - Board Of Trustees', 'Human Resources', 'Office Support Personnel - District', 'Public Information'}
for (k, name), g in ii.groupby(['id', 'name']):
    f = g.groupby('act').fte.sum()
    lo = f[f.index.isin(ID_LM)].sum()
    add('ID', str(int(k)).zfill(3), name, f[~f.index.str.match(ID_OPS)].sum(), lo, lo + f.get('Instructional Coordinator', 0),
        f.get('Asst. Superintendent', 0) + f.get('Director', 0), "district-authorized charters' staff are included")

# ---- Utah: USBE licensed and classified staff FTE, 2024-25 (EDFacts categories, so close to CCD's); names only
ul = pd.read_excel(os.path.join(RAW, 'UT', '2025LicensedStaffFTESchoolYear.xlsx'), header=1)
uc = pd.read_excel(os.path.join(RAW, 'UT', '2025FTEClassifiedStaffCategory.xlsx'), header=2)
ul.columns = [str(c).strip() for c in ul.columns]; uc.columns = [str(c).strip() for c in uc.columns]
uc = uc.set_index(uc.Agency.astype(str).str.strip()); uc = uc[~uc.index.duplicated()]   # Canyons and Terra Academy are listed twice: first kept
ut_ccd = pd.DataFrame(json.load(open(os.path.join(ROOT, 'data', 'raw', 'ccd_districts_2024.json'))))
ut_ccd = ut_ccd[ut_ccd.state_location == 'UT'].set_index('lea_name').state_leaid.str[3:]
for _, r in ul.iterrows():
    n = str(r.Agency).strip()
    if n not in uc.index or n not in ut_ccd.index:
        continue
    c = uc.loc[n]
    lo = r['LEA Administrators'] + c['LEA Administration [1]']
    add('UT', ut_ccd[n], n, r['Total FTEs'] + c['Total'] - c['Other Support Staff'], lo, lo + c['LEA Support [2]'], None,
        "classified 'other support staff' (mostly operations) left out")

# ---- Louisiana: Annual Financial and Statistical Report item 6, 2023-24 (full-time staff: district administration,
# school administration, teachers, instructional support, other support). Operations can't be separated.
la = pd.read_excel(os.path.join(RAW, 'LA', '2023-24 AFSR', 'AFSR Item6 PUBLIC FT STAFF 2023.XLSX'), dtype=str)
la = la[la.GRPFORITEM6 == 'Total']
for _, r in la.iterrows():
    v = lambda c: float(r[c])
    add('LA', r.SPONSORCD.zfill(3), r.SponsorName, v('num_total'), v('num_admin_dist'), v('num_admin_dist'), None,
        '2023-24; the total includes operations staff (in "support staff"), so the share reads low')

# ---- Georgia: GOSA certified personnel, 2024-25 (certified staff FTE by school; 8010 = central office). Certified
# staff only: central clerical and other classified L&M staff are missing, so the share reads low.
gp = pd.read_csv(os.path.join(RAW, 'GA', 'CERTIFIED_PERSONNEL_2024-25_2026-02-19_00_32_04.csv'), dtype=str)
gp = gp[(gp.DATA_CATEGORY == 'Positions') & (gp.DATA_SUB_CATEGORY == 'Number') & (gp.INSTN_NUMBER != 'ALL')]
gp['n'] = pd.to_numeric(gp.MEASURE, errors='coerce').fillna(0)
for (k, name), g in gp.groupby(['SCHOOL_DSTRCT_CD', 'SCHOOL_DSTRCT_NM']):
    lm = g[(g.INSTN_NUMBER == '8010') & (g.EMPLOYEE_TYPE == 'Administrators')].n.sum()
    add('GA', k, name, g.n.sum(), lm, lm, None, 'certified staff only (central office administrators / all certified FTE)')

# ---- Tennessee: Annual Statistical Report 2024-25, tables 3-1, 3-2 (licensed FTE), 4-1, 4-2 (other staff, counts)
def tn(t, first):
    d = pd.read_excel(os.path.join(RAW, 'TN', 'asr', 'Excel', t), header=None)
    d = d[pd.to_numeric(d[0], errors='coerce').notna() & d[first].notna()]
    return d.set_index(pd.to_numeric(d[0]).astype(int))
t31, t32, t41, t42 = tn('TABLE 3_1  24-25.xlsx', 1), tn('TABLE 3_2  24-25.xlsx', 1), tn('TABLE 4_1  24-25.xlsx', 1), tn('TABLE 4_2  24-25.xlsx', 2)
for k in t32.index:
    if k == 0 or k not in t41.index or k not in t42.index:
        continue
    n = lambda tb, c: float(pd.to_numeric(tb.loc[k, c], errors='coerce') or 0)
    lo = n(t32, 7) + n(t32, 8) + n(t42, 11)                       # superintendent, assistant superintendents, central office admin
    hi = lo + n(t31, 8) + n(t42, 7)                               # + supervisors of instruction, data processing
    other = sum(n(t41, c) for c in (2, 3, 4, 5, 8)) + sum(n(t42, c) for c in (3, 4, 5, 6, 7, 10, 11))   # no plant, custodians, transport, food, SROs, safety
    add('TN', str(k).zfill(5), t32.loc[k, 1], n(t32, 10) + other, lo, hi, n(t32, 8),
        'licensed FTE plus other staff counts; tables 4-1/4-2 omit staff some districts get through city or county government')

# ---- North Carolina: Statistical Profile table A6, Public School Personnel Summary, 2025-26 (positions by LEA, all funds)
nc = pd.read_csv(os.path.join(RAW, 'NC', 'Personnel Summary_A6_2026.csv'), dtype={'LEA': str})
nc['cls'] = nc.AssignmentClassification.str.strip()
for (k, name), g in nc.groupby(['LEA', 'LEA Name']):
    f = g.groupby('cls').TotalFund.sum()
    lo = f.get('Official Adm., Mgrs.', 0)
    add('NC', k, name, f.sum() - sum(f.get(c, 0) for c in ('Service Workers', 'Skilled Crafts', 'Laborers, Unskilled')), lo,
        lo + f.get('Consultant, Supervisor', 0) + 0.25 * f.get('Clerical, Secretarial', 0), None,
        'positions; officials/administrators/managers stand in for the central office; high adds consultants/supervisors and a quarter of clerical')

O = pd.DataFrame(out)
O['lm_low_share'] = O.lm_low / O.total_fte; O['lm_high_share'] = O.lm_high / O.total_fte

# join to NCES through CCD's state_leaid
ccd = pd.DataFrame(json.load(open(os.path.join(ROOT, 'data', 'raw', 'ccd_districts_2024.json'))))[['leaid', 'state_leaid']]
ccd['st'] = ccd.state_leaid.str[:2]; ccd['code'] = ccd.state_leaid.str[3:]
ccd.loc[ccd.st == 'CA', 'code'] = ccd.loc[ccd.st == 'CA', 'code'].str.zfill(7)
ccd.loc[ccd.st == 'VA', 'code'] = ccd.loc[ccd.st == 'VA', 'code'].str.zfill(3)
O = O.merge(ccd[['st', 'code', 'leaid']], left_on=['state', 'state_dist_code'], right_on=['st', 'code'], how='left').drop(columns=['st', 'code'])
O.to_csv(os.path.join(DERIVED, 'lm_by_position.csv'), index=False, lineterminator='\n', float_format='%.4f')
print(len(O), 'districts,', O.leaid.notna().sum(), 'matched to NCES ->', os.path.join(DERIVED, 'lm_by_position.csv'))

E = json.load(open(os.path.join(ROOT, 'data', 'ers', 'ers_budget_benchmarking_fall_2026.json'), encoding='utf-8'))
s10 = dict(zip(E['slide10_pct_staff_leadership_management']['columns'], E['slide10_pct_staff_leadership_management']['values']))
s6 = dict(zip(E['columns'], E['slide6_total_fte_adjusted_to_pps_enrollment']['values']))   # slide 6 shares slide 5's columns
s14 = dict(zip(E['slide14_exec_director_fte_raw']['columns'], E['slide14_exec_director_fte_raw']['values']))
Cand = pd.read_csv(os.path.join(DERIVED, 'ers_match_candidates.csv'), dtype={'leaid': str})
C = Cand[Cand['rank'] <= 8].merge(O, on='leaid', suffixes=('', '_st'))
print('\nletter  candidate (slide 5 score)            L&M est. (ERS)        FTE/1,000 students (ERS)   exec/dir (ERS)')
for _, r in C.sort_values(['letter', 'score']).iterrows():
    per = r.total_fte / r.enrollment_district_managed * 1000
    ex = '' if pd.isna(r.exec_director) else f'{r.exec_director:.0f}'
    print(f"{r.letter}  {r.district[:26]:26} {r.state} ({r.score:4.1f})  {r.lm_low_share:5.1%}-{r.lm_high_share:5.1%} ({s10[r.letter]:.1%})   "
          f"{per:6.1f} ({s6[r.letter] / 39805 * 1000:5.1f})           {ex:>4} ({s14[r.letter]})")
