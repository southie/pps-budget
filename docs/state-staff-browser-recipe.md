# State staffing files that need a browser (Claude in Chrome)

`tools/fetch_state_staff_files.py` downloads the files that answer a script (Florida, Georgia, Utah, Idaho,
Louisiana, California, Texas's PEIMS staff reports). The sources below refuse scripts, have no stable link (forms,
grids, dashboards), or haven't been located yet. Give this page to a Claude in Chrome session as its instructions.

## Rules for the browser session

- Work in a new tab. Don't sign in anywhere, and don't fill in any personal details. If a site asks for an account,
  an email address or a data request form, stop and report it instead.
- Download only the files named here, into the default Downloads folder. Don't rename them, and don't open them in
  another program.
- If a step doesn't match the page (renamed menus, a newer year), take the closest match and describe the
  difference in the report. Prefer the latest school year, and also take the year before where it says so.
- Some files list named individuals (Wisconsin). Download them as they are: they are summed by district on our side
  and the raw file is deleted afterwards. Don't copy any names into the report.
- At the end, report one row per file in the format of `docs/state-staff-downloads.csv`: state, filename (as saved),
  bytes, school_year, page_url, direct_download_url (the real file URL if the browser shows one, else how it was
  produced, e.g. "POST only: ..." or "export button"), contents (one line: unit, rows, columns). Also report
  anything you couldn't get and why.

## Already received (December 3, 2026)

Texas TAPR staff file, Ohio position export, Kansas licensed and nonlicensed reports, Alabama educator demographics,
Colorado staff statistics (13 files), Virginia tables 18-19 (FY24, FY25), California StaffAssign18.zip; and from
sections 1-4 below: Tennessee 2024-25 ASR, Wisconsin 2025-26 statewide export, North Carolina table A6 (2025-26),
Arizona Auditor General FY2025 data file. Repeat these only for a newer year.

Found on December 3:
- Wisconsin's form value for 2025-26 is **2026**, not 2025.
- North Carolina's table A6 is at https://apps.schools.nc.gov/ords/f?p=145:110 (Actions > Download > CSV).
- No 2025-26 Tennessee zip is posted yet.
- Arizona has no district staff counts: ADE has no staff or FTE files, and its district Annual Financial Reports are
  per-district PDFs.

## 1. Tennessee: Annual Statistical Report (Nashville, Knox, Rutherford, Shelby, Hamilton)

- Page: https://www.tn.gov/education/districts/federal-programs-and-oversight/data/department-reports.html (tn.gov
  drops scripted connections; the page may also be under "Data Downloads & Requests" or "Annual Statistical Report").
- File: the latest Annual Statistical Report Excel download, e.g. `2024-25_ASR_Excel.zip`
  (https://www.tn.gov/content/dam/tn/education/documents/asr/2024-25_ASR_Excel.zip). If a 2025-26 zip is posted,
  take it as well.
- What it should contain: by district (LEA), staff counts including superintendents, supervisors, principals,
  central office administrators and secretaries, and average salaries. Report which table numbers hold staff.

## 2. Wisconsin: WISEstaff All Staff Report (Milwaukee, Madison)

- Page: https://publicstaffreports.dpi.wi.gov/PubStaffReport/Public/PublicReport/AllStaffReport
- Select school year 2025-26 (the form's value is 2025). Leave every other filter at "All". Run the report, then use
  the download (Excel/CSV) link. A script's direct call to `AllStaffReportDownload` returns an empty workbook, so
  the report must be run in the page first.
- If the all-state file won't download (it is about 55 MB), run it twice instead: Hiring Agency = Milwaukee
  School District, then Madison Metropolitan School District.
- Expected: one row per person and assignment: agency, school/location, position, assignment area, FTE, salary and
  fringe. In the report, give the column headers.

## 3. North Carolina: personnel by LEA (Winston-Salem/Forsyth, Guilford, Cumberland, Wake, Charlotte-Mecklenburg)

Not yet located. Look for, in this order:

1. NCDPI's Statistical Profile (http://apps.schools.nc.gov/ords/f?p=145:1, which refuses scripts): the personnel
   tables by LEA (for example "Personnel Summary", "Central office personnel", "Professional / support personnel by
   LEA"), latest year. Download each table that splits central office from school staff, as Excel/CSV.
2. NCDPI's "Highlights of the NC Public School Budget" or the school finance pages
   (https://www.dpi.nc.gov/districts-schools/district-operations/financial-and-business-services): any
   district-level file of positions or FTE by category (central office administration, school building
   administration, instructional support, teachers, assistants).
3. NCDPI's licensed personnel or salary data downloads.

Report the page and file links found even if a file can't be downloaded.

## 4. Arizona: staffing or administrative positions by district (Mesa, Chandler, Tucson, Gilbert, Peoria)

Not yet located. Look for:

1. The Arizona Auditor General's annual "Arizona School District Spending" report
   (https://www.azauditor.gov/, School Districts, Multiple School District reports), latest fiscal year: its data
   file (Excel) gives each district's administrative costs and, in some years, positions or students per
   administrative position.
2. The Arizona Department of Education's educator or staff data (https://www.azed.gov/accountability-research/data,
   or the school finance "Annual Financial Report" by district, which lists FTE by function).

Download the district-level Excel files found; report the links.

## 5. Florida (fallback only)

`tools/fetch_state_staff_files.py` gets Florida's three 2025-26 files from cdn.fldoe.org. If that starts failing
(fldoe.org has refused scripts before), download them from
https://www.fldoe.org/accountability/data-sys/edu-info-accountability-services/pk-12-public-school-data-pubs-reports/students.stml
(Staff: "Administrative Staff", "Support Staff", "District Staff Salaries"), and also the instructional staff file for
the same year if one is listed (counselors, media specialists and other instructional staff are missing from the
other three).

## 6. Repeats with known steps (for a newer year)

| State | Page | Steps |
|---|---|---|
| KS | https://datacentral.ksde.gov/school_finance_reports.aspx | Report "Licensed Personnel" (16) and "Nonlicensed Personnel" (17), program year = latest, format Excel, Submit. Chrome may save them as `school_fin_rpt.xls` and `%%_Reports.xls` |
| OH | https://data.ohio.gov/wps/portal/gov/data/view/ode-education-staff-demographics-and-jobs-report-public | Tableau view "Ave Salary, Median Salary, Total FTE by Position": District, all entities, latest year, all position codes; Download, Crosstab, CSV |
| VA | https://www.doe.virginia.gov/data-policy-funding/data-reports/statistics-reports/superintendent-s-annual-report | Tables 18 and 19 for the latest fiscal year (xlsx) |
| AL | https://reportcard.alsde.edu/SupportingData_Educator_Demographics.aspx | Reporting year latest, Export to CSV |
| CO | https://ed.cde.state.co.us/cdereval/staffstatistics | All "Staff Statistics" xlsx files for the latest year; also look for a file of all staff by job category (the 9 categories, with administrators and office support) |
| TX | https://rptsvr1.tea.texas.gov/perfreport/tapr/tapr_dd_download.html | TAPR data download, district level, staff (STAF) file, CSV |
