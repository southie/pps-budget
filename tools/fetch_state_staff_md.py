"""Maryland: staff by position for each of the 24 school systems (and the SEED School), split into schools and the
central office where MSDE's tables allow (MSDE's "Staff Employed at School and Central Office Levels", from the Annual
Staff Report as of October 15; PDF only, 26 pages of tables by local education agency).

Figures are FTE (one decimal; MSDE counts "all employees" except temporary and hourly staff, short-term substitutes
and contractors under a one-year contract). The publication has no Excel version and no other parts. The current
edition is on MSDE's Staff and Student Publications page; earlier ones only on the page's Internet Archive copy, which
MSDE itself links as the archive (2024-25 is fetched from there with the archive's original-bytes `id_` URL).

How the rows are built (job_category = Instructional, or the budget category for noninstructional staff):
  Instructional (Table 5 by position): fte_schools = elementary + middle/combined + secondary (Tables 5a-5c);
    fte_district_office = Table 5 less those (MSDE: instructional staff "at the central office level", Table 3).
  Noninstructional: Table 2's position totals less Table 5's instructional staff in the same position. Directors,
    secretaries and support staff are split by budget category with Tables 8-12 (Administration-related, student
    personnel, health, operation and maintenance of plant, transportation, food, community services, construction);
    what Tables 8-12 don't place is "Other budget categories" (instruction and special education).
    MSDE doesn't split noninstructional staff by level. Principals, assistant principals and other school administrators
    go to fte_schools; secretaries and clerks in Administration-related categories (Table 8: administration and
    mid-level administration, which includes principals' offices) are split by an estimate, in proportion to Table 8's
    central administrators (superintendents through other administrators) and school administrators; everything else
    goes to fte_district_office, for the crosswalk (data/ers/position_crosswalk_MD.csv) to classify.
Charter, pre-K and adult-education staff the school systems employ are included and can't be separated.

Every table is checked on parsing: each row's parts sum to its total, the LEAs sum to the state row, and the tables
agree with each other (Table 1 = Table 2 = Table 3 totals; Table 5 = 5a + 5b + 5c + central office >= 0).

    python tools/fetch_state_staff_md.py [--refresh]
writes data/derived/state_staff/MD.csv: state, school_year, state_dist_code, leaid, district, job_category,
job_class, fte_district_total, fte_schools, fte_district_office
"""
import argparse, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
import pymupdf
from common import RAW, DERIVED, get

SRC = {  # school_year: URL (MSDE's current link; the Internet Archive's copy of the earlier edition)
    '2025-26': 'https://msde.maryland.gov/about/Documents/DCAA/SSP/20252026Staff/2026-Staff-Employed-at-School-and-Central-Office-Levels-A.pdf',
    '2024-25': 'https://web.archive.org/web/20260729223146id_/https://www.marylandpublicschools.org/about/Documents/DCAA/SSP/'
               '20242025Staff/2025-Staff-Employed-at-School-and-Central-Office-Levels-A.pdf',
}
# MSDE's LEA names -> MSDE LEA number (CCD state_leaid MD-<nn>)
LEA = {'Allegany': '01', 'Anne Arundel': '02', 'Baltimore': '03', 'Calvert': '04', 'Caroline': '05', 'Carroll': '06',
       'Cecil': '07', 'Charles': '08', 'Dorchester': '09', 'Frederick': '10', 'Garrett': '11', 'Harford': '12',
       'Howard': '13', 'Kent': '14', 'Montgomery': '15', "Prince George's": '16', "Queen Anne's": '17',
       "Saint Mary's": '18', 'Somerset': '19', 'Talbot': '20', 'Washington': '21', 'Wicomico': '22', 'Worcester': '23',
       'Baltimore City': '30', 'SEED School': '32'}

DIR = 'Directors, Coordinators, Supervisors, and Other Administrators'
SEC = 'Secretaries and Clerks'
INSTR = ['Teachers', 'Therapists', 'Librarians', 'School Counselors', 'Psychological Personnel',
         'Other Instructional Personnel', 'Teacher Aides', 'Library Aides', 'Other Aides']
