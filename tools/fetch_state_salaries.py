"""Average salaries by position from state files that report district totals (no person-level data), and PPS's own
averages, in the format of tools/salaries_common.py. Washington and Oklahoma (person x assignment files) are done by
their staffing fetchers' salary pass: `python -I tools/fetch_state_staff_wa.py --salaries`, `... _ok.py --salaries`.

  TX  TEA PEIMS "Staff Salaries and FTE Counts" (data/raw/state_staff/TX, 2024-25 and 2025-26): district x role, FTE
      and total base pay. location all (central and campus roles are separate codes).
  OH  ODEW Education Staff Demographics and Jobs export (FY2025): district x EMIS position, average and median
      salary and FTE. location all; clerical (502) mixes school and central staff.
  CO  CDE staff statistics average salary reports (2024-25, 2025-26): teachers (non-charter), principals and
      assistant principals together ("Principal" job codes), superintendents. No central-office categories.
  FL  FLDOE average salaries for select positions (2025-26): district x position, average salary and number employed
      (headcount, used as fte). location all.
  ID  SDE All Staff Salary Summary (2025-26): district x activity, FTE, base and total salaries; "Office Support
      Personnel - District" vs "- Building" separates central from school clerical.
  TN  TDOE Annual Statistical Report table 5 (2024-25): average salary of licensed educators, instructional personnel,
      classroom teachers, principals and superintendents (no FTE).
  MD  MSDE Analysis of Professional Salaries (October 2025, PDF table 1): mean salary of professional staff by
      position (no FTE; noninstructional staff aren't covered). Downloaded here.
  MA  DESE district indicators (Socrata er3w-dyti): average teacher salary and teacher FTE, 2018-2025.
  OR  PPS only: 2026-27 Adopted Budget, General Fund salaries / budgeted FTE by employee type, with the payroll load
      (data/pps/budget_2027_28_reductions.json). ODE publishes no salaries by position.

    python -I tools/fetch_state_salaries.py [--states TX,OH,CO,FL,ID,TN,MD,MA,OR]
writes data/derived/state_salaries/<ST>.csv
"""
import argparse, json, os, re, sys, urllib.parse, warnings
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
from common import ROOT, RAW, get, ccd_districts
from salaries_common import write_salaries

warnings.filterwarnings('ignore')
SD = os.path.join(RAW, 'state_staff')
num = lambda s: pd.to_numeric(pd.Series(s).astype(str).str.replace(r'[$,\s]', '', regex=True), errors='coerce')


def frame(st, year, code, name, job, group, fte, avg, basis, src, location='all', leaid=None, benefits=None):
    n = max([len(v) for v in (code, name, job, group, fte, avg, location) if hasattr(v, '__len__') and not isinstance(v, str)] or [1])
    return pd.DataFrame(dict(state=st, school_year=year, leaid=leaid, state_dist_code=code, district=name, location=location,
                             job_class=job, salary_group=group, fte=fte, avg_salary=avg, salary_basis=basis,
                             benefits_avg=benefits, source=src), index=range(n))


def lea(st, codes, fix=lambda s: s):
    C = ccd_districts(st)
    return pd.Series(codes).map(dict(zip(C.state_leaid.map(fix), C.leaid))).values


# ---------------- Texas ----------------
TX_GROUP = {'SUPERINTENDENT/CAO/CEO/PRESDNT': 'lm_exec', 'ASST/ASSOC/DEPUTY SUPERINTEND.': 'lm_exec',
            'BUSINESS MANAGER': 'lm_coord_manager', 'DIR -PERSONNEL/HUMAN RESOURCES': 'lm_coord_manager',
            'DIST INSTR PGM DIR OR EXC DIR': 'lm_coord_manager', 'TAX ASSESSOR AND/OR COLLECTOR': 'lm_coord_manager',
            'TEACHER SUPERVISOR': 'lm_coord_manager',
            'HUMAN RESOURCES (CRT-HR SPECIA': 'lm_individual_contributor', 'BUSINESS SERVICES PROFESSIONAL': 'lm_individual_contributor',
            'COMMUNICATIONS PROFESSIONAL': 'lm_individual_contributor', 'LEGAL SERVICES': 'lm_individual_contributor',
            'INTERNAL AUDITOR': 'lm_individual_contributor', 'RESEARCH/EVALUATN PROFESSIONAL': 'lm_individual_contributor',
            'OTHR LEA EXEMPT PROFESSNAL AUX': 'lm_individual_contributor',
            'BUSNESS/FINANCE CLERICAL': 'lm_clerical', 'CENTRAL OFFICE/CLERICAL': 'lm_clerical',
            'LEA/CMP INFO TECH PROFESSIONAL': 'shared_services', 'INFORMATION TECHNOLOGY TECHNIC': 'shared_services',
            'WAREHOUSE': 'shared_services', 'INSTRUCT MATERIALS COORDINATOR': 'shared_services',
            'PRINCIPAL': 'school_admin', 'ASSISTANT PRINCIPAL': 'school_admin', 'REGISTRAR': 'school_support'}
