# Finance files that need a browser or a request

Finance sources that a script can't fetch. Same rules as `docs/state-staff-browser-recipe.md`: work in a new tab,
don't sign in, don't fill in personal details or data request forms on our behalf; stop and report instead.

## NERD$ (Edunomics Lab): ESSA per-pupil spending by school

- Page: https://edunomicslab.org/nerds/ (checked December 4, 2026). It says the dataset module is being updated and
  gives access only on request: "For access, reach out to the Edunomics Lab team at edunomics@georgetown.edu". There is
  no public download link on the page.
- The page's "Data Available by State & Documentation" button opens a Georgetown Box folder
  (https://georgetown.box.com/s/nyt1ckphiblaj4tyuoigtri8bn38kk85). It wasn't fetched by script (Box serves its
  folders through a browser app).
- Steps for a person (not an agent): open the Box folder in a browser and note whether it holds data files or only
  documentation. If it holds per-state data files without a sign-in, download the national or the OR, WA, OH, OK, CO,
  TX, MA, WI, MD, MI, KS and CA files and save them under `data/raw/school_finance/nerds/`. Otherwise, decide whether
  to email Edunomics Lab; an agent must not send that request.
- Result (December 4, 2026, downloaded by the user): the Box folder gives `NERD$ Documentation.zip` (saved in
  `data/raw/school_finance/nerds/`): the methodology PDF and one documentation PDF per state for FY2018-19 to
  FY2021-22. No data files. The data still needs the request by email, which is the user's decision.
- What it would add: ESSA per-pupil spending reported by each state on its own school report cards (FY2019 onward),
  including the states where SLFS has no salary detail (CA, KS, MD, PA, ...) and a central/unallocated per-pupil
  amount on each state's own definition.

## BLS OEWS special-request files (salaries fallback)

bls.gov answers scripts with 403. `tools/fetch_oews.py` gets annual means through the BLS API instead; these files add
employment and medians for every area and the state x industry estimates. Save them into `data/raw/oews/` and rerun
`python -I tools/fetch_oews.py`.

- Page: https://www.bls.gov/oes/tables.htm, section "Special requests" / "All data" for May 2025 (the latest; take May
  2024 too if the newer files aren't posted):
  - `oesm25ma.zip` (Metropolitan and nonmetropolitan area, all industries): https://www.bls.gov/oes/special-requests/oesm25ma.zip
  - `oesm25st.zip` (State, all industries): https://www.bls.gov/oes/special-requests/oesm25st.zip
  - `oesm25in4.zip` (National, 4-digit NAICS industries, includes 611100): https://www.bls.gov/oes/special-requests/oesm25in4.zip
- State x industry: https://www.bls.gov/oes/oessrcres.htm ("Research estimates by state and industry"; the old
  address oes-research-estimates.htm has moved),
  the latest year's file for NAICS sector 61 (or all sectors), e.g. `oes_research_2025_sec_61.xlsx`. Save it as
  downloaded (the tool reads `oes_research*.xlsx`).
- Done December 4, 2026 (browser agent): the three May 2025 zips and `oes_research_2025_sec_61.xlsx` are in
  `data/raw/oews/`; `fetch_oews.py` reads every `*_dl.xlsx` table in each zip (metro and balance-of-state areas,
  national 3- to 6-digit industries) and the research file.

## Michigan Bulletin 1014 (average teacher salary by district)

- Page: https://www.michigan.gov/mde/services/financial-management/state-aid/publications/bulletin-1014-michigan-public-schools-ranked-by-select-financial-information
- File: the "2024-25 Bulletin 1014 - Data" Excel export (the page's script-free HTML links only the PDFs, which give
  statewide groupings). It gives each district's average teacher salary only; Michigan publishes no central-office
  salaries.
- Not needed after all: `tools/fetch_state_finance_mi.py` already downloads the same file
  (`data/raw/state_finance/MI/25_Bulletin1014Export.xlsx`; the browser copy of December 4, 2026 was byte-identical).

## Ohio report card spending files (EFM by district and building, central office vs school)

- Why a browser: the report card site (https://reportcard.education.ohio.gov/download) is a script-built page whose
  download links point at the site's storage with an access string the page adds; a script fetching those files
  directly was refused (December 4, 2026), so they're saved by hand.
- Steps: open https://reportcard.education.ohio.gov/download in a new tab. Choose the year 2024-2025 and find the
  expenditure files by title (the category list names them); download "District Expenditures Per Pupil 2024-2025"
  (`2425_DISTRICT_SPEND_PER_PUPIL.xlsx`) and "Building Expenditures Per Pupil 2024-2025"
  (`2425_BUILDING_SPEND_PER_PUPIL.xlsx`); under 2025-2026, "Expenditure Rankings 2025-2026" (`FY26 Rankings.xlsx`).
  No sign-in or form is involved; if one appears, stop.
- Save them under `data/raw/state_finance/OH/` with the names above (spaces as `_`).
- Done December 4, 2026 (browser agent), saved in `data/raw/state_finance/OH/` as `2425_DISTRICT_SPEND_PER_PUPIL.xlsx`,
  `2425_BUILDING_SPEND_PER_PUPIL.xlsx` and `FY26_Rankings.xlsx`.
- What they hold (checked): not the Expenditure Flow Model's areas split by central office, as hoped. The district
  file gives total spending per equivalent pupil (federal, state and local); the building file gives each school's
  spending per pupil split into school-level spending and the school's share of district-level spending (the ESSA
  per-pupil report); the rankings give classroom (CRI) and non-classroom spending per pupil with weighted ADM. So
  the central share of spending can be read per district (district-level share / total, weighted by pupils), but
  not central administration apart from other central costs. `fetch_state_finance_oh.py` doesn't read them.