# page (1-based) -> (table, header words that must appear, columns; the first column is the row total)
PAGES = {
    7: ('T1', 'Table 1 - Staff Employed in All Positions',
        ['Total', 'Instructional', 'I Teachers and Therapists', 'I Media, Counselors, and Psychologists', 'I Other Professionals',
         'I Aides', 'Noninstructional', 'N Superintendents', 'N Directors', 'N Principals', 'N Other Professionals', 'N Support Staff']),
    8: ('T2', 'Table 2 - Staff Employed by Position',
        ['Total', 'Superintendents, Deputy, Associate, and Assistant Superintendents', 'Directors, Coordinators, Supervisors, and Administrators',
         'Principals, Assistant Principals, and Other School Administrators', 'Teachers', 'Therapists', 'Librarians',
         'School Counselors', 'Psychological Personnel']),
    9: ('T2b', 'Table 2 (Continued) - Staff Employed by Position',
        ['Pupil Personnel Workers and School Social Workers', 'Other Professionals', 'School Nurses and Other Health Professionals',
         'Teacher Aides', 'Library Aides', 'Other Aides', 'Bus Drivers and Other Transportation Personnel', SEC, 'Support Staff']),
    10: ('T3', 'Table 3 - Staff Employed in Maryland Public Schools',
         ['Total', 'Elementary', 'Middle and Combined', 'Secondary', 'Noninstructional']),
    12: ('T5', 'Table 5 - Total Instructional Staff Employed', ['Total'] + INSTR),
    13: ('T5a', 'Table 5a - Elementary Instructional Staff Employed', ['Total'] + INSTR),
    14: ('T5b', 'Table 5b - Middle and Combined Instructional Staff Employed', ['Total'] + INSTR),
    15: ('T5c', 'Table 5c - Secondary Instructional Staff Employed', ['Total'] + INSTR),
    16: ('T6', 'Table 6 - Instructional Staff Employed in Regular Education', ['Total'] + INSTR),
    17: ('T7', 'Table 7 - Instructional Staff Employed in Special Education', ['Total'] + INSTR),
    18: ('Administration-related', 'Table 8 - Staff Employed in Administration-Related Positions',
         ['Total', 'Superintendents', 'Deputy Superintendents', 'Associate and Assistant Superintendents', 'Directors',
          'Coordinators', 'Supervisors', 'Other Administrators', 'Principals, Assistant Principals, and Other School Administrators', SEC]),
    19: ('Student Personnel Services', 'Student Personnel Services',
         ['Total', DIR, 'Pupil Personnel and School Social Workers', 'Other Professional Personnel', 'Aides', SEC]),
    20: ('Health Services', 'Health Services', ['Total', DIR, 'Physicians and Nurses', 'Other Health Professionals', 'Aides', SEC]),
    21: ('Operation of Plant', 'Operation of Plant',
         ['Total', DIR, 'Technical Personnel', 'Service Workers', 'Skilled Personnel and Laborers', SEC]),
    22: ('Maintenance of Plant', 'Maintenance of Plant',
         ['Total', DIR, 'Technical Personnel', 'Service Workers', 'Skilled Personnel and Laborers', SEC]),
    23: ('Student Transportation Services', 'Student Transportation Services',
         ['Total', DIR, 'Service Workers and Skilled Laborers', 'Technical Personnel', 'Drivers and Aides', SEC]),
    24: ('Food Services', 'Food Services', ['Total', DIR, 'Service Workers', 'Skilled Personnel and Laborers', 'Technical Personnel', SEC]),
    25: ('Community Services', 'Community Services', ['Total', DIR, 'Skilled Laborers', 'Service Workers', 'Aides', SEC]),
    26: ('School Construction', 'School Construction', ['Total', DIR, 'Technical Personnel', 'Skilled Laborers', SEC]),
}
FUNCS = [v[0] for k, v in PAGES.items() if k >= 18]
NUM = re.compile(r'^-?[\d,]+\.\d$|^-?\d+$')
problems = []


def parse_page(page, table, title, cols):
    """One table page -> {LEA (or 'Total State'): [values]}. Each cell is its own text line; LEA names aren't numbers."""
    text = ' '.join(page.get_text().split())
    assert title in text, f'{table}: title "{title}" not on page {page.number + 1}'
    lines = [l.strip() for l in page.get_text().split('\n') if l.strip()]
    i = lines.index('Total State')
    rows, name = {}, None
    for l in lines[i:]:
        if l[0] in '*^†@' or l.startswith(('NOTE', 'Maryland State Department')):
            break
        if NUM.match(l):
            rows[name].append(float(l.replace(',', '')))
        else:
            name = l; rows[name] = []
    for k, v in rows.items():
        assert len(v) == len(cols), f'{table} {k}: {len(v)} values for {len(cols)} columns'
    assert set(rows) - {'Total State'} == set(LEA), f'{table}: LEAs {sorted(set(rows) ^ set(LEA) ^ {"Total State"})}'
    return {k: dict(zip(cols, v)) for k, v in rows.items()}


def check(label, a, b, tol=0.25):
    if abs(a - b) > tol:
        problems.append(f'{label}: {a:,.1f} vs {b:,.1f} (diff {a - b:+,.1f})')