TX_OTHER = {'CHILD NUTRITION', 'CUSTODIAL-STAFF SRV IN AUX/SPT', 'ELECTRICIAN', 'HVAC', 'MAINTENANCE-STF SRV IN AUX/SPT', 'PAINTER',
            'PLUMBER', 'SAFETY/SECURITY', 'TRANSPORTATION', 'OTHR NON-EXEMPT AUX INC VOLUNT', 'FOOD SERVICE PROFESSIONAL',
            'MAINTENANCE-SRV IN PRF/MGT RLE', 'CUSTODIAL-SRV IN PROF/MGT ROLE', 'SECURITY', 'ATHLETICS - OTHR THAN ATHL DIR',
            'ATHLETIC DIRECTOR', 'ATHLETIC TRAINER', 'TEACHER RESIDENT'}


def tx():
    out = []
    for y, f in ((2025, 'Staff Salary FTE Report_Statewide_Districts_2024-2025.csv'), (2026, 'Staff Salary FTE Report_Statewide_Districts_2025-2026.csv')):
        t = pd.read_csv(os.path.join(SD, 'TX', f), skiprows=6, dtype=str)
        t.columns = [c.strip() for c in t.columns]
        t = t[t.Staff_Category.notna() & ~t.Staff.fillna('').str.startswith('TOTAL')]
        t['fte'] = num(t['FTE Count']).values; t['pay'] = num(t['Total Base Pay']).values
        t['grp'] = [TX_GROUP.get(s, 'other' if s in TX_OTHER else 'teacher' if c == 'TEACHING STAFF' else 'school_support')
                    for s, c in zip(t.Staff, t.Staff_Category)]
        t['job'] = t.Staff_Category + ' / ' + t.Staff
        t = t[t.fte > 0]
        out.append(frame('TX', y, t.District.values, t['District Name'].values, t.job.values, t.grp.values, t.fte.values,
                         (t.pay / t.fte).values, 'base', f'TEA PEIMS Staff Salaries and FTE Counts {y - 1}-{str(y)[2:]}',
                         leaid=lea('TX', t.District.values)))
    return pd.concat(out)


# ---------------- Ohio ----------------
def oh_group(c):
    if c in (109, 103, 112): return 'lm_exec'                                   # superintendent, assistant/deputy, treasurer
    if c in (101, 110, 113, 114, 115, 199): return 'lm_coord_manager'
    if c in (301, 319, 340): return 'lm_individual_contributor'                 # accounting, public relations, planning/research
    if c in (501, 502, 503, 504, 599): return 'lm_clerical'                     # bookkeeping, clerical (schools' and central's together)
    if c in (402, 407, 499): return 'shared_services'
    if c in (104, 108, 116, 122): return 'school_admin'
    if c in (212, 230): return 'teacher'
    if c >= 600 or c in (121, 225, 801, 802): return 'other'                     # trades, operatives, service; building managers; substitutes; advisors and coaches
    return 'school_support'