## Oregon district budget books (FTE by function)

- `tools/fetch_or_budget_fte.py` reads the FTE-by-function tables in district budget books saved under
  `data/raw/or_budgets/<district>/`. www.pps.net answers scripts with 403 (December 4, 2026), and its old
  `/cms/lib/OR01913224/...` budget links return 404. PPS's proposed budget books (Volume 1, 2025-26 and 2026-27) were
  taken from the local BoardBook archive of the Right Size Portland project (`archive/boardbook/pdf/`); they print
  the prior year's adopted FTE by function. PPS's own Annual Budgets page
  (https://www.pps.net/departments/budget-grant-accounting/annual-budgets) links its books on its file host,
  resources.finalsite.net/images/.../ppsnet/..., which answers scripts: the 2026-27 Volume 1 there is the same document
  as the BoardBook copy (288 pages, modified April 16, 2026), and Volume 2 (school reports, updated May 6, 2026) is
  byte-identical to one archived copy. PPS posted no 2026-27 adopted book: the budget was adopted unchanged from the
  proposed (June 23, 2026, Resolution 7326; Adopted Budget Memo).
- Other districts (December 4, 2026): almost every large district's own site answers scripts with 403 (Salem-Keizer,
  Beaverton, Hillsboro, Bend-La Pine, North Clackamas, Medford, Tigard-Tualatin, Gresham-Barlow, Greater Albany,
  West Linn-Wilsonville, Springfield, Lake Oswego, Oregon City, Forest Grove). Where the books came from instead (each
  URL is in the tool's `DOCS`; `--fetch` downloads a missing one):
  - resources.finalsite.net, the file host most districts use, answers scripts. The file addresses were read from the
    Wayback Machine's copies of the districts' budget pages (a `/fs/resource-manager/view/<uuid>` link there resolves
    to the finalsite address): Salem-Keizer, Hillsboro, North Clackamas, Springfield, Greater Albany, Lake Oswego,
    West Linn-Wilsonville.
  - files.smartsites.parentsquare.com: Reynolds, Redmond, Eugene (one of Eugene's files there answered 403).
  - BoardBook (meetings.boardbook.org) budget committee packets: Beaverton (org 1443), Medford (1545). The numeric
    attachment form `/Documents/DownloadPDF/<file id>?org=<org>` works; the long hexadecimal links search engines
    return give 400. Gresham-Barlow (3214) links its 2026-27 proposed book to Google Drive.
  - Google Drive (`uc?export=download&id=`): Corvallis, Tigard-Tualatin, Gresham-Barlow.
  - Wayback Machine copies of the PDF itself (`web.archive.org/web/<time>id_/<url>`): Bend-La Pine, Oregon City
    (2024-25; the 2025-26 book wasn't reachable).
  - Not found: Forest Grove. Oregon City's BoardDocs answers 403.

## Colorado: CDE Financial Transparency (school and district spending by program and object)

- Site: https://www.cde.state.co.us/schoolview/financialtransparency/homepage; a district's spending is at
  `.../financialtransparency/expenditures/<district code>` (Denver 0880, Boulder Valley 0480). On December 4, 2026
  www.cde.state.co.us refused or timed out every script connection (ed.cde.state.co.us, which serves the comparison
  workbooks `tools/fetch_state_finance_co.py` reads, answered). Not tried further.
- Steps for a person or a browser agent: open the expenditures page for Denver, then Boulder Valley. Choose fiscal
  year 2024-25. Look for an export or download control (Excel or CSV) on the expenditure views (by type, area and
  job; the site's methodology page is https://www.cde.state.co.us/cdefinance/ft_methodology). If a statewide or
  per-district export exists without signing in, save it under `data/raw/state_finance/CO/transparency/` with the
  district code and year in the name. Don't sign in or fill in forms.
- December 4, 2026, browser agent: www.cde.state.co.us didn't load in a browser either (the Denver expenditures page
  and the homepage stalled). Try again later.
- Later on December 4, 2026 the site answered scripts, intermittently (a second request minutes later failed to
  connect). What it serves:
  - Each district's expenditures page (`.../expenditures/<code>`, FY2024-25) has, as page text, dollars by CDE's
    areas (Learning Environment: Instructional, Activities & Athletics, Student Support, Staff Support, School
    Administration, District Administration; Operations: Food, Transportation, Operations & Maintenance, Other
    Support, Enterprise; Construction, Debt and Other) and salaries and benefits by job class (Administrators,
    Professional - Instructional, Professional - Other, Paraprofessionals, Office/Administrative Support, ...). Denver
    2024-25: District Administration $30.9M (2% of the Learning Environment), Administrators' salaries and benefits
    $161.6M. The figures include charter schools (Denver: 90,450 "students served"). No FTE anywhere.
  - "Download Data (Excel)" (`.../downloadreport/district/<code>`) returned HTTP 500 to a plain request, then the
    connection failed. Steps for a person: open Denver's (0880) and Boulder Valley's (0480) expenditures pages in a
    browser, click Download Data (Excel), and save under `data/raw/state_finance/CO/transparency/` with the district
    code and year in the name; check whether the workbook has FTE or program x object detail before building on it.
- What it would add: program x object for every support program (so 2500 business, 2800 central and 2900 other
  could be separated, and salaries counted for them) and spending by school, which the comparison workbooks don't
  give. Without it, Colorado's L&M can only be bracketed between general administration alone and general
  administration plus all of Other Support.