def parse_year(year, path):
    doc = pymupdf.open(path)
    assert doc.page_count == 26, f'{year}: {doc.page_count} pages'
    T = {}
    for pg, (table, title, cols) in PAGES.items():
        T[table] = parse_page(doc[pg - 1], table, title, cols)
    T['T2'] = {k: {**T['T2'][k], **T['T2b'][k]} for k in T['T2']}
    del T['T2b']
    # each row's parts sum to its total; LEAs sum to the state row
    for table, R in T.items():
        for k, r in R.items():
            vals = list(r.values())
            if table == 'T1':
                check(f'{year} {table} {k} instructional', r['Instructional'], sum(vals[2:6]))
                check(f'{year} {table} {k} noninstructional', r['Noninstructional'], sum(vals[7:12]))
                check(f'{year} {table} {k} total', r['Total'], r['Instructional'] + r['Noninstructional'])
            else:
                check(f'{year} {table} {k} total', r['Total'], sum(vals[1:]))
        for c in next(iter(R.values())):
            check(f'{year} {table} state "{c}"', R['Total State'][c], sum(r[c] for k, r in R.items() if k != 'Total State'))
    for k in T['T1']:
        check(f'{year} {k} Table 1 vs Table 2 total', T['T1'][k]['Total'], T['T2'][k]['Total'])
        check(f'{year} {k} Table 1 vs Table 3 total', T['T1'][k]['Total'], T['T3'][k]['Total'])
        check(f'{year} {k} Table 1 vs Table 5 instructional', T['T1'][k]['Instructional'], T['T5'][k]['Total'])
        for lvl, t in (('Elementary', 'T5a'), ('Middle and Combined', 'T5b'), ('Secondary', 'T5c')):
            check(f'{year} {k} Table 3 vs {t}', T['T3'][k][lvl], T[t][k]['Total'])
        for c in ['Total'] + INSTR:
            check(f'{year} {k} Table 5 vs 6+7 "{c}"', T['T5'][k][c], T['T6'][k][c] + T['T7'][k][c])
            if T['T5'][k][c] - sum(T[t][k][c] for t in ('T5a', 'T5b', 'T5c')) < -0.15:
                problems.append(f'{year} {k} "{c}": school levels exceed Table 5')
    return T