def oh():
    o = pd.read_csv(os.path.join(SD, 'OH', 'Ave Salary Median Salary Total FTE by Position-Export.csv'), encoding='utf-16', sep='\t')
    o.columns = ['entity', 'position', 'date', 'avg', 'median', 'fte']
    o['code'] = pd.to_numeric(o.position.str.extract(r'\((\d{3})\)\s*$')[0], errors='coerce')
    o['irn'] = o.entity.str.extract(r'\((\d{6})\)\s*$')[0]
    o = o[o.irn.notna()]
    o['grp'] = [oh_group(c) if pd.notna(c) else 'school_support' for c in o.code]
    return frame('OH', 2025, o.irn.values, o.entity.str.replace(r'\s*\(\d{6}\)$', '', regex=True).values, o.position.str.strip().values,
                 o.grp.values, num(o.fte).values, num(o.avg).values, 'base',
                 'ODEW Education Staff Demographics and Jobs report, average salary by position (FY2025)', leaid=lea('OH', o.irn.values))


# ---------------- Colorado ----------------
def co_sheet(f, sheet=0):
    d = pd.read_excel(os.path.join(SD, 'CO', f), sheet_name=sheet, header=None)
    h = next(i for i in range(6) if 'LEA' in ' '.join(d.iloc[i].astype(str)))
    d.columns = [re.sub(r'\s+', ' ', str(c)).strip() for c in d.iloc[h]]
    d = d.iloc[h + 1:]
    code = next(c for c in d.columns if c in ('LEA Code', 'LEA'))
    d = d[pd.to_numeric(d[code], errors='coerce').notna()].copy()
    d['code'] = d[code].astype(str).str.split('.').str[0].str.zfill(4)
    return d


def co():
    out = []
    src = 'CDE Staff Statistics, average salary reports'
    for y, tf, pf, sf, ts, ps, ss in ((2025, '2024-2025AverageTeacherSalaryandFTE33125.xlsx', '2024-2025AveragePrincipalSalaryFTEandHeadcount33125.xlsx',
                                      '2024-2025AverageSuperintendentSalaryFTEandHeadcount33125.xlsx', 0, 0, 0),
                                     (2026, '2025-2026_StaffStatistics_AverageSalaryReports.xlsx', '2025-2026_StaffStatistics_AverageSalaryReports.xlsx',
                                      '2025-2026_StaffStatistics_AverageSalaryReports.xlsx', 'Teacher', 'Principal', 'Superintendent')):
        t = co_sheet(tf, ts)
        fc = next(c for c in t.columns if c.startswith('Non-Charter') and 'FTE' in c); ac = next(c for c in t.columns if c.startswith('Non-Charter') and 'Salary' in c)
        out.append(frame('CO', y, t.code.values, t['LEA Name'].values, 'Teachers (non-charter schools)', 'teacher', num(t[fc]).values, num(t[ac]).values,
                         'base', src, location='school'))
        p = co_sheet(pf, ps)
        out.append(frame('CO', y, p.code.values, p['LEA Name'].values, 'Principals and assistant principals', 'school_admin',
                         num(p['FTE Principal']).values, num(p['Average Principal Salary']).values, 'base', src, location='school'))
        s = co_sheet(sf, ss)
        ac = next(c for c in s.columns if 'Salary' in c)
        out.append(frame('CO', y, s.code.values, s['LEA Name'].values, 'Superintendent', 'lm_exec', num(s['FTE']).values, num(s[ac]).values,
                         'base', src, location='office'))
    O = pd.concat(out)
    O['leaid'] = lea('CO', O.state_dist_code.values)
    return O


# ---------------- Florida ----------------
FL_GROUP = {'SUPERINTENDENT': 'lm_exec', 'DEPUTY/ASSOCIATE/ASSISTANT AREA SUPERINTENDENT FOR ADMIN': 'lm_exec',
            'BUSINESS/ FINANCE': 'lm_coord_manager', 'RESEARCH & EVALUATION': 'lm_coord_manager', 'STAFF SERVICES': 'lm_coord_manager',
            'CAREER & TECHNICAL EDUCATION': 'lm_coord_manager', 'EXCEPTIONAL EDUCATION': 'lm_coord_manager',
            'STUDENT SERVICES': 'lm_coord_manager', 'FEDERAL PROGRAMS': 'lm_coord_manager', 'CURRICULUM COORDINATOR': 'lm_coord_manager',
            'MANAGEMENT INFORMATION SERVICES': 'shared_services', 'TECHNOLOGY': 'shared_services', 'MEDIA SERVICES': 'shared_services',
            'COMPUTER SYSTEMS ANALYST': 'shared_services', 'COMPUTER PROGRAMMER': 'shared_services', 'DATA ENTRY OPERATOR': 'shared_services',
            'ACCOUNTANT': 'lm_individual_contributor',
            'BOOKKEEPER': 'lm_clerical', 'SECRETARY': 'lm_clerical', 'CLERK/ CLERK TYPIST': 'lm_clerical',
            'DEANS': 'school_admin', 'SPECIAL SCHOOL DIRECTORS': 'school_admin', 'TEACHER': 'teacher',
            'GUIDANCE': 'school_support', 'LIBRARIAN/MEDIA SPECIALIST': 'school_support', 'SCHOOL PSYCHOLOGIST': 'school_support',
            'SOCIAL WORKER': 'school_support', 'NURSE (LPN/ RN)': 'school_support', 'PARAPROFESSIONAL': 'school_support'}


