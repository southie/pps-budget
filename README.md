# Budget benchmarking

Public-data tools for checking Education Resource Strategies' (ERS) Fall 2026 staffing benchmark of Portland Public
Schools (PPS), presented to PPS's board on December 1, 2026
([deck](https://meetings.boardbook.org/Documents/WebViewer/915?file=14724060),
[memo](https://meetings.boardbook.org/Documents/WebViewer/915?file=14724065)), and for building comparisons of
our own.

ERS compares PPS with eight anonymous districts, A-H. This repository:

1. fetches the latest public national data sets on every US school district and school;
2. finds the districts that best match each of A-H on ERS's selection measures (district size, student need, average
   school size: deck slide 5), using ERS's partner map (slide 2) to favor districts ERS has worked with;
3. uses the matched districts to calibrate public spending and staffing categories to ERS's classification
   (Leadership & Management against school staff: slide 10), and applies it to every district of comparable size.

Nothing here comes from ERS or PPS beyond what the deck shows. Every candidate for A-H is an inference.

The pages in `docs/` are published with GitHub Pages (from the `main` branch's `docs/` folder) at
https://southie.github.io/pps-budget/; `docs/index.html` links them. `docs/.nojekyll` keeps GitHub from running Jekyll.

## Running it

```
python -I tools/fetch_ers_deck.py              # the deck and memo, slides as PNGs (data/raw/ers_deck/)
python -I tools/fetch_ccd.py --all-schools --prek --history 2018
                                               # NCES CCD: every district (2018-19 to latest), every school and its
                                               # pre-K (latest)
for f in tools/state_enrollment/fetch_*.py; do python -I $f; done
                                               # states' own 2025-26 enrollment (see "State enrollment" below)
python -I tools/fetch_census_finance.py        # Census school finance, latest two fiscal years
python -I tools/fetch_census_finance.py --years 2022
python -I tools/fetch_school_level_finance.py  # NCES School-Level Finance Survey summed by district, against the Census
python -I tools/extract_partner_map.py         # ERS's partner map as lat/lon (needs the deck and CCD districts)
python -I analysis/district_profiles.py        # one row per district: slide 5 measures, staffing, spending, salaries
python -I analysis/match_districts.py          # candidates for A-H
python -I analysis/calibrate_classification.py # checks candidates against slides 6, 10, 18; L&M estimates
python -I analysis/comparables.py              # districts of comparable size, with trends
python -I tools/fetch_state_staff_ma.py        # Massachusetts staff by job class
python -I analysis/ers_style_staffing.py       # ERS categories and position types from state files
python -I tools/fetch_state_staff_files.py     # state staff files a script can fetch (FL, GA, UT, ID, LA, CA, TX PEIMS);
                                               # the rest by browser: docs/state-staff-browser-recipe.md
python -I tools/fetch_state_staff_wi.py        # Wisconsin, from the browser-saved WISEstaff export (deleted afterwards)
python -I analysis/lm_by_position.py           # L&M estimated by title where states give district totals only
```

Python 3.10+, with pandas, numpy, scipy, shapely, openpyxl and PyMuPDF. Downloads are cached in `data/raw/`
(gitignored); `--refresh` downloads again. Tools are run with `-I` (isolated mode), because they read downloaded files.

## Data

| Source | What | Where |
|---|---|---|
| ERS deck (BoardBook) | Slide values typed from the rendered slides | `data/ers/ers_budget_benchmarking_fall_2026.json` |
| NCES Common Core of Data, via the Urban Institute's Education Data Portal | Districts: enrollment, schools, staff FTE by CCD category (2018-19 to 2024-25); English learners and special education (latest published: 2021-22). Schools: enrollment, level, type, charter, virtual, free/reduced lunch, direct certification, community eligibility (2024-25) | `data/raw/ccd_*` |
| US Census Bureau, Annual Survey of School System Finances | Revenue; current spending, salaries and benefits by function (FY2023, FY2024; FY2022 for the school-level comparison) | `data/derived/census_finance_<FY>.csv` |
| State education agencies (15 states) | District enrollment by grade, charter and pre-K, fall 2025 where published | `data/derived/state_enrollment/<ST>.csv` |
| Census cartographic boundaries (states, 1:20m) | To georeference the partner map | `data/raw/cb_2023_us_state_20m.zip` |

## How ERS's measures are rebuilt

Checked against PPS, where the deck gives both years:

| Slide 5 | Here | PPS here | ERS PPS 2026 / 2025 |
|---|---|---|---|
| Enrollment (district-managed) | K-12 students in the district's non-charter schools: the state's own 2025-26 count where fetched, otherwise CCD 2024-25 less pre-K. CCD's district membership (43,357 for PPS) also counts charters reported under the district, and pre-K | 39,949 (state, 2025-26); 40,589 (CCD, 2024-25) | 39,805 / 40,511 |
| % Econ Dis (unadjusted) | Direct certification share; where a state reports none to CCD, its reported FRL share | 28.7% | 27% / 30% |
| % FRL (adjusted) | CEP districts: direct certification x 1.6 (ERS's rule); others: reported FRL | 46% | 43% / 49% |
| % ELL, % SWD | CCD 2021-22 | 9%, 16.9% | 9-10%, 16-17% |
| Average school size | Enrollment / regular schools (no charter, alternative, special education or mostly virtual schools) | 507 | 484 / 493 |
| % in self-contained settings | Not rebuilt (district-level IDEA settings data isn't in these sources) | | 1% |

## Partner map

`tools/extract_partner_map.py` reads slide 2's vector art: 46 current district partners (Jan 2025-Jun 2026) and 63
past ones, and the shaded state partners. It fits the slide's states to Census boundaries in an Albers projection,
anchored on twelve states identified by hand, with a second-order correction. States' centroids then fit within
about 3 slide points (roughly 20 km), about as precise as the hand-placed dots. Each district gets its distance to
the nearest dot.

## Finding A-H

`analysis/match_districts.py` scores every district of 15,000-120,000 students against each letter: squared
differences over tolerances (district-managed enrollment 7% after a 1% decline from 2024-25 to 2025-26; econ dis 6
points; FRL 8; English learners 3; special education 2.5; school size 12%). It assigns letters to distinct districts,
once among districts within 60 km of a partner dot and once among all.

**District-managed enrollment.** No year of CCD's district totals (2018-19 to 2024-25) brings the candidates
close to ERS's figures: the gaps are about the same every year. Two things explain them:

- *Charters reported under the district.* PPS's students in non-charter schools, 40,589 in 2024-25, are within 0.2%
  of ERS's 40,511 for 2025-26, while CCD's district total (43,357) also counts its charters. San Antonio ISD has
  15,330 students in partnership charters, so its district-managed enrollment (about 28,700) rules it out for D and F.
- *Pre-K.* ERS's figures are K-12 (slide 6). Taking pre-K out brings most leading candidates within about 4%.

**State enrollment.** `tools/state_enrollment/fetch_<st>.py` reads each state's own fall count by district and grade,
with charters and pre-K identified, into one format (`write_state_enrollment` in `tools/common.py`):

| State | Year | Source | Notes |
|---|---|---|---|
| TX | 2025-26 | TEA PEIMS enrollment reports | SB 1882 partnership campuses matched by name from TEA's list |
| VA | 2025-26 | VDOE fall membership (School Quality Profiles download) | doe.virginia.gov blocks scripts |
| FL | 2025-26 | FLDOE membership by school (Wayback copy: fldoe.org blocks scripts) | charters from the Master School ID file |
| KS | 2025-26 | KSDE headcount enrollment | |
| CO | 2025-26 | CDE school membership | district-authorized charters flagged |
| UT, ID, WA | 2025-26 | USBE, SDE, OSPI | charters are their own LEAs |
| OR | 2025-26 | ODE fall membership | PPS 39,949 in its own schools; with 517 students ODE counts at the district level, 40,466, within 45 of ERS's 40,511. ODE reports no pre-K |
| CA | 2025-26 | CDE census day | charters reported under their authorizer, flagged; TK counted as K |
| MA, MI | 2025-26 | DESE open data; CEPI headcount | charters are their own LEAs |
| OH | 2025-26 | ODEW October headcount | saved by browser (the site returned 503 to scripts on Dec 1-2) |
| NC | 2025-26 | NCDPI DART, K-12 by district and grade | exported by browser as `FY26 by PSU.xlsx` (DART blocks scripts); which DART measure it is (month 1 membership or best 1 of 2 ADM) isn't recorded in the file; no grade 13 or ungraded students |
| MN | 2025-26 | MDE enrollment file | saved by browser (MDE blocks scripts); charters are their own LEAs |

Elsewhere the matcher uses CCD 2024-25 non-charter enrollment less pre-K (CCD school counts; some states report no
pre-K), carried forward 1%.

`analysis/calibrate_classification.py` then tests the match on a slide that played no part in it. ERS's share of
staff in Leadership & Management (slide 10) is best tracked by each district's Census central salary share (general
administration plus business, central and other support salaries); CCD's district-office staff counts don't track it
(states classify those staff too differently). Across the partner-limited assignment and PPS it fits with r = 0.72
and a 1.2-point error. An earlier run, matched on CCD district totals, gave r = 0.90, but it relied on San Antonio
ISD as F.

A leave-one-out test fits that line without each letter in turn and asks which of the letter's slide-5 candidates
lands on it. Most candidates fall within 1-2 points, so slide 10 separates them less than slide 5 does. With state
2025-26 enrollment (Census FY2024; CCD 2024-25 otherwise):

| Letter | ERS | Leading candidates: enrollment compared (slide 5 score; slide 10 residual, points) |
|---|---|---|
| A | 24,104 | Olathe, KS 27,098 (4.3; +0.9); Boulder Valley, CO 24,339 (10.8, near a partner dot; +0.8) |
| B | 30,326 | Cleveland, OH 30,920 (2.7, near a dot; 0.0): the clearest match |
| C | 41,669 | Capistrano Unified, CA 39,801 (5.9, near a dot; -1.2) |
| D | 44,311 | Columbus, OH 44,031 (7.3; +1.0); Boston, MA 41,589 (7.8, near a dot; +1.7) |
| E | 45,535 | North East ISD, TX 51,778 (5.4; -1.3); Humble ISD, TX 46,469 (8.1, near a dot; -1.8); Killeen ISD 38,735 |
| F | 49,041 | Detroit, MI 48,465 (2.1; -1.4); Winston-Salem/Forsyth, NC 49,047 (9.4, near a dot; +2.0): 6 students from ERS's figure, but its schools average 715 students against F's 516 |
| G | 64,279 | Austin ISD, TX 64,939 (6.1; +2.0); Denver, CO 63,669 (10.6, near a dot; -2.7) |
| H | 74,624 | Fort Bend ISD, TX 75,383 (5.1, near a dot; -1.9); Prince William County, VA 87,519 (6.7; -1.6) |

These are candidates, not identifications. The years differ (ERS: 2025-26 budgets; Census: 2023-24 spending; CCD
English learner and special education counts: 2021-22; Colorado reports no special education counts to CCD), states
define "economically disadvantaged" differently, and the deck's "PIP" note for E and H (no FRL adjustment known)
isn't explained.

## Budget books

`data/derived/budget_books_2025_26.csv` has the finalists' own 2025-26 budget figures (enrollment and its definition,
FTE where given, with page references), gathered by hand from each district's posted budget documents:

- **A is very likely Boulder Valley.** Its 2025-26 budget counts 24,245.5 K-12 students in district-run schools
  (adopted) and 24,001.1 (revised), separately from 2,390 in charters and 210 online; ERS's A is 24,104, between
  the two. Olathe budgets on 28,140.
- **H is unlikely to be Prince William County** (89,442 budgeted, 89,731 actual), which leaves Fort Bend ISD (79,970
  budgeted including pre-K; 78,060 actual; the state's K-12 count less pre-K is 75,383).
- **G:** Denver's district-run enrollment was 68,451 in October 2025 (charters 20,759), pre-K included; the state's
  K-12 count, 63,669, is within 1% of ERS's 64,279. Austin posts no 2025-26 budget book.
- Boston budgets on about 50,343 (including its early grades, excluding Commonwealth charters); the state's K-12
  count is 41,589 against D's 44,311.
- Cleveland, Columbus, Detroit, North East ISD and Austin post no 2025-26 budget figures; Winston-Salem gives only
  "more than 49,000" (pre-K to 12).
- Budgeted FTE (Olathe, Boulder Valley, Boston, Humble, Prince William) include operations, charters and pre-K, which
  ERS leaves out, so they don't test slide 6 directly.

## ERS partner evidence

`data/ers/partner_evidence.csv` records, for each candidate, any public tie to ERS (board contracts, ERS's own case
studies, staff bios and network lists, data-privacy agreements), with years and sources. ERS's 2025 Impact Report
counts "46 district (& 8 state) partners", the same as the deck's 46 current dots, so "current" most likely means
2025-26 partners. ERS's National CFO Strategy Network lists (2024-25 and 2026) are network members, not necessarily
consulting clients.

| Letter | Tie found | No tie found |
|---|---|---|
| A | Boulder Valley (ERS case study, 2026) | Olathe (and no Kansas dot on ERS's 2025 map) |
| B | Cleveland (recent financial-sustainability partner; CFO network; $10,000 payment, fall 2026) | |
| C | | Capistrano (no searchable agendas) |
| D | Columbus (board-approved agreements every year from Dec 2022 to Nov 2026: $180,000 FY24, $208,000 Sep 2024, $50,000 FY27); Boston (past; CFO network; payments of $2,000-$49,900 a year) | |
| E | North East ISD (data-privacy agreement Sep 2025 to 2028; teacher-teaming work) | Humble, Killeen (no dot near Killeen) |
| F | Detroit (high school redesign: up to $903,500 FY25, $990,000 FY26, $990,000 FY27; CFO network) | Winston-Salem/Forsyth (board records from Jul 2023) |
| G | Denver (2022 spending study; CFO network); Austin (2012-13 only; no dot near Austin) | |
| H | Prince William (CFO network; ruled out by enrollment) | Fort Bend (board records with attachments) |

Board records were searched in a browser (Claude in Chrome) on Dec 2, 2026. ERS's 2025 Impact Report map has
unlabeled dots only. Read by position: 4 dots around Denver/Boulder, 2 around San Antonio, 1 in the Houston area,
none near Austin or Killeen, none in Kansas, one each in central Ohio and near Detroit, one in Southern California,
one in the North Carolina Triad. Its state partners are Michigan, New York, Nebraska, Texas, Tennessee, Alabama,
Maryland and Massachusetts. ERS's Form 990s (2023-2025) name no districts.

ERS's Texas Strategic Resource Use Network (about 60 districts) publishes no member list, so the Texas candidates
without a tie may still be partners. With this evidence: A Boulder Valley, B Cleveland, D Columbus, F Detroit and G
Denver are the likeliest. E leans North East ISD despite its enrollment gap (51,778 against 45,535). C (Capistrano)
and H (Fort Bend) fit the numbers and sit near a 2025 dot, but no tie to ERS is on record.

## Outputs

| File | Contents |
|---|---|
| `data/derived/district_profiles.csv` | Every district: slide 5 measures, CCD staff, Census spending and salary shares, partner-map distance |
| `data/derived/ers_partner_map.json` | Partner dots (lat/lon, kind) with nearby districts; state partners |
| `data/derived/ers_match_candidates.csv`, `ers_match_assignment.json` | Scores and assignments for A-H |
| `data/derived/ers_calibration.json` | Candidates against slides 6, 10 and 18; fits; leave-one-out |
| `data/derived/lm_estimates.csv` | Estimated ERS-style L&M share for districts of 20,000-100,000 students |
| `data/derived/comparables.csv`, `comparables_history.csv` | Comparable districts with all measures; enrollment, staff and salary trends |
| `data/derived/state_enrollment/<ST>.csv` | States' own district enrollment: K-12, pre-K, charter, district-managed |
| `data/derived/state_staff/<ST>.csv` | State staffing files by district, job class, district office and schools |
| `data/derived/ers_style_staffing.csv` | ERS-style categories and position types from the state files |
| `docs/ers-fte-table/index.html` | The schools and staffing table (schools, average size, students per school-based and L&M FTE, their ratio) from ERS's slides alone. Each column links to its calculation, with notes on the figures it takes from slides 5, 6, 10 and 18 and links to the deck on PPS's BoardBook (no images of ERS's slides are published). Also an estimated "Portland 2027 proposed" row: Portland 2026 less PPS's top-line 2027-28 reductions (about 286 school-based FTE; of the about 170 outside schools, the central office target's $9.57M at the L&M cost per FTE, about 56 FTE, counted as L&M and the rest as operations) (`data/pps/budget_2027_28_reductions.json`) (`analysis/build_fte_table_page.py`) |
| `docs/or-district-comparison/index.html` | Oregon district comparison from the budget books: L&M FTE and school-based FTE per 1,000 students and school-based FTE per L&M FTE for 16 districts and three years (2024-25, 2025-26, 2026-27: every 2026-27 adopted book reachable, Medford's approved; PPS's 2026-27 is its proposed book, Bend-La Pine's and Lake Oswego's 2026-27 books weren't reachable), the PPS / Salem-Keizer / Beaverton cluster first. Enrollment: CCD for 2024-25, ODE fall membership 2025-26 for the later years. Three more tables: L&M FTE per 1,000 students by function group (drill-down to the budget lines); budgeted L&M dollars per student by function group for the selected year, with L&M's share of the budget for functions 1000-4999 and dollars per L&M FTE (from the same books' expenditure-by-function tables, `tools/fetch_or_budget_dollars.py` -> `data/derived/or_budget_dollars.csv`; 12 districts, not yet Medford, Corvallis, Bend-La Pine or Lake Oswego). By default salaries and benefits only (objects 100 and 200), from each book's function x object detail (`tools/fetch_or_budget_objects.py`, one reader per district in `tools/or_objects/`, checked against the function totals -> `data/derived/or_budget_objects.csv`); PPS's and Hillsboro's books don't cross function with object, so their General Fund staff costs are estimated from each function's 2024-25 actual staff share (ODE) and marked; all dollars as an option, with North Clackamas's non-staff lines footnoted; non-staff L&M dollars by type (purchased services 300, supplies 400, capital 500, other objects 600 and up) per student and as a share of L&M dollars, with the object lines behind each (3-digit objects for North Clackamas, Tigard-Tualatin, Oregon City and Springfield; major objects elsewhere; PPS's and Hillsboro's rows are their 2024-25 actual spending from ODE, marked); and L&M cost per student by object from ODE's 2024-25 actual spending (administrator, manager, classified and licensed salaries, PERS, other benefits, purchased services, supplies, other); and PERS as a share of salaries in the L&M functions, the school-based functions and all functions, from the same ODE file. Option: Washington's districts over 15,000 students, from the S-275 staff file by activity (narrow L&M = activities 11-14, crosswalk adds 15 and 21, school-based 22-27; actual staff, 2024-25 final and 2025-26 preliminary). Narrow L&M functions (2310, 2320, 2510, 2520, 2610, 2640, 2670) by default, the crosswalk's as an option; General Fund by default, all funds where the book covers every fund. Every number opens its calculation, the function lines and book pages behind it and the original sources; every district opens its detail across the metrics; bar charts and a scatter plot mark the average and median (`analysis/build_or_comparison_page.py`) |
| `data/raw/figures/slide18_students_per_fte.png` (local only: ERS's slide) | Slide 18 annotated with students per school-based FTE (`analysis/annotate_slide18.py`). The bars are school-based FTE per student × 484 (PPS's average school size), not staff per actual school |
| `data/derived/state_salaries/<ST>.csv` | Average salary (base and total where given), FTE and benefits by district, office/school and job class, with a salary group (WA, OK, TX, OH, CO, FL, ID, TN, MD, MA; OR = PPS's budget) (`tools/salaries_common.py`) |
| `data/derived/state_salaries/OEWS.csv`, `OEWS_district_msa.csv` | BLS OEWS May 2025 mean wages for 14 occupations by metro area, state and nation (and national NAICS 611100); PPS's and the peers' CBSAs (`tools/fetch_oews.py`) |
| `data/derived/salary_by_group.csv` | One row per district: average salary for each salary group, its FTE and location, and the metro OEWS means (`analysis/salary_by_group.py`) |
| `data/derived/dollars_to_fte.csv` | Estimated L&M FTE from L&M salary dollars / average L&M salary (WA, OR, TX), with the staffing files' FTE for the check (`analysis/dollars_to_fte.py`) |
| `data/derived/or_budget_fte.csv` | Budgeted FTE by function from Oregon district budget books, with the ERS category (`tools/fetch_or_budget_fte.py`) |
| `data/derived/school_finance/slfs.csv` | Every district x fiscal year (FY2022, FY2023): NCES SLFS school spending and salaries summed over its schools, against the Census F-33 district totals; central (district - schools) salaries and shares, by function (`tools/fetch_school_level_finance.py`) |
| `data/derived/state_finance/<ST>.csv` | WA, MI, MA, OH: district spending by function (activity), object and location (WA school/central), actual and budget, one schema (`tools/fetch_state_finance_<st>.py`, contract in `tools/state_finance_common.py`) |
| `data/ers/function_crosswalk_<ST>.csv` | Each state's functions mapped to ERS categories (lm, shared_services, school_on_central, school, operations, excluded) |
| `data/derived/state_finance/TX.csv`, `CO.csv`, `OR.csv` | TX: every district by function, object and campus/district-wide, 2024-25 actual and 2025-26 budget; CO: programs, all funds, 2024-25 actual (objects and locations for instruction only); OR: every district by function, object and school, 2024-25 actual (`tools/fetch_state_finance_{tx,co,or}.py`) |

## State staffing files (positions, FTE, salaries)

There's no national file at the level of ERS's position types (slide 13). `docs/state-staff-sources.md` lists each
state's best public source as of December 1, 2026. Done so far:

- **Massachusetts** (`tools/fetch_state_staff_ma.py`): FTE by 75 job classes for every district office and school,
  2024-25 and 2025-26; all 396 districts matched to NCES. `data/ers/position_crosswalk.csv` maps job classes to ERS's
  categories and position types, and `analysis/ers_style_staffing.py` applies it.
  - Boston (a D candidate): L&M 6.4% of staff in 2024-25 and 10.8% in 2025-26, against ERS's 7.3% for D. Boston files
    almost all its central staff as "Other District Wide Administrators" (793 FTE in 2025-26), so the state's
    classes can't separate coordinators from individual contributors. Massachusetts's file doesn't settle D.
- **Michigan** (`tools/fetch_state_staff_mi.py`): CEPI's Registry of Educational Personnel FTE by 24 categories for
  every building, fall 2024 and fall 2025; schools are the buildings CCD lists as schools, the district office is
  building 00000 plus non-school buildings. `data/ers/position_crosswalk_MI.csv`: the categories are coarse
  (superintendents and district administrators are one class, so exec_director reads 0), and "Other Support Services"
  (mostly operations, but also central business and IT staff) is excluded.
  - Detroit (an F candidate): L&M 7.8% of 6,208 FTE in 2025-26 (8.0% in 2024-25), against ERS's 5.7% for F; 6.4% if
    instructional coordinators count as School on Central. Mix: coordinator/manager (with exec) 78%, clerical 22%.
- **Maryland** (`tools/fetch_state_staff_md.py`): MSDE's "Staff Employed at School and Central Office Levels" (PDF
  tables, FTE as of October 15), 2024-25 and 2025-26, all 24 school systems and the SEED School; every table's sums
  are checked. Only instructional staff are split by level (schools vs central office); the fetcher sets the level of
  noninstructional staff by position and splits administration clerks by an estimate. `data/ers/position_crosswalk_MD.csv`
  counts noninstructional "Other Professionals" as L&M individual contributors, the largest uncertainty.
  - 2025-26 L&M: Baltimore City (an F candidate) 13.0% of 10,242 FTE (4.3% if those professionals aren't L&M; ERS's
    F is 5.7%), Howard 6.7%, Frederick (a C candidate) 6.0% (ERS's C: 4.0%), Harford 5.5%.
- **Washington** (`tools/fetch_state_staff_wa.py`): OSPI's S-275 personnel database (assignment FTE by program,
  activity, duty and building), 2024-25 final and 2025-26 preliminary; the district office is building codes under
  1500. A job class is activity / duty ("13 Business Office / 94 Office/Clerical"), since the activity separates
  central offices from operations. Pre-K (TK, Head Start, preschool special education), food, transportation,
  maintenance, custodial, security, extracurricular, substitutes and capital projects are excluded. 313 of 320
  districts matched to NCES (the other 7, probably tribal compact schools, have no WA ID in CCD).
  `data/ers/position_crosswalk_WA.csv` is written by the fetcher from its rules: superintendents and deputies are the
  only exec_director codes, and every other administrator and classified director is coordinator/manager.
  - 2025-26 L&M: Seattle (a C candidate) 4.7% of 5,549 FTE (4.9% in 2024-25; ERS's C: 4.0%), Spokane (B) 5.0% of
    2,968 (ERS's B: 6.5%), Tacoma (B) 5.4% of 2,465. Seattle's mix: exec 1%, coordinator/manager 44%, individual
    contributor 38%, clerical 17% (ERS's C: 7/30/50/13).
- **Oklahoma** (`tools/fetch_state_staff_ok.py`): OSDE's School Personnel Records certified and support salary reports
  (person x assignment, no names), 2024-25 and 2025-26 end of year and 2026-27 initial; the district office is site
  050 ("districtwide"). A person's assignments are capped at 1.0 FTE (support staff are often reported at 1.0 in each
  of several jobs), split by base salary. 541 of 544 districts matched to NCES (3 new charters aren't in CCD).
  `data/ers/position_crosswalk_OK.csv` maps the state's job codes; support managers and supervisors (109, 110, 513)
  count as L&M though some run operations.
  - 2025-26 L&M: Tulsa (a D candidate) 9.7% of 3,906 FTE (9.9% in 2024-25, 9.6% in 2026-27; ERS's D: 7.3%); mix exec
    4%, coordinator/manager 36%, individual contributor 40%, clerical 21% (ERS's D: 5/27/40/27). Oklahoma City 7.0% of
    3,679 (exec 1/50/29/19).

**District totals by position** (`analysis/lm_by_position.py`, files listed in `docs/state-staff-downloads.csv`):
Texas, Ohio, Virginia and Kansas report staff by position for each district, but not by building. L&M is estimated from
titles alone (a low-high range, the high end adding positions the state's categories don't place). Operations,
substitutes and extracurricular staff are excluded. Output: `data/derived/lm_by_position.csv`. Tests against slide 10
(L&M) and slide 6 (FTE per 1,000 students, ERS's value / 39,805 x 1,000):

- **E:** North East ISD 3.3-6.5% (ERS 3.2%), 126 FTE per 1,000 (ERS 117); Humble 4.4-4.7%, Killeen 4.2-5.4%, both
  above E's 3.2%. Henrico, VA 1.6-4.5%, 119 per 1,000, but its English learners (7.6%) are half E's.
- **H:** Fort Bend 2.7-5.2% (ERS 3.6%), 116 per 1,000 (ERS 108). Prince William 4.7-6.3%, 130 per 1,000, further
  against it.
- **G:** Austin 3.0-7.9% (ERS 7.6%), 136 per 1,000 (ERS 144).
- **B and D (Ohio, one rule for both):** Cleveland 7.5-8.2% (B: 6.5%), 159 per 1,000 (B: 150). Columbus 3.7-4.8%
  (D: 7.3%), 146 per 1,000 (D: 139). Ohio's clerical code mixes school and central staff, and code 110
  (supervisor/manager) includes operations managers.
- **A (Kansas):** Olathe 2.3-3.7% and Shawnee Mission 2.8-3.6%, against A's 7.0%. Kansas's categories leave many
  central staff in "Others", so this is a floor. Olathe has 141 FTE per 1,000 against A's 110.
- **C:** Plano 3.6-5.5% and Round Rock 3.2-4.2% (ERS 4.0%).
- Texas exec/director counts run about twice ERS's slide 14 (Texas codes every program director with the executive
  directors), so they don't test the letters.
- **California:** certificated staff are headcounts. The district office's administrators (district less schools)
  run high (8-16% L&M), so the California rows aren't usable yet.

Colorado's staff statistics cover teachers, principals, superintendents and support ratios only, with no central
office categories.

Added December 3 (`tools/fetch_state_staff_files.py`), each with a gap that pulls its L&M share down. Read them
within the state, not against ERS's level:

| State | File | Gap | Median L&M, districts over 1,500 FTE |
|---|---|---|---|
| FL | 2025-26 administrative and support staff, teachers from the salary file | Headcounts; no counselors or media specialists; central clerical not separable | 2.0-4.1% |
| ID | 2025-26 all-staff salary summary, FTE by activity | Good detail; only Boise and West Ada are large | 3.5-4.2% |
| UT | 2024-25 licensed and classified FTE (EDFacts categories) | LEA administrators are few, LEA support is wide | 1.2-4.7% |
| GA | 2024-25 certified personnel by school (8010 = central office) | Certified staff only | 1.5% |
| LA | 2023-24 AFSR item 6 | District administrators only; total includes operations | 1.3% |

- Manatee (E) 1.7-3.6% and Lee (H) 2.0-3.8% bracket ERS's 3.2% and 3.6%.
- Boise (A) 3.5-3.8% is about half A's 7.0%.
- Tennessee, Wisconsin, North Carolina and Arizona come by browser (`docs/state-staff-browser-recipe.md`).

**Wisconsin** (`tools/fetch_state_staff_wi.py`): the WISEstaff all-staff export, 2025-26, aggregated by work agency,
district office ("District wide") or school, and position / assignment area. It feeds `ers_style_staffing.py` like
the other states with a building split. `data/ers/position_crosswalk_WI.csv` is written by rule. Assignment areas
separate clerical, business office, HR and computer staff from maintenance, drivers, food service and coaches. The
person-level export is deleted after aggregating.
- Milwaukee (a D and F candidate): L&M 8.3% of 7,394 FTE (ERS's D: 7.3%, F: 5.7%). Mix: exec 1%, coordinator/manager
  33%, individual contributor 26%, clerical 40% (D: 5/27/40/27; F: 6/57/27/10). MPS codes its executives as "Central
  Office Administrator", so exec reads low.
- Madison 5.4% of 3,727 FTE.

By title (`lm_by_position.py`):
- **Tennessee** (2024-25 Annual Statistical Report, tables 3-1 to 4-2): Nashville (a G candidate) 6.9-7.8% against
  G's 7.6%, with 133 FTE per 1,000 (G: 144). Knox 4.5%, Hamilton 4.7-6.3%. Other staff tables omit staff some
  districts get through city or county government (Rutherford reads 0.2-0.8%).
- **North Carolina** (Statistical Profile table A6, 2025-26 positions): "Official Adm., Mgrs." is the only central
  category, so the range is wide. Winston-Salem/Forsyth (F) 0.5-6.7% (F: 5.7%), 108 positions per 1,000 (F: 124).
  Guilford 1.1-4.6%. Doesn't settle F.
- **Arizona** (Auditor General FY2025 data file) gives students per administrative position (school and district
  administrators together), not counts, so it isn't in the L&M estimate.

## Finance data (dollars by function and school)

Sources: `docs/finance-sources.md`; what needs a browser or a request: `docs/finance-browser-recipe.md`.

### School-level vs district spending (NCES SLFS)

`tools/fetch_school_level_finance.py` sums NCES's School-Level Finance Survey (every public school's current spending,
and salaries and benefits for nine functions) to each district and subtracts it from the district's Census F-33
totals, so central salaries = district salaries - the sum of its schools, on one national basis. FY2022 and FY2023
(provisional) are the only SLFS years NCES publishes; the Census hasn't published FY2025, so FY2023 is the latest
year with both. The Urban Institute portal has no SLFS endpoint, and Edunomics Lab's NERD$ is by request only.

- Every state files SLFS, but salaries by function are missing in AK, CA, KS and PA both years, and in FY2023 also DC,
  HI, IL, MD, ND, NH, NV, NY and SD (lump sums only). Of the peers, Capistrano, the four Maryland districts, Wichita
  and Olathe have no salary split; Detroit (Michigan) and Boulder Valley and Denver (Colorado) report a third or more
  of school spending as lump sums.
- States differ in what they leave out of schools, and that drives the "central" share more than the districts do.
  Texas, Massachusetts and Wisconsin (from FY2023) prorate district costs to schools, so district - schools is about 0.
  Oregon and Washington keep a DISTRICTWIDE record with every unallocated salary, central office or not (PPS: $81M of
  instruction salaries, such as itinerant and special education teachers). `central_kept_apart` (the share of the
  F-33's general administration and business/central salaries not placed in schools) shows which kind a state is;
  compare central shares only where it is near 1 and `school_salary_detail_share` is high.
- `central_admin_salary_share` keeps only the functions nearest ERS's L&M (instructional staff support, general and
  school administration, business/central/other) not placed in schools. Across 190 districts with over $100M of
  salaries, full salary detail and central kept apart, FY2023: median 6.5% (10th-90th percentile about 4-10%);
  the all-function central salary share median is 20%.
- FY2023, central salary share / central admin share: PPS 45.9% / 11.6% (Oregon's large districts: 18-53% / 7-14%:
  Beaverton 22.6% / 6.7%, Salem-Keizer 34.6% / 12.6%); Seattle 28.5% / 10.1%, Spokane 15.0% / 6.3%, Tacoma 20.7% /
  8.1%; Cleveland 22.0% / 7.5%, Columbus 7.6% / 5.6%, Cincinnati 14.6% / 7.1%; Tulsa 23.1% / 11.7%, Oklahoma City
  19.6% / 9.7%. Texas, Boston and Milwaukee read about 0 (prorated), Denver and Boulder Valley 26% and 25% with a
  third of school spending in lump sums.

### Salaries

To turn salary dollars by function into FTE (dollars / the average salary of the staff in that function), every
salary source is written in one format (`tools/salaries_common.py`): `data/derived/state_salaries/<ST>.csv`, one row
per district (blank `leaid` and `district` = statewide), school year (spring), location (office, school or all),
`job_class` (spelled as in the state's staffing file, so `data/ers/position_crosswalk_<ST>.csv` applies), `salary_group`
(lm_exec, lm_coord_manager, lm_individual_contributor, lm_clerical, shared_services, school_admin, teacher,
school_support, other), FTE, FTE-weighted average salary, `salary_basis` (base or total), average benefits where given,
and source.

```
python -I tools/fetch_state_staff_wa.py --salaries   # WA S-275: base and total salary, benefits (staff CSV untouched)
python -I tools/fetch_state_staff_ok.py --salaries   # OK personnel records: base, total, fringe (staff CSV untouched)
python -I tools/fetch_state_salaries.py              # TX, OH, CO, FL, ID, TN, MD, MA, OR (PPS)
python -I tools/fetch_oews.py                        # BLS OEWS metro, state and national means (api.bls.gov)
python -I analysis/salary_by_group.py                # district x group table, with PPS and the peers printed
```

| State | Source | Years | Location split | Groups | Notes |
|---|---|---|---|---|---|
| WA | S-275 person x assignment | 2024-25 final, 2025-26 prelim | office / school | all, by the WA crosswalk | Base = assignment salary / FTE; total adds supplemental pay (each person's `tfinsal` apportioned); benefits = insurance + mandatory. Use 2024-25: the 2025-26 preliminary file has assignment-salary errors (Tacoma administrators' base up to 2x their total) and no total pay in some districts (Royal, Eastmont) |
| OK | School Personnel Records | 2024-25, 2025-26 EOY, 2026-27 initial | office (site 050) / school | all, by the OK crosswalk | Total adds extra duty and other pay (separate rows per person, apportioned); fringe excludes state-paid retirement |
| TX | PEIMS staff salaries and FTE | 2024-25, 2025-26 | all (roles are central or campus) | all | Average base pay |
| OH | ODEW position export | FY2025 | all | all | Clerical (502) mixes school and central; supervisors/managers (110) include operations |
| CO | CDE average salary reports | 2024-25, 2025-26 | | teacher, principal (with APs), superintendent | No central categories |
| FL | FLDOE select positions | 2025-26 | all | all but central IC beyond accountants | Headcounts, not FTE |
| ID | All Staff Salary Summary | 2025-26 | district vs building clerical | all | Base and total |
| TN | ASR table 5 | 2024-25 | | teacher, principal, superintendent | No FTE |
| MD | Analysis of Professional Salaries (PDF) | October 2025 | | professional staff only | Means, no FTE; no clerical or noninstructional professionals |
| MA | DESE district indicators | 2017-18 to 2024-25 | | teacher | |
| OR | PPS 2026-27 Adopted Budget | 2026-27 | | PPS only, 4 employee types | Benefits = PPS's payroll load (56% of salaries); "administrator" mixes principals and central administrators, "nonrep" central professionals and managers |

Not covered: Michigan (CEPI/MDE publish no district salaries by position; Bulletin 1014's district-level average
teacher salary is only in its Excel export, which the page doesn't link: `docs/finance-browser-recipe.md`), Wisconsin
(the WISEstaff export has salary and fringe, but it was deleted after aggregating staff; a fresh export plus a salary
pass in `fetch_state_staff_wi.py` would add it), Oregon beyond PPS (ODE publishes no salaries by position; TSPC
none). Detroit and Milwaukee fall back to OEWS.

**OEWS** (`data/derived/state_salaries/OEWS.csv`): May 2025 annual mean wages for 14 occupations (education
administrators, financial, HR and IT managers, HR specialists, accountants, IT analysts and support, secretaries,
bookkeepers, teachers) in the 18 metro areas of PPS and the peers, their 10 states and the nation, all industries;
for the nation in NAICS 611100 also employment and median. bls.gov's download pages refuse scripts (403), so these
come from BLS's public API (version 1, no key, 25 queries a day; responses cached). State x industry 611100 and
employment by area need the browser-saved files (`docs/finance-browser-recipe.md`); `fetch_oews.py` reads them if
present. `OEWS_district_msa.csv` maps PPS and the peers to CCD's CBSA.

Average salary, $000, base pay (`analysis/salary_by_group.py`; L&M from district-office rows where split):

| District | Year | Exec | Coord/mgr | Indiv. contrib. | Clerical | School admin | Teacher | MSA ed admin / secretary (OEWS) |
|---|---|---|---|---|---|---|---|---|
| Portland (PPS) (OR) | 2026-27 |  |  | 114 |  | 170 | 102 | 138 / 57 |
| Seattle (WA) | 2024-25 | 312 | 184 | 110 | 86 | 188 | 95 | 167 / 62 |
| Spokane (WA) | 2024-25 | 310 | 135 | 79 | 67 | 145 | 93 | 144 / 52 |
| Tacoma (WA) | 2024-25 | 309 | 207 | 130 | 99 | 203 | 113 | 167 / 62 |
| Tulsa (OK) | 2025-26 | 160 | 84 | 68 | 47 | 78 | 52 | 92 / 43 |
| Oklahoma City (OK) | 2025-26 | 237 | 95 | 71 | 48 | 85 | 54 | 98 / 43 |
| North East ISD (TX) | 2025-26 | 211 | 101 | 73 | 40 | 88 | 65 | 91 / 44 |
| Fort Bend (TX) | 2025-26 | 223 | 129 | 87 | 50 | 101 | 69 | 101 / 47 |
| Austin (TX) | 2025-26 | 219 | 142 | 85 | 57 | 96 | 67 | 96 / 49 |
| Cleveland (OH) | 2024-25 | 179 | 72 | 60 | 45 | 116 | 86 | 100 / 47 |
| Columbus (OH) | 2024-25 | 237 | 126 | 88 | 53 | 118 | 88 | 102 / 49 |
| Cincinnati (OH) | 2024-25 | 213 | 112 | 81 | 57 | 117 | 84 | 104 / 51 |
| Denver (CO) | 2025-26 | 363 |  |  |  | 117 | 88 | 120 / 53 |
| Boulder Valley (CO) | 2025-26 | 316 |  |  |  | 144 | 102 | 144 / 53 |
| Detroit | | no state file | | | | | | 112 / 50 |
| Boston (MA) | 2024-25 |  |  |  |  |  | 140 | 130 / 59 |
| Baltimore City (MD) | 2025-26 | 241 | 123 |  |  | 151 | 91 | 129 / 51 |
| Frederick (MD) | 2025-26 | 226 | 129 |  |  | 137 | 85 | 138 / 56 |
| Howard (MD) | 2025-26 | 230 | 155 |  |  | 161 | 96 | 129 / 51 |
| Harford (MD) | 2025-26 | 237 | 137 |  |  | 141 | 85 | 129 / 51 |
| Milwaukee | | no state file | | | | | | 116 / 50 |

Checks: central coordinators/managers run $72-207k and clerical $40-99k, within or near the expected ranges ($90-250k,
$35-70k); Washington's are higher across the board (Tacoma's clerical $99k, Seattle's $86k). Low readings are coding
artifacts: Ohio's 110/113 codes include program and operations supervisors (Cleveland coordinators $72k), and
Oklahoma's 109 MANAGER and 110 NONINST PROG DIRECTOR include operations managers (Tulsa $84k). PPS's figures are
budget averages by bargaining group, not positions: its nonrep average ($114k) is closest to central individual
contributors plus managers, and its administrator average ($170k) mixes principals and central administrators.

### State finance by function and object (WA, OH, MA, MI)

`tools/fetch_state_finance_<st>.py` writes `data/derived/state_finance/<ST>.csv` (state, fiscal_year (spring year),
basis, leaid, state_dist_code, district, fund_scope, function_code, function_name, object_group, program_or_location,
amount) and `data/ers/function_crosswalk_<ST>.csv` (function to ERS category: lm, shared_services, school_on_central,
school, operations, excluded). Every function has a `total` row; where the state splits objects, the salaries,
benefits, purchased_services, supplies and other rows add up to it (`tools/state_finance_common.py` checks this). Rows
with no `total` (MI's `BEN-*`, OH's `OBJ-ALL`) are memo rows already inside the totals. Each fetcher prints the
priority districts' L&M dollars per student and as a share of spending on lm + shared services + school on central +
school (operations, debt, capital and other exclusions left out), and L&M dollars per L&M FTE from
`ers_style_staffing.csv` (nearest year) or `lm_by_position.csv`.

```
python -I tools/fetch_state_finance_wa.py   # OSPI F-196 2024-25 actual (by school) and F-195 2026-27 budget
python -I tools/fetch_state_finance_mi.py   # MDE Bulletin 1011, 2024-25 actual
python -I tools/fetch_state_finance_ma.py   # DESE EOYR by function code, 2024-25 actual
python -I tools/fetch_state_finance_oh.py   # DEW District Profile Report (EFM areas), FY2025 actual
```

FY2025 actuals (2024-25), CCD 2024-25 enrollment:

| District | L&M $M (salaries) | Per student | Share of non-operations spending | L&M FTE | L&M $ per L&M FTE |
|---|---|---|---|---|---|
| Seattle | 58.0 (36.4) | $1,143 | 5.8% | 267 (2024-25) | $136k salaries |
| Spokane | 21.6 (14.2) | $749 | 4.7% | 164 | $87k salaries |
| Tacoma | 28.7 (20.6) | $994 | 6.3% | 132 | $156k salaries (high) |
| Boston | 61.0 (no split; no benefits) | $1,323 | 5.5% (9.5% with 2110) | 572 (2024-25) | $107k total dollars |
| Detroit | 22.8 (9.4) | $467 | 2.6% (7.5% with 28x-29x) | 480 (2024-25) | $20k salaries (too low) |
| Cleveland | 131.3 EFM administration (upper bound) | $3,962 | 20.1% | 367-402 (by title) | $327-357k (too high) |
| Columbus | 166.8 (upper bound) | $3,586 | 19.8% | 240-311 | $537-695k (too high) |
| Cincinnati | 92.9 (upper bound) | $2,689 | 16.8% | 168-220 | $422-553k (too high) |

#### Washington

OSPI's SAFS data files: "Actuals Child General Fund Expenditures" 2024-25 (district x program x activity x object x
school; sums to the district file) and "Budget General Fund Expenditures" 2026-27 (no school). School codes under
1500 are district offices (`central`), as in the S-275. function_code is the activity (11 board ... 75 motor pool),
except pre-K programs (`PK`) and community service programs (`CS`), which ERS leaves out. L&M = activities 11-15 and
21 (supervision of instruction) at the district office; 31/33/34 (professional development, curriculum, state
learning days) are school on central; 22, 32, 72-74 shared services. Objects 2-3 salaries, 4 benefits, 5 supplies, 7
purchased services, 8/9/0/1 other (0/1 are transfers between activities). 313 of 319 districts matched to NCES (the
six unmatched are tribal compact schools with no WA ID in CCD).

- 2026-27 budgets: Seattle L&M $64.2M (salaries $41.2M), 5.7%; Spokane $28.1M, 5.6%; Tacoma $31.4M, 6.4%.
- Check against the S-275 (same activity codes): salaries in activities 11-15 / S-275 FTE in 11-15 = Spokane $107k,
  Seattle $147k, Tacoma $157k (2024-25). The F-196 salaries include supplemental, hourly and overtime pay that the
  S-275's base-contract FTE doesn't count, so Seattle's and Tacoma's read high; Spokane's ERS-style L&M FTE
  includes curriculum and professional-development directors paid under activities 31/33, so its $87k reads low.

#### Michigan

MDE's Bulletin 1011 data export (one row per district and fund, from the audited financial reports) gives each
function group's total and salaries: 23x general administration and 25x business administration are L&M. 28x-29x
(central support: planning, communications, HR, data processing; other support) is shared services and the upper
bound, less 293 athletics and 297 food, which are given separately. Benefits are given only for instruction and
support as a whole (memo rows). Funds: general fund and special revenue (food, athletics). All 814 districts and
PSAs matched to NCES.

- Detroit's function-coded salaries don't match its CEPI L&M FTE (480 district-office administrators and support
  staff): 23x+25x salaries are $9.4M, and with all 28x-29x salaries ($14.3M, athletics included) $49k per FTE. Its 22x
  instructional staff support salaries ($30.6M) would bring it to about $113k, so Detroit codes much of its central
  staff under instructional support. Use the dollars for shares, not for salary per FTE, in Michigan.

#### Massachusetts

DESE's End of Year Financial Report by function code ("District Expenditures by Function Code" on the
Education-to-Career hub, the figures behind DESE's per-pupil reports), 2024-25, general fund (school committee and
municipal) and grants/revolving funds. No object split, and benefits are their own 5xxx functions, so L&M (1110-1430)
is dollars without benefits. 1450 district-wide administrative technology is shared services; 2110 supervisory
curriculum directors and department heads (district and school) is school on central and the upper bound. 318
districts, all matched.

- Boston: 1xxx L&M $61.0M against 572 L&M FTE in 2024-25 ($107k each, plausible); with 2110 $104M ($182k). DESE's
  2025-26 staffing file has 998 L&M FTE (793 "Other District Wide Administrators"), which the 2024-25 dollars ($61k
  each) don't support: the 2025-26 jump looks like a recoding of staff, not new spending.

#### Ohio

DEW's District Profile Report FY2025 gives per-pupil spending in the Expenditure Flow Model's five areas
(administration, building operations, staff support, pupil support, instruction) and the district's object shares.
Multiplied by Enrolled ADM, every district's areas equal the Education Fiscal Data Project benchmark report's EFM total
to the dollar. EFM "administration" is central administration (board, superintendent, fiscal, business, central
support services including IT and HR) plus school-building administration (principals' offices), so it is an upper
bound for L&M, and too broad: $250k-$420k per EMIS administrator FTE and $330k-$700k per L&M FTE (by title) in the
three cities. The report card's spending files split central office from school sites, but they're served through
the report card site's download links only (`docs/finance-browser-recipe.md`).

### State finance by function and object (TX, CO, OR)

Same schema and checks as the section above (`tools/state_finance_common.py`).

```
python -I tools/fetch_state_finance_tx.py   # TEA PEIMS 2024-25 actual and 2025-26 budget, by campus/district-wide
python -I tools/fetch_state_finance_co.py   # CDE revenue and expenditure comparisons, FY2024-25 actual
python -I tools/fetch_state_finance_or.py   # ODE actual expenditure data 2024-25, by school
```

Priority districts. Shares are of spending on lm + shared services + school on central + school. Per-student figures
use CCD 2024-25 enrollment, charters and pre-K included:

| District | Year | L&M $M (salaries) | Per student | Share | Upper bound (adds) |
|---|---|---|---|---|---|
| Portland | FY2025 actual | 73.5 (40.6) | $1,695 | 9.2% (5.3% without 2190) | 15.4% (2210, 2240, 2660) |
| Salem-Keizer | FY2025 actual | 24.3 (13.7) | $640 | 4.3% (3.5%) | 9.5% |
| Beaverton | FY2025 actual | 27.5 (14.2) | $725 | 4.8% (3.4%) | 9.0% |
| North East ISD | FY2025 actual / FY2026 budget | 15.8 (9.3) / 20.0 (15.0) | $281 / $354 | 2.9% / 3.9% | 4.2% / 4.6% (13, 53) |
| Fort Bend ISD | same | 23.5 (15.1) / 22.4 (17.1) | $295 / $281 | 2.9% / 3.0% | 7.0% / 5.5% |
| Austin ISD | same | 34.4 (21.3) / 28.8 (21.2) | $476 / $398 | 4.0% / 3.5% | 11.8% / 6.0% |
| Houston ISD | same | 79.9 (49.5) / 62.2 (44.4) | $452 / $352 | 3.9% / 3.6% | 7.4% / 5.9% |
| Denver | FY2025 actual | 30.9 (2300 only; no salaries) | $342 | 2.2% | 12.9% (other support) |
| Boulder Valley | FY2025 actual | 5.8 (2300 only) | $207 | 1.2% | 17.9% |

#### Texas

TEA's "PEIMS Single File Financial Data Downloads": District 2024-25 Financial Actual Data (every fund) and District
2025-26 Financial Budget Data (general fund, food service 240 and debt service 599 only: the funds districts must
budget). One row per district, fund, function, object and organization (FIN_UNIT). Organizations 001-698 are campuses
(`school`); 699 (summer school) and 700-999 (701 superintendent's office, 702 board, 703 tax office, 750-799 other
administrative offices, 998 other, 999 undistributed) are `central`. Objects 611x-613x salaries, 614x benefits, 62xx
purchased services, 63xx supplies, 64xx-66xx other. Governmental funds only (1xx general, 2xx-4xx special revenue, 5xx
debt service, 6xx capital projects; 7xx proprietary and 8xx fiduciary left out). All 1,019 districts matched to
NCES; charter schools (their own districts, separate files) aren't fetched.

- L&M = functions 41 (general administration) and 21 (instructional leadership) at district-wide organizations; 13
  (curriculum and staff development) and 53 (data processing) are shared services and the upper bound; 11-33 at
  district-wide organizations are school on central; 36 extracurricular and 61, 71, 81, 91-99 (recapture,
  shared services arrangements, appraisal districts) excluded.
- Function-coded L&M is a floor. Districts charge much of function 21 to campuses (North East ISD $6.2M of $7.1M in
  salaries; Houston $67.6M of its 41+21 spending, all funds), and some central staff to 11, 13 or 31 at organization 999. Against
  `lm_by_position.csv`'s L&M FTE (by title, 216-424 at North East ISD), the salaries give $22k-$43k per FTE, too low
  to be the same people. Use the dollars for shares and the title counts for FTE.

#### Colorado

CDE's "School District Revenues and Expenditures" comparisons, FY2024-25 (latest section of
https://ed.cde.state.co.us/cdefinance/revexp): instruction by object (IVA) and by location (IIIA), support programs
(IVB) and all programs (IVC), all funds, every district and BOCES (200 of 204 matched to NCES; the four unmatched are
BOCES codes 8041-8044). Only instruction has objects (salaries, benefits, purchased services, supplies, other, for the
district as a whole) and locations (schools vs centralized services, district-wide costs and other units). Support
programs are totals with no location: 2100 pupil, 2200 instructional staff, 2300 general administration, 2400 school
administration, 2600 operations, 2700 transportation, 3100 food, and "Other Support" (2500 business, 2800 central and
2900 other, together). District-authorized charter schools are inside their districts' figures.

- L&M can only be bracketed. 2300 (board and superintendent's offices) alone is far too low (Denver 2.2%, Boulder
  Valley 1.2%); adding all of Other Support (business, HR, communications and IT together) is too high (12.9%, 17.9%:
  Boulder Valley's Other Support is $83M, 11% of all its spending, more than its operations). Neither is usable as an
  ERS-style L&M share. No salaries outside instruction. The school- and program-level detail by object is on CDE's
  Financial Transparency site, which didn't respond to scripts (`docs/finance-browser-recipe.md`).

#### Oregon

ODE's "2024-25 Actual Expenditure Data" (Detailed District Revenue and Expenditure Dashboard page): every district and
ESD by fund, PBAM function (4 digits), object and school. Rows charged to the district itself (school ID = district
ID) are `central`, rows with a school's ID are `school`. Governmental funds only (100 general, 200-299 special revenue,
300 debt service, 400 capital projects); 500 enterprise, 600 internal service and 700 trust funds, and object 690
grant indirect charges, are left out because they count central costs twice. Objects 1xx salaries, 2xx benefits,
3xx purchased services (360 charter payments and 37x tuition are other), 4xx supplies, 5xx-7xx other. ODE's
institution IDs are CCD's state IDs (PPS is 2180; 1924 is North Clackamas). All 216 matched to NCES. ODE publishes
no statewide budget file.

- L&M = 2190 (direction of student support services), 2310-2320 (board, executive), 2510-2520 (business, fiscal),
  2570 (purchasing, warehousing, printing), 2610-2640 (central direction, planning and research, communications, HR),
  2670 and 2690, at the district office. 2210 (improvement of instruction), 2240 (staff development) and 2660
  (technology) are shared services and the upper bound; 2230 assessment and 2680 translation shared services; 1xxx,
  21xx and 24xx at the district office school on central; 1113/1122/1132 extracurricular, 1140 pre-K, 1300 adult,
  2700 supplemental retirement, 3200-3500, 4xxx and 5xxx excluded.
- PPS's L&M is about 2.5 times its Oregon peers' per student. 2190 holds most of the gap: PPS $31.5M ($16.4M
  salaries) against Salem-Keizer's $4.6M and Beaverton's $7.7M. 2190 probably holds special education and student
  services program staff that ERS would put in School on Central. Without 2190, PPS is 5.3% against 3.4-3.5%.
- PPS's 2024-25 school-on-central (1xxx, 21xx, 24xx at the district office) is $230M, against Salem-Keizer's $105M.

### State finance by function and object (CA) (`tools/fetch_state_finance_ca.py`)

California's SACS unaudited actuals: every district's spending by fund, resource, goal, function and object, from
CDE's Annual Financial Data downloads. Only **2024-25 (FY2025)** is out: CDE posts each year about a year after it
closes, so 2025-26 isn't available yet, and CDE publishes no budget-year file. The download is a self-extracting
archive; the tool reads it as a zip (never runs it) and queries the Access database inside through the Microsoft
Access ODBC driver (pyodbc, Windows). www.cde.ca.gov now sends scripts to a bot check; its download server
(www3.cde.ca.gov) answers them.

- Kept: expenditures (objects 1000-7999) in governmental funds, less indirect cost transfers (objects 7300-7399,
  function 7210) and charter schools (their own funds 09 and 62, and charters reporting in their authorizer's General
  Fund). Pre-K and adult education goals become functions 'PK' and 'AD' (excluded). SACS has no building split for
  district staff, so location is 'all'.
- Crosswalk (`data/ers/function_crosswalk_CA.csv`): L&M is board and superintendent (71xx, including public
  information and audits), other general administration (7200, 7600), fiscal (73xx), HR (74xx, less 7410 staff
  development), central support (75xx: planning, purchasing, warehouse, printing) and instructional administration of
  special projects (2150, debatable). Instructional supervision, research, curriculum and staff development
  (2100-2140) and data processing (7700) are shared services, in the upper bound.
- Capistrano Unified (a C candidate), 2024-25: L&M functions $18.8M ($7.6M salaries), $466 per student, 3.2% of
  non-operations spending; 9.6% with the upper bound. Long Beach $670 per student, Fresno $906, San Diego $888,
  Oakland $1,194, San Francisco $1,270.
- **Function-coded L&M salaries look like a floor:** divided by the title-based L&M FTE range from the state staff
  file (`analysis/lm_by_position.py`), they come to $27,000-50,000 per FTE for most districts, far below a plausible
  average. California districts appear to charge much central staff time to other functions (as Texas does), or the
  title-based count is broad; don't convert California's L&M dollars to FTE yet.

### Dollars to FTE (`analysis/dollars_to_fte.py`)

L&M salary dollars at the district office (functions the state's crosswalk calls L&M, latest actual year) divided by
the district's average L&M salary (ERS's position-type mix applied to the district's salaries by type, moved to the
finance year at 3% a year) give an estimated L&M FTE. Only Washington, Oregon and Texas report salaries by function
and location. Output: `data/derived/dollars_to_fte.csv`.

- **Check (Washington):** for the 31 districts over 10,000 students, the estimate is 0.97 of the S-275's L&M FTE
  (middle half 0.92-1.02): Seattle 259 against 260, Tacoma 129 against 133, Spokane 129 against 147.
- **Texas fails the check:** its function-coded L&M is about 0.4 of the title-based count (districts charge much
  instructional leadership to campuses), so Texas dollars are a floor and aren't ranked.
- **PPS, FY2025 (2024-25 actual):** $40.6M of L&M salaries / $99,900 (PPS's 2026-27 averages for administrators,
  nonrepresented and classified staff, Portland's slide 13 mix, moved back two years) = **406 FTE**; 242 without
  function 2190 (direction of student support services, $16.4M, mostly special education program administration).
  ERS counts 372 L&M FTE for Portland 2025 (2025-26 budget), between the two.
- **Rank among Washington and Oregon districts of 24,000-75,000 students and 50-125 schools** (Seattle, Spokane,
  Tacoma, Salem-Keizer, Beaverton, PPS): PPS is the heaviest on every measure, at $1,000 of L&M salaries per student
  (median $617), 100 students per L&M FTE (median 218) and 5.1 L&M FTE per school (median 2.5). Without 2190: $596
  per student, 167 students per L&M FTE, 3.1 per school, still the heaviest. Salem-Keizer and Beaverton are
  $367-387 per student (about $300 without 2190), and the Washington districts $504-735.
- Oregon's other districts have no salary file, so they use PPS's averages.

### Oregon budget books (`tools/fetch_or_budget_fte.py`)

Oregon publishes no staff file with central-office positions, but district budget books (Local Budget Law documents)
are laid out by the same PBAM function codes as ODE's spending file, and many print budgeted FTE beside each function.
The tool reads those tables from word positions in the PDF (each document's table title, columns and years are set in
its `DOCS` list) and writes `data/derived/or_budget_fte.csv` (district x document x fund x year x version x function,
with the crosswalk's ERS category; sub-functions such as 2321 or 2542 take their function's). `dollars_to_fte.py`
adds the budgeted FTE in L&M functions for the finance year in two views: all funds (`budget_lm_fte`,
`budget_lm_fte_ex2190`) where the book covers every fund, and the General Fund (`budget_gf_lm_fte`, ...) for every
district but Corvallis (from a General Fund book, a book's General Fund table, or the General Fund rows of an
all-funds table). Salary dollars / budgeted FTE (`budget_avg_lm_salary`, `budget_gf_avg_lm_salary`) is the
district's own average L&M salary.

- **Read so far:** 16 districts, every Oregon district over 5,500 students except Eugene, Gresham-Barlow, David
  Douglas, Klamath County, McMinnville and Grants Pass.

  | District | Document | Scope |
  |---|---|---|
  | PPS | proposed books for 2025-26 and 2026-27 (each prints the prior year's adopted FTE; taken from the Right Size Portland BoardBook archive, since www.pps.net answers scripts with 403) | all funds |
  | Salem-Keizer | 2025-26 adopted | General Fund |
  | Beaverton | 2025-26 proposed (BoardBook) | all funds; General Fund table |
  | Hillsboro | 2025-26 adopted (FTE for 2025-26 only) | General Fund |
  | Bend-La Pine | 2025-26 adopted (Wayback copy), with FY2023-FY2025 actuals | all funds, General Fund apart |
  | North Clackamas | 2025-26 adopted (FTE for 2025-26 only) | General Fund |
  | Medford | 2025-26 proposed (BoardBook), FY2016-FY2026 | all funds; General Fund for 2025-26 only |
  | Tigard-Tualatin | 2025-26 adopted | General Fund |
  | Greater Albany | 2025-26 adopted (2024-25 adopted and 2025-26 proposed FTE) | General Fund |
  | West Linn-Wilsonville | 2025-26 adopted | General Fund |
  | Springfield | 2025-26 adopted | General Fund |
  | Reynolds | 2025-26 adopted | General Fund and grant funds, General Fund apart |
  | Lake Oswego | 2025-26 adopted | General Fund |
  | Oregon City | 2024-25 adopted (Wayback copy) | General Fund |
  | Redmond | 2025-26 adopted | General Fund |
  | Corvallis | 2025-26 adopted, with 2021-22 to 2023-24 actuals | all funds (no General Fund split) |

  The parsed totals match the books' printed totals for every district checked (all but Oregon City, whose book
  prints no General Fund FTE total, and Hillsboro and North Clackamas are checked for 2025-26 only). Most districts'
  own sites answer scripts with 403; their books came from the hosts in `docs/finance-browser-recipe.md`.

- **Check, FY2025 (2024-25 adopted or amended budget; 2025-26 for Hillsboro and North Clackamas):** the dollars
  estimate (General Fund salaries against a General Fund book) divided by budgeted L&M FTE is 0.93-1.07 for 12 of the
  16: Salem-Keizer 1.03, Beaverton 1.02, Bend-La Pine 0.99, North Clackamas 0.98, Hillsboro 0.96, Tigard-Tualatin
  0.96, Springfield 1.03, Reynolds 1.02, Corvallis 1.02, Redmond 1.00, West Linn-Wilsonville 0.93, Lake Oswego 1.07.
  Their salary dollars per budgeted L&M FTE are $96,000-110,000, against the $102,700 assumed from PPS's rates, so
  PPS's rates are a fair stand-in for Oregon districts without a salary file. Greater Albany is 0.83, Oregon City 1.13.
- **Medford, 1.61:** it puts $2.7M of salaries in function 2630 (information services, L&M in the crosswalk) in its
  spending report, but budgets its 33 IT staff in 2661 (technology). Function coding isn't uniform across Oregon
  districts, and a district's budget book is the way to catch it.
- **PPS, 1.17 (1.07 without 2190):** the 2024-25 adopted budget has **349 FTE** in L&M functions (227 without 2190;
  General Fund only 301 and 220), against 406 (242) from dollars and ERS's 372. PPS's salary dollars per budgeted
  L&M FTE are $116,400, higher than the $99,900 assumed from its 2026-27 rates, most of the gap being in 2190 (122
  budgeted FTE against 164 estimated). In the 2026-27 book, PPS budgets 332 L&M FTE for 2025-26 (adopted) and 251
  for 2026-27 (proposed).
- **PPS against the others, budgeted FTE in L&M functions.** Compared on the General Fund, which 15 of the 16 books
  give (Corvallis's gives all funds only), and on all funds for the six whose books cover every fund. 2024-25 adopted,
  except Hillsboro and North Clackamas (2025-26 adopted) and Medford's General Fund (2025-26 proposed). Without 2190
  in brackets.

  | District | General Fund per 1,000 students | Students per L&M FTE | Per school | All funds per 1,000 | Per school |
  |---|---|---|---|---|---|
  | **PPS** | **7.4** (5.4) | **135** (185) | **3.8** (2.8) | **8.6** (5.6) | **4.4** (2.9) |
  | Redmond | 5.4 (2.9) | 186 | 2.7 | | |
  | Reynolds | 5.0 (4.6) | 198 | 2.8 | 6.0 (4.6) | 3.4 |
  | North Clackamas | 4.6 (3.9) | 219 | 2.6 | | |
  | Oregon City | 4.2 (4.2) | 237 | 2.6 | | |
  | Medford | 3.9 (3.6) | 257 | 2.4 | 4.2 (3.6) | 2.5 |
  | Springfield | 3.3 (2.7) | 299 | 1.5 | | |
  | Greater Albany | 3.3 (2.4) | 302 | 1.5 | | |
  | Beaverton | 3.3 (2.2) | 303 | 2.3 | 3.7 (2.5) | 2.6 |
  | Lake Oswego | 3.3 (2.6) | 305 | 2.0 | | |
  | Tigard-Tualatin | 3.2 (2.9) | 317 | 2.2 | | |
  | Bend-La Pine | 3.1 (2.3) | 324 | 1.6 | 3.6 (2.8) | 1.8 |
  | West Linn-Wilsonville | 2.7 (2.1) | 364 | 1.5 | | |
  | Salem-Keizer | 2.7 (2.4) | 370 | 1.7 | | |
  | Hillsboro | 2.6 (2.6) | 383 | 1.4 | | |
  | Corvallis | | | | 4.4 (3.4) | 2.1 |

  PPS is the highest on every measure in both views, with and without 2190. On the General Fund, PPS's 7.4 per 1,000
  is 2.2 times Beaverton's 3.3 and 2.7 times Salem-Keizer's 2.7, the two districts closest to its size. Function-coded
  L&M is narrower than ERS's L&M, so these are lower than ERS's figures (Portland 7.8 per 1,000 for 2026, peer median
  7.4) and are for ranking Oregon districts against each other, not against ERS's peers.
- **Not read:** David Douglas (one sideways page per General Fund function, not parsed yet), Gresham-Barlow (2026-27
  proposed; FTE only for broad function groups), McMinnville (FTE by position type only), Eugene (FTE by employee
  group only), Forest Grove (no book found).

## Not yet here

- Staffing fetchers for the other states in `docs/state-staff-sources.md`.
- Self-contained special education settings (slide 5).
