"""Download the state staffing files that a script can fetch directly, into data/raw/state_staff/<ST>/, for
analysis/lm_by_position.py. Files that need a browser (sites that refuse scripts, or forms and grids with no
stable link) are in docs/state-staff-browser-recipe.md; every file, however it arrived, is listed in
docs/state-staff-downloads.csv.

    python -I tools/fetch_state_staff_files.py [--states FL,GA,...] [--refresh]

Cached files are kept unless --refresh. Nothing downloaded is executed; zips are only listed and extracted.
"""
import argparse, os, sys, urllib.parse, urllib.request, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import RAW, UA, get

DIR = os.path.join(RAW, 'state_staff')
TEA = 'https://rptsvr1.tea.texas.gov/cgi/sas/broker'
TX_FORM = dict(_service='marykay', _program='adhoc.addispatch.sas', major='pe', minor='b', loop='1', linespg='60',
               charsln='120', selsumm='sd', format='C')   # PEIMS staff FTE and salary, statewide district totals, CSV
FILES = {   # state: [(file name, url, POST form or None)]
    'FL': [(f, 'https://cdn.fldoe.org/file/7584/' + f, None) for f in
           ('ARAdminDistStaff2526.xlsx', 'ARSSupportDistStaff2526.xlsx', '2526FLDistStSalaries.xlsx')],
    'GA': [('CERTIFIED_PERSONNEL_2024-25_2026-02-19_00_32_04.csv',
            'https://download.gosa.ga.gov/2025/CERTIFIED_PERSONNEL_2024-25_2026-02-19_00_32_04.csv', None)],
    'UT': [(f, 'https://schools.utah.gov/datastatistics/_datastatisticsfiles_/_reports_/_educators_/' + f, None) for f in
           ('2025FTEClassifiedStaffCategory.xlsx', '2025LicensedStaffFTESchoolYear.xlsx')],
    'ID': [('2025-2026-All-Staff-Salary-Summary.xlsx',
            'https://www.sde.idaho.gov/wp-content/uploads/2025/12/2025-2026-All-Staff-Salary-Summary.xlsx', None)],
    'LA': [('2023-2024-annual-financial-and-statistical-report.zip',
            'https://doe.louisiana.gov/docs/default-source/financial-data/2023-2024-annual-financial-and-statistical-report.zip', None)],
    'CA': [(f, 'https://www3.cde.ca.gov/demo-downloads/' + p + f, None) for p, f in
           (('cbeds/', 'cbedsora25a.txt'), ('cbeds/', 'cbedsora24a.txt'), ('staff/', 'stre2526.txt'))],
    'TX': [(f'Staff Salary FTE Report_Statewide_Districts_{y - 1}-{y}.csv', TEA, dict(TX_FORM, endyear=str(y)[2:]))
           for y in (2026, 2025)],
}
LA_ITEMS = ('AFSR Item6 PUBLIC FT STAFF', 'AFSR Item16 PUBLIC FT STAFF')   # the staff tables in Louisiana's zip

ap = argparse.ArgumentParser()
ap.add_argument('--states', default=','.join(FILES))
ap.add_argument('--refresh', action='store_true')
a = ap.parse_args()

for st in a.states.split(','):
    for name, url, form in FILES[st]:
        dest = os.path.join(DIR, st, name)
        if form is None:
            body = get(url, dest, a.refresh)
        elif a.refresh or not os.path.exists(dest):
            req = urllib.request.Request(url, data=urllib.parse.urlencode(form).encode(), headers={'User-Agent': UA})
            body = urllib.request.urlopen(req, timeout=600).read()
            if b'District Name' not in body[:2000]:
                raise SystemExit(f'{st} {name}: the server returned no report ({body[:200]!r})')
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            open(dest, 'wb').write(body)
        else:
            body = open(dest, 'rb').read()
        if body[:15].lower().startswith((b'<!doctype', b'<html')):
            raise SystemExit(f'{st} {name}: got a web page, not the file (the site may now refuse scripts: see the browser recipe)')
        print(f'{st} {name}: {len(body):,} bytes')
        if name.endswith('.zip') and st == 'LA':
            with zipfile.ZipFile(dest) as z:
                for m in z.namelist():
                    if any(i in m for i in LA_ITEMS) and not os.path.exists(os.path.join(DIR, st, m)):
                        z.extract(m, os.path.join(DIR, st))