def fl():
    x = pd.read_excel(os.path.join(SD, 'FL', '2526FLDistStSalaries.xlsx'), sheet_name=None, header=None)
    out = []
    for s, d in x.items():
        h = d.iloc[2].ffill().astype(str).str.replace(r'\s+', ' ', regex=True).str.strip(); k = d.iloc[3].astype(str).str.replace(r'\s+', ' ', regex=True)
        d = d.iloc[4:]; d = d[pd.to_numeric(d[0], errors='coerce') > 0]
        for j in range(2, d.shape[1]):
            if not k[j].startswith('AVERAGE SALARY'):
                continue
            pos = h[j]; n = next(i for i in range(j + 1, d.shape[1]) if k[i].startswith('NUMBER'))
            grp = FL_GROUP.get(pos, 'school_admin' if 'PRINCIPAL' in pos else 'other')   # facilities, transportation, food directors; trades; board members; instructional staff incl. teachers (TEACHER is its own row)
            code = d[0].astype(int).astype(str).str.zfill(2).values
            out.append(frame('FL', 2026, code, d[1].astype(str).str.strip().values, pos, grp, num(d[n]).values, num(d[j]).values, 'base',
                             'FLDOE average salaries for select positions 2025-26 (fte = number employed, headcount)'))
    O = pd.concat(out)
    O['leaid'] = lea('FL', O.state_dist_code.values)
    return O


# ---------------- Idaho ----------------
ID_GROUP = {'Superintendent': 'lm_exec', 'Asst. Superintendent': 'lm_exec', 'Director': 'lm_coord_manager',
            'Supervisor/Coordinator': 'lm_coord_manager', 'Business Manager/District Clerk': 'lm_coord_manager',
            'Charter Administration': 'lm_coord_manager', 'Human Resources': 'lm_individual_contributor',
            'Public Information': 'lm_individual_contributor', 'Grant Writer - Special Project Personnel': 'lm_individual_contributor',
            'Office Support Personnel - District': 'lm_clerical', 'Clerk - Board Of Trustees': 'lm_clerical',
            'Technology Services': 'shared_services', 'IT (Technology)/Data Analysis Services': 'shared_services',
            'Computer Technology Technician': 'shared_services', 'Purchasing/Warehouse Personnel': 'shared_services',
            'Instructional Coordinator': 'school_support', 'Principal': 'school_admin', 'Assistant Principal': 'school_admin',
            'Teacher': 'teacher', 'Head Teacher': 'teacher'}
ID_OTHER = r'^(Building/Grounds|Child Nutrition|Custodia|Pupil Transportation|Safe Environment|Athletic|Drivers)'


