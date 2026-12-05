# State staffing data: positions, FTE and salaries

National files stop at broad categories (NCES CCD staff counts; Census salaries by function). For ERS's split of
Leadership & Management from school staff, and its position types (executive director, coordinator/manager,
individual contributor, clerical: deck slide 13), state files are needed. This survey was made on December 1, 2026;
links marked unverified did not resolve from a script that day.

None of these carry the NCES LEAID. Join on the state's district code through the CCD directory's `state_leaid`
(for example `WA-17001` for Seattle).

**Personal data.** Several files name individuals (WA, WI, IL, IN; OK and MN carry staff IDs). Tools here aggregate
to district by position on download and never write individual rows to disk outside `data/raw/` (gitignored), and
delete those rows once aggregated where the file is large.

| State | Dataset (publisher) | Latest file or query | Granularity | Positions | Salary | Latest |
|---|---|---|---|---|---|---|
| WA | S-275 Personnel Database (OSPI) | https://ospi.k12.wa.us/safs-data-files; 2024-25 final `https://ospi.k12.wa.us/sites/default/files/safs/2024-2025_Final_S-275_Personnel_Database.zip`; 2025-26 simplified XLSX `https://ospi.k12.wa.us/sites/default/files/2026-02/washington_state_school_personnel_-_school_year_2025-2026.xlsx` | Person x assignment | Duty codes, building, program and activity; handbook `https://ospi.k12.wa.us/sites/default/files/2026-09/s-275_handbook_2026-27.pdf` | Yes | 2025-26 prelim |
| TX | PEIMS "Staff FTE Counts and Salary Reports" (TEA) | POST `https://rptsvr1.tea.texas.gov/cgi/sas/broker` with `_service=marykay&_program=adhoc.addispatch.sas&major=pe&minor=b&endyear=25&selsumm=sd&format=C`; TAPR download (DSTAF) `https://rptsvr1.tea.texas.gov/perfreport/tapr/tapr_dd_download.html?year=2025` | District by role | Central admin, school admin, professional support, teachers, aides, auxiliary | Average base by role | 2025-26 (server down Dec 1) |
| VA | Superintendent's Annual Report, Tables 18 and 19 (VDOE) | https://www.doe.virginia.gov/data-policy-funding/data-reports/statistics-reports/superintendent-s-annual-report (403 to scripts; Wayback works) | Division | Positions by function x administrative/technical/clerical/trades | Instructional only | 2023-24 |
| MA | Staffing by job classification (DESE, Socrata `j5ue-xkfn`) | `https://educationtocareer.data.mass.gov/resource/j5ue-xkfn.json` (filter with `$where`) | District and school | 75 job classes | Teachers only | 2025-26 |
| CA | CBEDS classified staff; certificated staff files (CDE) | `https://www3.cde.ca.gov/demo-downloads/cbeds/cbedsora24a.txt`; https://www.cde.ca.gov/ds/ad/staff.asp (unverified) | School and district office | 3 classified; certificated job classes | J-90 averages | 2024-25 |
| OH | Education Employee Positions and Demographics (DEW) | Public reports on data.ohio.gov; line-level file needs an access request | District (public) | EMIS position codes | Average and median by category | 2025-26 |
| MD | Staff Employed at School and Central Office Levels (MSDE) | `https://msde.maryland.gov/about/Documents/DCAA/SSP/20252026Staff/2026-Staff-Employed-at-School-and-Central-Office-Levels-A.pdf` | LEA x position, school vs central for instructional staff only (noninstructional by budget category) | Detailed | Professional salaries (PDF) | 2025-26 (PDF only) |
| TN | Annual Statistical Report (TDOE) | `https://www.tn.gov/content/dam/tn/education/documents/asr/2024-25_ASR_Excel.zip` | LEA | Superintendents, supervisors, principals, central-office admin, secretaries | Averages | 2024-25 |
| CO | Staff Statistics (CDE) | https://ed.cde.state.co.us/cdereval/staffstatistics | LEA x 9 categories (headcount) | Administrators, office support | Teachers, principals, superintendents | 2025-26 |
| MN | PELSB staff assignment and employment | `https://mn.gov/pelsb/assets/Staff%20Assignment%2025-26_tcm1113-759687.xlsx` | Licensed staff x assignment | STAR codes | Contract salary | 2025-26 |
| NY | Personnel Master File statistical run (NYSED) | `https://www.p12.nysed.gov/irs/pmf/personnel-master-file-statistical-run-2024-25.xlsx` | District and building (certified) | Assignment codes | FTE and average | 2024-25 |
| FL | Staff in Florida's Public Schools (FLDOE) | `https://cdn.fldoe.org/file/7584/ARAdminDistStaff2526.xlsx`, `ARSSupportDistStaff2526.xlsx`, `2526FLDistStSalaries.xlsx` | District x job | ~40 positions | Average by position | 2025-26 |
| KY | School District Personnel Information (KDE) | https://www.education.ky.gov/districts/FinRept/Pages/School%20District%20Personnel%20Information.aspx | District | Coarse | Certified averages | 2025-26 |
| OK | School Personnel Records (OSDE) | `https://oklahoma.gov/education/documents/services/school-personnel-records/fy27-initial-reports/FY27%20Initial%20Certified%20Salary%20Report.xlsx` and the Support report | Person x assignment (no names) | Job code, site | Base, fringe, FTE | 2026-27 prelim |
| MI | Registry of Educational Personnel (CEPI) | `https://www.michigan.gov/cepi/-/media/Project/Websites/cepi/MISchoolData/2025-26/2025-26_Dec_2025_REP.xlsx` | District and building (00000 = district office) | 24 FTE categories | None | Fall 2025 |
| IL | Administrator and Teacher Salary and Benefits (ISBE) | `https://www.isbe.net/_layouts/Download.aspx?SourceUrl=/Documents/SY26-Admin-Teacher-Salary-Benefit.xlsx` | Named, licensed staff | Position codes | Base, benefits, FTE | SY2026 |
| KS | KSDE Data Central | https://datacentral.ksde.gov/school_finance_reports.aspx (ASP.NET form) | Position, central vs school | | Some | 2025-26 |
| SC | Staff by school, position codes 01-106 (SCDE) | https://ed.sc.gov/data/other/teacher-data/2025-26-sc-staff-by-school-position-codes-01-106/ | School | ~106 certified codes | Teachers | 2025-26 |
| NE | Nebraska Education Profile | `https://nepdata.education.ne.gov/api/v1/data/downloads/data-file?dataYear=20252026&fileName=Teachers_20252026.csv` | Teachers only | | Teachers | 2025-26 |
| LA | Annual Financial and Statistical Report (LDOE) | `https://doe.louisiana.gov/docs/default-source/financial-data/2023-2024-annual-financial-and-statistical-report.zip` | District | District admin, school admin, teachers, support | Teachers | 2023-24 |
| AL | Report Card, Educator Demographics (ALSDE) | https://reportcard.alsde.edu/SupportingData_Educator_Demographics.aspx (grid export) | System and school | Detailed | None | 2026 |
| NJ | Certificated Staff (NJDOE) | `https://nj.gov/education/doedata/cs/cs26/Certificated%20Staff%202026.zip` | District and school | 4 categories | None | 2025-26 |
| ID | All Staff Salary Summary (SDE) | `https://www.sde.idaho.gov/wp-content/uploads/2025/12/2025-2026-All-Staff-Salary-Summary.xlsx` | District x activity | Superintendent, director, supervisor/coordinator, clerical | Base, total, FTE | 2025-26 |
| UT | USBE educator report tables | `https://schools.utah.gov/datastatistics/_datastatisticsfiles_/_reports_/_educators_/2025FTEClassifiedStaffCategory.xlsx` | LEA x category | LEA administrators, coordinators, LEA support | Averages | 2025 |
| GA | GOSA Certified Personnel | `https://download.gosa.ga.gov/2025/CERTIFIED_PERSONNEL_2024-25_2026-02-19_00_32_04.csv` | School, central office code 8010 | 3 categories | Average | 2024-25 |
| IN | Gateway Public Employee Compensation | https://gateway.ifionline.org/report_builder/Default2.aspx?rptType=employComp&rptVer=a (postback) | Named | Job title | Total pay | 2025 |
| WI | WISEstaff All Staff Report (DPI) | `https://publicstaffreports.dpi.wi.gov/PubStaffReport/Public/PublicReport/AllStaffReportDownload?selectedYear=2025&...` (~55 MB) | Person x assignment | Position, assignment area, location | Salary, fringe (repeated per assignment: dedupe) | 2025-26 |
| NM, MO, OR | No public file found | CCD is the fallback; MO via data request (~4 weeks); Oregon's Staff Position collection is login-only | | | | |

Partial coverage: MN, NY, IL and SC cover licensed or certified staff only; CO and FL count heads, not FTE.