def rows_for(year, T, lea):
    """The output rows of one LEA: (job_category, job_class, total, schools, office)."""
    t2, t5 = T['T2'][lea], T['T5'][lea]
    sch = {c: sum(T[t][lea][c] for t in ('T5a', 'T5b', 'T5c')) for c in INSTR}
    out = [('Instructional', c, t5[c], sch[c], t5[c] - sch[c]) for c in INSTR]
    # noninstructional staff in each Table 2 position: Table 2 less Table 5's instructional staff in the position
    t2i = {'Teachers': 'Teachers', 'Therapists': 'Therapists', 'Librarians': 'Librarians', 'School Counselors': 'School Counselors',
           'Psychological Personnel': 'Psychological Personnel', 'Other Professionals': 'Other Instructional Personnel',
           'Teacher Aides': 'Teacher Aides', 'Library Aides': 'Library Aides', 'Other Aides': 'Other Aides'}
    non = {c: v - t5.get(t2i.get(c), 0.0) for c, v in t2.items() if c != 'Total'}
    F = {f: T[f][lea] for f in FUNCS}
    a8 = F['Administration-related']
    # directors etc.: Table 8's four kinds, the other budget categories' directors, and the rest
    dirs = [('Administration-related', c, a8[c]) for c in ('Directors', 'Coordinators', 'Supervisors', 'Other Administrators')]
    dirs += [(f, DIR, F[f][DIR]) for f in FUNCS[1:]]
    secs = [(f, SEC, F[f][SEC]) for f in FUNCS]
    # support staff: technical, service and skilled personnel in operations and other categories (drivers are their own position)
    sup = [(f, c, F[f][c]) for f in FUNCS[1:] for c in F[f] if c not in ('Total', DIR, SEC, 'Aides', 'Drivers and Aides',
                                                                          'Pupil Personnel and School Social Workers', 'Other Professional Personnel',
                                                                          'Physicians and Nurses', 'Other Health Professionals')]
    o = 'Other budget categories'
    sups = non['Superintendents, Deputy, Associate, and Assistant Superintendents']
    out.append(('Noninstructional', 'Superintendents, Deputy, Associate, and Assistant Superintendents', sups, 0.0, sups))
    for f, c, v in dirs:
        out.append((f, c, v, 0.0, v))
    out.append((o, 'Directors, Coordinators, Supervisors, and Administrators', non['Directors, Coordinators, Supervisors, and Administrators'] - sum(v for *_, v in dirs)))
    p = non['Principals, Assistant Principals, and Other School Administrators']
    out.append(('Noninstructional', 'Principals, Assistant Principals, and Other School Administrators', p, p, 0.0))
    for c in ('Teachers', 'Therapists', 'Librarians', 'School Counselors', 'Psychological Personnel', 'Pupil Personnel Workers and School Social Workers',
              'School Nurses and Other Health Professionals', 'Teacher Aides', 'Library Aides', 'Other Aides', 'Bus Drivers and Other Transportation Personnel'):
        out.append(('Noninstructional', c, non[c]))
    # other professionals: student personnel's (auditors, registrars, attendance officers) and the rest
    sp = F['Student Personnel Services']['Other Professional Personnel']
    out.append(('Student Personnel Services', 'Other Professional Personnel', sp))
    out.append((o, 'Other Professionals', non['Other Professionals'] - sp))
    # secretaries and clerks: Table 8's split between central and school offices in proportion to their administrators
    central = sum(a8[c] for c in ('Superintendents', 'Deputy Superintendents', 'Associate and Assistant Superintendents', 'Directors',
                                  'Coordinators', 'Supervisors', 'Other Administrators'))
    school = a8['Principals, Assistant Principals, and Other School Administrators']
    for f, c, v in secs:
        if f == 'Administration-related':
            s = v * school / (central + school) if central + school else 0.0
            out.append((f, c, v, s, v - s))
        else:
            out.append((f, c, v))
    out.append((o, SEC, non[SEC] - sum(v for *_, v in secs)))
    for f, c, v in sup:
        out.append((f, c, v))
    out.append((o, 'Support Staff', non['Support Staff'] - sum(v for *_, v in sup)))
    out = [r if len(r) == 5 else (r[0], r[1], r[2], 0.0, r[2]) for r in out]
    # one job_class per crosswalk row: "<position> (<budget category>)", "<position> (noninstructional)"
    out = [(c, n if c == 'Instructional' or (c == 'Noninstructional' and n not in INSTR) else
            f'{n} (noninstructional)' if c == 'Noninstructional' else f'{n} ({c})', *v) for c, n, *v in out]
    check(f'{year} {lea} output rows vs total staff', sum(r[2] for r in out), T['T1'][lea]['Total'], tol=0.35)
    for r in out:
        if r[2] < -0.15:
            problems.append(f'{year} {lea} "{r[1]}" is negative ({r[2]:,.1f}; written as 0)')
    return out


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--refresh', action='store_true')
    a = ap.parse_args()
    cc = max((f for f in os.listdir(RAW) if re.match(r'ccd_districts_\d{4}\.json$', f)), key=lambda f: int(f[-9:-5]))
    D = pd.DataFrame(json.load(open(os.path.join(RAW, cc), encoding='utf-8')))
    D = D[D.state_leaid.astype(str).str.startswith('MD-')]
    key = dict(zip(D.state_leaid.str[3:], D.leaid.astype(str)))
    rows = []
    for year, url in SRC.items():
        path = os.path.join(RAW, 'state_staff', 'MD', url.rsplit('/', 1)[-1])
        get(url, path, a.refresh)
        T = parse_year(year, path)
        for lea in LEA:
            for cat, cls, tot, s, off in rows_for(year, T, lea):
                rows.append(dict(state='MD', school_year=int(year[:4]) + 1,  # spring year, as the other states ('2025-26' -> 2026)
                                  state_dist_code=LEA[lea], leaid=key.get(LEA[lea]), district='Baltimore County' if lea == 'Baltimore' else lea,
                                 job_category=cat, job_class=cls, fte_district_total=tot, fte_schools=s, fte_district_office=off))
        print('MD', year, 'parsed;', f"{T['T1']['Total State']['Total']:,.1f} FTE statewide")
    W = pd.DataFrame(rows)
    W[['fte_district_total', 'fte_schools', 'fte_district_office']] = W[['fte_district_total', 'fte_schools', 'fte_district_office']].round(2).clip(lower=0)
    os.makedirs(os.path.join(DERIVED, 'state_staff'), exist_ok=True)
    out = os.path.join(DERIVED, 'state_staff', 'MD.csv')
    W.to_csv(out, index=False, lineterminator='\n', float_format='%.2f')
    n = W.groupby('state_dist_code').leaid.first()
    print(len(W), 'rows,', n.notna().sum(), 'of', len(n), 'LEAs matched to NCES ->', out)
    if n.isna().any():
        print('unmatched:', ', '.join(W[W.leaid.isna()].district.unique()))
    print('checks:', 'all passed' if not problems else f'{len(problems)} mismatches')
    for p in problems:
        print('  ', p)