def id_():
    ix = pd.read_excel(os.path.join(SD, 'ID', '2025-2026-All-Staff-Salary-Summary.xlsx'), sheet_name=None, header=None)
    ii = pd.concat([ix[s].iloc[2:, [0, 1, 2, 4, 5, 6]] .set_axis(['id', 'name', 'act', 'fte', 'total', 'base'], axis=1)
                    for s in ('Certified Assign Location', 'Non-Certified Assign Location')])
    ii = ii[pd.to_numeric(ii.id, errors='coerce').notna()]
    for c in ('fte', 'total', 'base'): ii[c] = num(ii[c]).values
    ii['act'] = ii.act.astype(str).str.replace(r'[^\x20-\x7e]', '-', regex=True).str.replace(r'\s+', ' ', regex=True).str.strip()
    ii = ii.groupby(['id', 'name', 'act'], as_index=False)[['fte', 'total', 'base']].sum()
    ii = ii[ii.fte > 0]
    ii['grp'] = [ID_GROUP.get(a, 'other' if re.match(ID_OTHER, a) else 'school_support') for a in ii.act]
    ii['loc'] = ['office' if a.endswith('- District') else 'school' if a.endswith('- Building') else 'all' for a in ii.act]
    code = ii.id.astype(float).astype(int).astype(str).str.zfill(3).values
    src = 'Idaho SDE All Staff Salary Summary 2025-26 (by assignment location)'
    O = pd.concat([frame('ID', 2026, code, ii.name.str.strip().values, ii.act.values, ii.grp.values, ii.fte.values, (ii[b] / ii.fte).values,
                         b, src, location=ii['loc'].values) for b in ('base', 'total')])
    O['leaid'] = lea('ID', O.state_dist_code.values)
    return O


# ---------------- Tennessee ----------------
def tn():
    t = pd.read_excel(os.path.join(SD, 'TN', 'asr', 'Excel', 'TABLE 5  24-25.xlsx'), header=None, dtype={0: str})
    t = t[t[0].astype(str).str.fullmatch(r'\d{5}')]
    cols = {2: ('Licensed educators', 'other'), 3: ('Instructional personnel', 'other'), 4: ('Classroom teacher', 'teacher'),
            5: ('Principal', 'school_admin'), 6: ('Superintendent', 'lm_exec')}
    O = pd.concat([frame('TN', 2025, t[0].values, t[1].astype(str).str.strip().values, j, g, None, num(t[c]).values, 'base',
                         'TDOE Annual Statistical Report 2024-25, table 5 (no FTE)',
                         location='office' if g == 'lm_exec' else 'school' if g in ('teacher', 'school_admin') else 'all')
                   for c, (j, g) in cols.items()])
    O['leaid'] = lea('TN', O.state_dist_code.values)
    return O


# ---------------- Maryland ----------------
MD_PDF = ('https://msde.maryland.gov/about/Documents/DCAA/SSP/20252026Staff/2026-Analysis-of-Professional-Salaries-A.pdf',
          '2026-Analysis-of-Professional-Salaries-A.pdf')
MD_GROUP = {'Superintendent': ('lm_exec', 'office'), 'Deputy Superintendent': ('lm_exec', 'office'),
            'Associate, Area, and Assistant Superintendent': ('lm_exec', 'office'), 'Director': ('lm_exec', 'office'),   # as data/ers/position_crosswalk_MD.csv: directors are the third layer
            'Coordinator': ('lm_coord_manager', 'office'), 'Supervisor': ('lm_coord_manager', 'office'),
            'Principal': ('school_admin', 'school'), 'Assistant Principal': ('school_admin', 'school'),
            'Teacher': ('teacher', 'school')}
MD_CODE = {'Allegany': '01', 'Anne Arundel': '02', 'Baltimore City': '30', 'Baltimore': '03', 'Calvert': '04', 'Caroline': '05',
           'Carroll': '06', 'Cecil': '07', 'Charles': '08', 'Dorchester': '09', 'Frederick': '10', 'Garrett': '11', 'Harford': '12',
           'Howard': '13', 'Kent': '14', 'Montgomery': '15', "Prince George's": '16', "Queen Anne's": '17', 'Saint Mary\'s': '18',
           'Somerset': '19', 'Talbot': '20', 'Washington': '21', 'Wicomico': '22', 'Worcester': '23', 'SEED School': '32'}


def md():
    import pymupdf
    f = os.path.join(SD, 'MD', MD_PDF[1]); get(MD_PDF[0], f)
    doc = pymupdf.open(f)
    out = []
    for pg in doc:
        L = [l.strip() for l in pg.get_text().split('\n') if l.strip()]
        if not any(l.startswith('Table 1') for l in L[:4]) or 'State Total' not in L:
            continue
        i = next(k for k, l in enumerate(L) if l.endswith('Agency')) + 1; j = L.index('State Total')
        cols, cur = [], []
        for l in L[i:j]:   # header: column labels end with a statistic
            cur.append(l)
            if re.search(r'(\(Mean\)|Median|Quartile)$', l):
                cols.append(' '.join(cur)); cur = []
        n = len(cols); body = L[j:j + 26 * (n + 1)]   # the state and 25 agencies
        for k in range(0, len(body), n + 1):
            name, vals = body[k], body[k + 1:k + 1 + n]
            for c, v in zip(cols, vals):
                if not c.endswith('(Mean)'):
                    continue
                pos = re.sub(r'\s*Average\s*\(Mean\)$', '', c).strip()
                g, loc = MD_GROUP.get(pos, ('school_support', 'all'))
                out.append(dict(name=name, pos=pos, grp=g, loc=loc, avg=num([v]).iloc[0]))
    D = pd.DataFrame(out).dropna(subset=['avg'])
    D['code'] = D.name.map(MD_CODE).fillna('')
    D.loc[D.name == 'State Total', 'name'] = ''
    print('MD positions:', ', '.join(D.pos.unique()))
    O = frame('MD', 2026, D.code.values, D.name.values, D.pos.values, D.grp.values, None, D.avg.values, 'base',
              'MSDE Analysis of Professional Salaries, October 2025 (table 1 means; no FTE)', location=D['loc'].values)
    O['leaid'] = lea('MD', O.state_dist_code.values)
    O.loc[O.state_dist_code == '', 'leaid'] = None
    return O


# ---------------- Massachusetts ----------------
def ma():
    q = {'$where': "ind_cat='Teacher Salaries' and ind_subcat in ('Average Teacher Salary','Teacher FTE')", '$limit': '50000'}
    f = os.path.join(SD, 'MA_teacher_salaries.json')
    d = pd.DataFrame(json.loads(get('https://educationtocareer.data.mass.gov/resource/er3w-dyti.json?' + urllib.parse.urlencode(q), f)))
    p = d.pivot_table(index=['sy', 'dist_code', 'dist_name'], columns='ind_subcat', values='ind_value', aggfunc='first').reset_index()
    p = p[num(p['Average Teacher Salary']).values > 0]
    code = p.dist_code.str[:4].values
    O = frame('MA', p.sy.astype(int).values, code, p.dist_name.values, 'Teachers', 'teacher', num(p['Teacher FTE']).values,
              num(p['Average Teacher Salary']).values, 'base', 'DESE district indicators (er3w-dyti): average teacher salary', location='school')
    O['leaid'] = lea('MA', code)
    return O


# ---------------- Oregon: PPS's own budget ----------------
def or_():
    r = json.load(open(os.path.join(ROOT, 'data', 'pps', 'budget_2027_28_reductions.json'), encoding='utf-8'))['pps_rates_2026_27']
    s, f = r['salaries_thousands'], r['fte']
    load = r['payroll_costs_thousands'] / sum(s.values())   # payroll costs (benefits and taxes) per salary dollar, all General Fund salaries
    G = {'licensed': ('teacher', 'licensed staff: mostly teachers, also counselors, specialists and TOSAs'),
         'classified': ('school_support', 'classified staff: assistants, clerical, technical and operations'),
         'nonrep': ('lm_individual_contributor', 'non-represented staff: central professionals, managers and confidential staff'),
         'administrator': ('school_admin', 'administrators: principals, assistant principals and central administrators together')}
    rows = [frame('OR', 2027, '00000000002180', 'Portland SD 1J', f'{k} ({G[k][1]})', G[k][0], f[k], s[k] * 1000 / f[k], 'base',
                  'PPS 2026-27 Adopted Budget', leaid='4110040', benefits=s[k] * 1000 / f[k] * load) for k in f]
    print(f'OR: PPS payroll load {load:.1%} of salaries')
    return pd.concat(rows)


FN = {'TX': tx, 'OH': oh, 'CO': co, 'FL': fl, 'ID': id_, 'TN': tn, 'MD': md, 'MA': ma, 'OR': or_}
ap = argparse.ArgumentParser()
ap.add_argument('--states', default=','.join(FN))
a = ap.parse_args()
for st in a.states.split(','):
    O = FN[st]()
    write_salaries(O, st, statewide=st not in ('MD', 'OR'))   # MD's PDF has its own state row; OR is PPS only
