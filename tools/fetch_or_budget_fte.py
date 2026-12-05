"""Oregon: staff FTE by function from district budget books (Local Budget Law documents).

Oregon publishes no statewide staff file with salaries or central-office positions (ODE's Staff Position collection
is behind a district login). But Oregon budget books are laid out by the same PBAM function codes ODE's spending file
uses, and many show budgeted FTE beside each function. Counting FTE in the functions the crosswalk calls L&M
(data/ers/function_crosswalk_OR.csv) gives an L&M FTE count to set against analysis/dollars_to_fte.py's estimate,
the check Washington's S-275 gives there.

Each document in DOCS names its file in data/raw/or_budgets/<slug>/ (downloaded by hand or by the fetch step below
when it has a URL), the pages to read (a regex for the table's title) and which FTE columns to keep. The table is
read from word positions (pymupdf): each "FTE" header word marks a column; its year and version (actual, adopted,
proposed, approved) come from the header words above and below it. A row is a line that starts with a function code;
a code whose numbers wrapped to the next line takes that line's numbers.

Output: data/derived/or_budget_fte.csv, one row per district x document x column x function:
    slug, district, leaid, document, page, scope (all funds, or general fund where the book's other funds aren't
    read), fund, fiscal_year (spring year, 2026 = 2025-26), version,
    function_code, function_name, fte, ers_category

    python -I tools/fetch_or_budget_fte.py [--fetch] [--only slug,...]
"""
import argparse, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
import pymupdf
from common import RAW, DERIVED, get

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = os.path.join(RAW, 'or_budgets')

# slug: (district, leaid). Documents per slug in DOCS.
DISTRICTS = {
    'pps': ('Portland SD 1J', '4110040'),
    'beaverton': ('Beaverton SD 48J', '4101920'),
    'medford': ('Medford SD 549C', '4108040'),
    'corvallis': ('Corvallis SD 509J', '4103480'),
    'redmond': ('Redmond SD 2J', '4110350'),
    'reynolds': ('Reynolds SD 7', '4110520'),
    'salem_keizer': ('Salem-Keizer SD 24J', '4110820'),
    'hillsboro': ('Hillsboro SD 1J', '4100023'),
    'bend_lapine': ('Bend-LaPine Administrative SD 1', '4101980'),
    'north_clackamas': ('North Clackamas SD 12', '4108830'),
    'tigard_tualatin': ('Tigard-Tualatin SD 23J', '4112240'),
    'springfield': ('Springfield SD 19', '4111670'),
    'greater_albany': ('Greater Albany Public SD 8J', '4101120'),
    'lake_oswego': ('Lake Oswego SD 7J', '4107230'),
    'west_linn_wilsonville': ('West Linn-Wilsonville SD 3J', '4113170'),
    'oregon_city': ('Oregon City SD 62', '4109330'),
}

# Each document: slug, file, url (None: copied by hand; see docs/finance-sources.md), title: a regex for the line that
# heads each table (one per fund, or one for all funds), fund: a regex whose group 1 names the fund in that title,
# cont: a regex marking a page that continues the table above (default 'Description by Function'), versions: the
# version to record for each fiscal year's FTE column where the header's own label misleads. cols: 'fte' (default:
# a column for each "FTE" header word), 'years' (every year in the header is an FTE column: tables of FTE only; columns
# with the same year and version, e.g. one per employee group, are added up) or an explicit list of
# (x center, version, fiscal year). Block books (mode 'blocks', read_blocks) take cols, or fte_cols: (k, version,
# year) for the k-th "FTE" header word on each page, since pages of one book can sit at different offsets.
# scope: 'all funds' (default) or 'general fund' (a book or table that covers only the General Fund). gf_end (block and
# total-row books): a regex for the line that ends the General Fund's section; rows before it get fund 'General Fund',
# rows after it 'other funds', so analysis/dollars_to_fte.py can compare every district on the General Fund.
DOCS = [
    # PPS: the proposed books print the prior year's adopted FTE and the proposed year's FTE (under "Adopted Budget",
    # empty until adoption). 2026-27 has an all-funds table; 2025-26 one table per fund. (The 2023-24 book's grant fund
    # tables have no title line, so it is left out.) Both are attachments to PPS board meetings on BoardBook (org 915):
    # the 2026-27 Volume 1 from the May 13, 2026 budget work session, the 2025-26 Volume 1 with technical amendments
    # from the May 19, 2025 Budget Committee approval.
    # PPS posted no 2026-27 adopted book. The board adopted the budget unchanged from the proposed and approved budget
    # on June 23, 2026 (Resolution 7326; the CFO's 2026-27 Adopted Budget Memo: "The Adopted Budget is unchanged from
    # the Proposed and Approved Budget; all funds have the same resources and requirements", BoardBook file 3991127).
    # Of the four amendments that night, the travel freeze (7339) and AI pause (7341) passed and change no positions;
    # the internal auditor (7340) and Engelsman's $13.12M for school staff (7342) failed (minutes, file 3998082). So
    # the proposed book's 2026-27 FTE are the adopted FTE.
    # Source: PPS's Annual Budgets page (pps.net/departments/budget-grant-accounting/annual-budgets) links Volumes 1
    # and 2 on its file host (resources.finalsite.net/.../ppsnet/); the same Volume 1 (288 pages, modified April 16,
    # 2026) is attached to the May 13, 2026 work session on BoardBook (file 3997236, org 915).
    dict(slug='pps', file='proposed_2026_27_vol1.pdf', title=r'Requirements by Function - All Funds',
         url='https://resources.finalsite.net/images/v1777476167/ppsnet/cjslvvkzotwvwencttvx/2026-27ProposedBudget-Volume1.pdf',
         fund=r'- (All Funds)', versions={2026: 'adopted', 2027: 'adopted'}),
    # its General Fund table (2025-26 adopted, 2026-27 adopted as above)
    dict(slug='pps', file='proposed_2026_27_vol1.pdf', title=r'Requirements by Function - 100 - General Funds',
         url='https://resources.finalsite.net/images/v1777476167/ppsnet/cjslvvkzotwvwencttvx/2026-27ProposedBudget-Volume1.pdf', scope='general fund',
         fund=r'- (100 - General Funds)', versions={2026: 'adopted', 2027: 'adopted'}),
    dict(slug='pps', file='proposed_2025_26_vol1_amended.pdf',
         url='https://meetings.boardbook.org/Documents/DownloadPDF/3991017?org=915',
         title=r'Requirements by Function - \d{3} - .*\(in thousands\)', fund=r'- (\d{3} - [^(]*)',
         versions={2025: 'adopted', 2026: 'proposed'}),
    # Beaverton: 2025-26 proposed budget (Budget Committee packet of May 13, 2025, BoardBook; the district site answers
    # scripts with 403). All-funds positions by function x employee group (licensed, classified, confidential support,
    # confidential managers, administrators), 2024-25 budget and 2025-26 proposed.
    dict(slug='beaverton', file='proposed_2025_26.pdf', url='https://meetings.boardbook.org/Documents/DownloadPDF/7699967?org=1443',
         title=r'ALL FUNDS BUDGETED POSITIONS', fund=r'(ALL FUNDS)', cols='years', cont=None,
         versions={2025: 'adopted', 2026: 'proposed'}),
    dict(slug='beaverton', file='proposed_2025_26.pdf', url='https://meetings.boardbook.org/Documents/DownloadPDF/7699967?org=1443',
         title=r'GENERAL FUND BUDGETED POSITIONS', fund=r'(GENERAL FUND)', cols='years', cont=None,
         scope='general fund', versions={2025: 'adopted', 2026: 'proposed'}),
    # Medford: 2025-26 proposed budget (Budget Committee packet of April 17, 2025, BoardBook). All funds, staffing by
    # (sub)function FY2015-16 to FY2025-26. The year labels sit left of their columns, so the columns are given.
    dict(slug='medford', file='proposed_2025_26.pdf', url='https://meetings.boardbook.org/Documents/DownloadPDF/8428745?org=1545',
         title=r'All District Funds Staffing by Function Through the Years', fund=r'(All District Funds)', cont=None,
         cols=[(226, 'proposed', 2026), (281, 'amended', 2025), (316, 'budget', 2024), (348, 'budget', 2023),
               (379, 'budget', 2022), (410, 'budget', 2021)]),
    # Medford's staffing by fund: the General Fund column, 2025-26 proposed only.
    dict(slug='medford', file='proposed_2025_26.pdf', url='https://meetings.boardbook.org/Documents/DownloadPDF/8428745?org=1545',
         title=r'All District Funds Staffing By Fund', fund_label='General Fund', cont=None, scope='general fund',
         cols=[(259, 'proposed', 2026)]),
    # Corvallis: 2025-26 adopted budget (Google Drive link on csd509j.net). All-funds FTE by function, 2021-22 to
    # 2023-24 actual, 2024-25 budget, 2025-26 (labelled proposed in the adopted book).
    dict(slug='corvallis', file='adopted_2025_26.pdf',
         url='https://drive.google.com/uc?export=download&id=1YRPhbmcSiGuqa5ud4Yg2xGkRkWqUH7l2',
         title=r'ALLOCATIONS \(FTE\) BY FUNCTION', fund=r'(BY FUNCTION)', cols='years', cont=None,
         versions={2025: 'adopted'}),
    # Redmond: 2025-26 adopted budget. Requirements by function x object for each fund (General Fund, then each grant
    # fund), FTE on the salaries line: 2024-25 adopted and 2025-26 adopted. Only the General Fund's pages are read (the
    # grant funds' pages carry no title line that tells them from their resources pages).
    dict(slug='redmond', file='adopted_2025_26.pdf',
         url='https://files.smartsites.parentsquare.com/10836/2025-26-adopted-budget-document-june-25-2025.pdf',
         title=r'Requirements By Function Actual', fund=r'^(.*?) Requirements By Function', cont=None, scope='general fund',
         cols=[(540, 'adopted', 2025), (801, 'adopted', 2026)]),
    # Reynolds: 2025-26 adopted budget: one detail block per function in the General Fund and each grant fund, its FTE
    # on the "<code> TOTAL FUNCTION" line (2024-25 adopted, 2025-26 proposed, approved, adopted). The sum, 1,228.3 FTE
    # for 2025-26, is the book's own total for the General Fund and grant funds. The General Fund's blocks end at its
    # "FUND 100 TOTAL" page.
    dict(slug='reynolds', file='adopted_2025_26.pdf', url='https://files.smartsites.parentsquare.com/11971/2025-26_adopted_budget.pdf',
         rowpat=r'\b(\d{4}) TOTAL FUNCTION', fund_label='General Fund and grant funds', gf_end=r'FUND 100 TOTAL',
         cols=[(202, 'adopted', 2025), (576, 'adopted', 2026)]),
    # Salem-Keizer: 2025-26 adopted budget (on the district's file host, resources.finalsite.net; its own site answers
    # scripts with 403). General Fund requirements detail, function x object, FTE on the salary lines: 2024-25 adopted
    # and 2025-26 adopted.
    dict(slug='salem_keizer', file='adopted_2025_26.pdf', mode='blocks', scope='general fund', fund_label='General Fund',
         url='https://resources.finalsite.net/images/v1750118168/salkeizk12orus/itfwktxplnivaetg5bus/2025-26-adopted-budget.pdf',
         title=r'Requirements Detail . General Fund', tol=12,
         fte_cols=[(0, 'adopted', 2025), (1, 'adopted', 2026)]),
    # The books below were found by a search of other hosts (December 4, 2026): the districts' own sites answer
    # scripts with 403, but most keep their PDFs on resources.finalsite.net, linked from archived copies of their
    # budget pages; Bend-La Pine's and Oregon City's from the Wayback Machine's copies of the files.
    # Hillsboro: 2025-26 adopted; General Fund expenditures by function (account 100.<function>.0000), FTE for
    # 2025-26 only.
    dict(slug='hillsboro', file='adopted_2025_26.pdf', scope='general fund', fund_label='General Fund',
         url='https://resources.finalsite.net/images/v1751064106/hsdk12orus/mn2eytukwrpldma25gim/HSD2025-26AdoptedBudget.pdf',
         rowpat=r'^100\.(\d{4})\.', pages=(74, 76), cols=[(583, 'adopted', 2026)]),
    # Bend-La Pine: 2025-26 adopted; "Staffing by Full-time Equivalencies (FTE)": every fund, function x staff object,
    # FY2023-FY2025 actual, FY2025 and FY2026 adopted.
    dict(slug='bend_lapine', file='adopted_2025_26.pdf', mode='blocks', fund_label='all funds',
         url='https://web.archive.org/web/20251123121533id_/https://www.bend.k12.or.us/application/files/1517/5216/2427/Adopted_Budget_7-8_Web_Version-Secured.pdf',
         pages=(145, 152), gf_end=r'General Fund Operations FTE Total',
         codepat=r'^([1-5]\d{3}) -', objpat=r'^01\d\d$', tol=8,
         cols=[(390, 'actual', 2023), (476, 'actual', 2024), (561, 'adopted', 2025), (649, 'actual', 2025),
               (733, 'adopted', 2026)]),
    # North Clackamas: 2025-26 adopted; General Fund expenditures by program, one block per function with its FTE on
    # the "Total Major Function" line, 2025-26 only.
    dict(slug='north_clackamas', file='adopted_2025_26.pdf', mode='blocks', scope='general fund', fund_label='General Fund',
         url='https://resources.finalsite.net/images/v1751918141/nclackk12orus/o0rxlet8ewir6pevf0fy/AdoptedBudget2526.pdf',
         pages=(30, 53), codepat=r'^([1-5]\d{3}) -', totalpat=r'Total Major Function', cols=[(562, 'adopted', 2026)]),
    # Tigard-Tualatin: 2025-26 adopted (Google Drive link from the district's budget page); General Fund requirements
    # report, function x object, FTE for 2024-25 adopted, 2025-26 proposed and adopted.
    dict(slug='tigard_tualatin', file='adopted_2025_26.pdf', mode='blocks', scope='general fund', fund_label='General Fund',
         url='https://drive.google.com/uc?export=download&id=15DQgxZGYpnp6xcZwhXA-cmptDskpiJQG',
         pages=(165, 186), codepat=r'^([1-5]\d{3}) -', tol=12,
         fte_cols=[(0, 'adopted', 2025), (1, 'proposed', 2026), (2, 'adopted', 2026)]),
    # Springfield: 2025-26 adopted; General Fund function detail with FTE for 2024-25 (adopted) and 2025-26 (beside
    # the proposed column).
    dict(slug='springfield', file='adopted_2025_26.pdf', scope='general fund', title=r'GENERAL FUND FUNCTION DETAIL',
         fund=r'(GENERAL FUND)', cont=None, versions={2025: 'adopted', 2026: 'proposed'},
         url='https://resources.finalsite.net/images/v1756238765/springfieldk12orus/o9fe3mowa8fdhj8eehqh/2025-26_SPS_Adopted_Budget.pdf'),
    # Greater Albany: 2025-26 adopted; General Fund expenditures by function, FTE for 2024-25 adopted and 2025-26
    # proposed.
    dict(slug='greater_albany', file='adopted_2025_26.pdf', scope='general fund', fund_label='General Fund',
         url='https://resources.finalsite.net/images/v1752588706/albanyk12orus/wgjf2z7tri1ijdobqs3i/20252026AdoptedBudget.pdf',
         rowpat=r'\b(\d{4}) - ', pages=(31, 32), tol=8, cols=[(216, 'adopted', 2025), (457, 'proposed', 2026)]),
    # Lake Oswego: 2025-26 adopted; General Fund salary range summary, function x salary object (0111-0114), FTE for
    # 2024-25 adopted and 2025-26 adopted.
    dict(slug='lake_oswego', file='adopted_2025_26.pdf', mode='blocks', scope='general fund', fund_label='General Fund',
         url='https://resources.finalsite.net/images/v1752187769/losdschoolsorg/maeg3eugqxuazbkbyy9h/LOSD_Adopted_Budget_2025-26-FINAL.pdf',
         pages=(95, 97), codepat=r'^([1-5]\d{3}) -', objpat=r'^01\d\d$', tol=12,
         fte_cols=[(0, 'adopted', 2025), (1, 'adopted', 2026)]),
    # West Linn-Wilsonville: 2025-26 adopted; General Fund requirements by function/object, FTE for 2024-25 adopted
    # and 2025-26 adopted.
    dict(slug='west_linn_wilsonville', file='adopted_2025_26.pdf', mode='blocks', scope='general fund', fund_label='General Fund',
         url='https://resources.finalsite.net/images/v1757086369/wlwvk12orus/dmn6qvt8ywte4ble8rm8/25-26adoptedbudgetforwebsiteupload.pdf',
         pages=(55, 111), codepat=r'^([1-5]\d{3}) -', tol=12,
         fte_cols=[(0, 'adopted', 2025), (3, 'adopted', 2026)]),
    # Oregon City: 2024-25 adopted (Wayback copy); General Fund function x object, FTE for 2023-24 budget and 2024-25
    # adopted.
    dict(slug='oregon_city', file='adopted_2024_25.pdf', mode='blocks', scope='general fund', fund_label='General Fund',
         url='https://web.archive.org/web/20250119092805id_/https://static1.squarespace.com/static/636a8cb9f3c6cd7cfd885197/t/666a31e9e23e2617b7e00b82/1718235644102/OCSD+Adopted+Budget+24-25+WEB.pdf',
         pages=(58, 83), codepat=r'^([1-5]\d{3}) -', objpat=r'^01\d\d$', tol=12,
         fte_cols=[(0, 'adopted', 2024), (3, 'adopted', 2025)]),

    # ---------- 2025-26 and 2026-27 books (found December 4, 2026) ----------
    # Each 2026-27 adopted book also prints the 2025-26 adopted (or budget) FTE beside its own year. Layouts are last
    # year's unless noted; page ranges moved.
    dict(slug='oregon_city', file='adopted_2025_26.pdf', mode='blocks', scope='general fund', fund_label='General Fund',
         url='https://files-backend.assets.thrillshare.com/documents/asset/uploaded_file/5647/Ocsd/e858ff52-72ba-4dd3-9240-07f3457817d7/Adopted_Budget_25-26.pdf',
         pages=(66, 91), codepat=r'^([1-5]\d{3}) -', objpat=r'^01\d\d$', tol=12,
         fte_cols=[(0, 'adopted', 2025), (3, 'adopted', 2026)]),
    dict(slug='oregon_city', file='adopted_2026_27.pdf', mode='blocks', scope='general fund', fund_label='General Fund',
         url='https://files-backend.assets.thrillshare.com/documents/asset/uploaded_file/5647/Ocsd/f34f55ad-ede0-4e18-941b-6848f4d509e1/OCSD62-Adopted-Budget-26-27.pdf',
         pages=(66, 90), codepat=r'^([1-5]\d{3}) -', objpat=r'^01\d\d$', tol=12,
         fte_cols=[(0, 'adopted', 2026), (3, 'adopted', 2027)]),
    # Beaverton 2026-27 adopted (resources.finalsite.net): the 2025-26 column carries no version label; in an adopted
    # book it is the 2025-26 adopted budget, which also gives Beaverton's 2025-26 adopted figures.
    dict(slug='beaverton', file='adopted_2026_27.pdf',
         url='https://resources.finalsite.net/images/v1782755277/beavertonk12orus/ewgxupdypjjmfy4qaqlr/2026-27AdoptedBudgetDocumentwithlinksandbookmarks.pdf',
         title=r'ALL FUNDS BUDGETED POSITIONS', fund=r'(ALL FUNDS)', cols='years', cont=None,
         versions={2026: 'adopted', 2027: 'adopted'}),
    dict(slug='beaverton', file='adopted_2026_27.pdf',
         url='https://resources.finalsite.net/images/v1782755277/beavertonk12orus/ewgxupdypjjmfy4qaqlr/2026-27AdoptedBudgetDocumentwithlinksandbookmarks.pdf',
         title=r'GENERAL FUND BUDGETED POSITIONS', fund=r'(GENERAL FUND)', cols='years', cont=None, scope='general fund',
         versions={2026: 'adopted', 2027: 'adopted'}),
    # Corvallis 2026-27 adopted: 2025-26 budget, 2026-27 labelled proposed in the adopted book (as last year)
    dict(slug='corvallis', file='adopted_2026_27.pdf',
         url='https://drive.google.com/uc?export=download&id=1uyvFmvZF3oAG8WwhuwBX5V6jEigskNxt',
         title=r'ALLOCATIONS \(FTE\) BY FUNCTION', fund=r'(BY FUNCTION)', cols='years', cont=None,
         versions={2026: 'adopted'}),
    # Greater Albany 2026-27 adopted: 2025-26 adopted FTE and 2026-27 proposed FTE (no adopted FTE column)
    dict(slug='greater_albany', file='adopted_2026_27.pdf', scope='general fund', fund_label='General Fund',
         url='https://resources.finalsite.net/images/v1783975603/albanyk12orus/lvtgmu3pjwurz65ib0n5/2026-2027AdoptedBudget.pdf',
         rowpat=r'\b(\d{4}) - ', pages=(32, 33), tol=8, cols=[(216, 'adopted', 2026), (457, 'proposed', 2027)]),
    dict(slug='hillsboro', file='adopted_2026_27.pdf', scope='general fund', fund_label='General Fund',
         url='https://resources.finalsite.net/images/v1782771505/hsdk12orus/ktqghqgrhim2e1lse1pk/HillsboroSchoolDistrict2026-27AdoptedBudget.pdf',
         rowpat=r'^100\.(\d{4})\.', pages=(75, 77), cols=[(583, 'adopted', 2027)]),
    dict(slug='north_clackamas', file='adopted_2026_27.pdf', mode='blocks', scope='general fund', fund_label='General Fund',
         url='https://resources.finalsite.net/images/v1786645048/nclackk12orus/too7hkp2g6wfr5lpyg3b/AdoptedBudgetDocument2026-27.pdf',
         pages=(31, 53), codepat=r'^([1-5]\d{3}) -', totalpat=r'Total Major Function', tol=8, cols=[(466, 'adopted', 2027)]),
    dict(slug='redmond', file='adopted_2026_27.pdf',
         url='https://files.smartsites.parentsquare.com/10836/2026-27_adopted_budget_document_-_final.pdf',
         title=r'Requirements By Function Actual', fund=r'^(.*?) Requirements By Function', cont=None, scope='general fund',
         cols=[(362, 'adopted', 2026), (537, 'adopted', 2027)]),
    # Reynolds 2026-27 adopted: new layout, function x major object, one block per function in Fund 100 (General
    # Fund) and Fund 200 (all special revenue combined); FTE on "<code> TOTAL FUNCTION" lines.
    dict(slug='reynolds', file='adopted_2026_27.pdf', url='https://files.smartsites.parentsquare.com/11971/2026-2027_adopted_budget.pdf',
         rowpat=r'^(\d{4}) TOTAL FUNCTION', pages=(17, 40), fund_label='General Fund and special revenue (Fund 200)',
         gf_end=r'FUND 200 REQUIREMENTS', tol=8, cols=[(312, 'adopted', 2026), (546, 'adopted', 2027)]),
    dict(slug='salem_keizer', file='adopted_2026_27.pdf', mode='blocks', scope='general fund', fund_label='General Fund',
         url='https://resources.finalsite.net/images/v1781799016/salkeizk12orus/sakk8jlcvyhry6oumvpg/2026-27-adopted-budget-book.pdf',
         title=r'Requirements Detail . General Fund', tol=12,
         fte_cols=[(0, 'adopted', 2026), (1, 'adopted', 2027)]),
    dict(slug='springfield', file='adopted_2026_27.pdf', scope='general fund', title=r'GENERAL FUND FUNCTION DETAIL',
         fund=r'(GENERAL FUND)', cont=None, versions={2026: 'adopted', 2027: 'proposed'},
         url='https://resources.finalsite.net/images/v1781731959/springfieldk12orus/rldsx5kma63ysgbzsuvl/2026-27_SPS_Adopted_Budget.pdf'),
    dict(slug='tigard_tualatin', file='adopted_2026_27.pdf', mode='blocks', scope='general fund', fund_label='General Fund',
         url='https://drive.google.com/uc?export=download&id=1xEyZUepecev__jwp_zy6YqCZoATK35h8',
         pages=(158, 185), codepat=r'^([1-5]\d{3}) -', tol=12,
         fte_cols=[(0, 'adopted', 2026), (1, 'proposed', 2027), (2, 'adopted', 2027)]),
    dict(slug='west_linn_wilsonville', file='adopted_2026_27.pdf', mode='blocks', scope='general fund', fund_label='General Fund',
         url='https://resources.finalsite.net/images/v1783465372/wlwvk12orus/zk1u9mapcoszhqkz3rnd/AdoptedBudgetPDF2026-27forWebsiteUpload_1.pdf',
         pages=(44, 99), codepat=r'^([1-5]\d{3}) -', tol=12,
         fte_cols=[(0, 'adopted', 2026), (3, 'adopted', 2027)]),
    # Medford 2026-27 approved budget (June 18, 2026 adoption meeting on BoardBook; no adopted book posted, and the
    # adoption resolution's all-funds total equals the approved total). 10 year columns now.
    dict(slug='medford', file='approved_2026_27.pdf', url='https://meetings.boardbook.org/Documents/DownloadPDF/8422187?org=1545',
         title=r'All District Funds Staffing by Function Through the Years', fund=r'(All District Funds)', cont=None,
         cols=[(245, 'approved', 2027), (288, 'amended', 2026), (320, 'budget', 2025)]),
    dict(slug='medford', file='approved_2026_27.pdf', url='https://meetings.boardbook.org/Documents/DownloadPDF/8422187?org=1545',
         title=r'All District Funds Staffing By Fund', fund_label='General Fund', cont=None, scope='general fund',
         cols=[(259, 'approved', 2027)]),
]

YEAR = re.compile(r'^(?:FY\s*)?(\d{4}|\d{2})[-\u2010\u2013](\d{2,4})$')
CODE = re.compile(r'^(\d{4})(?:/\d{4})?$')
NUM = re.compile(r'^\(?-?[\d,]*\.?\d+\)?$')
DASH = ('-', '‐', '‑', '‒', '–', '—')
VERSIONS = ('actual', 'adopted', 'proposed', 'approved', 'budget', 'estimated', 'revised', 'amended')


def num(s):
    s = s.replace(',', '')
    neg = s.startswith('(') and s.endswith(')')
    v = float(s.strip('()'))
    return -v if neg else v


def lines_of(page, tol=2.5):
    """Words grouped into lines by their baseline, each sorted left to right. On a rotated page (a landscape table set
    on a portrait page) the word boxes are turned to the page as displayed."""
    words = page.get_text('words')
    if page.rotation:
        m = page.rotation_matrix
        words = [tuple(pymupdf.Rect(w[:4]) * m) + tuple(w[4:]) for w in words]
    out = []
    for w in sorted(words, key=lambda w: (w[3], w[0])):
        if out and abs(out[-1][0] - w[3]) <= tol:
            out[-1][1].append(w)
        else:
            out.append([w[3], [w]])
    return [(y, sorted(ws, key=lambda w: w[0])) for y, ws in out]


def xc(w):
    return (w[0] + w[2]) / 2


def spring(m):
    y = int(m.group(1))
    return (y + 2000 if y < 100 else y) + 1


def year_columns(lines, top, bottom):
    """Every year in the header is a column; its version is the version word nearest below or above it."""
    head = [(y, ws) for y, ws in lines if top <= y <= bottom]
    cols = []
    for y, ws in head:
        if sum(bool(YEAR.match(w[4])) for w in ws) < 2:
            continue   # a title line such as "FOR THE 2025-26 PROPOSED BUDGET"
        for w in ws:
            m = YEAR.match(w[4])
            if not m:
                continue
            x, ver = xc(w), None
            for y2, ws2 in head:
                for w2 in ws2:
                    if w2[4].lower() in VERSIONS and abs(xc(w2) - x) < 15 and abs(y2 - y) < 20:
                        ver = w2[4].lower()
            cols.append((x, ver, spring(m)))
    return cols


def fte_columns(lines, top, bottom):
    """FTE header columns between y top and bottom: list of (x, version, fiscal_year)."""
    head = [(y, ws) for y, ws in lines if top <= y <= bottom]
    cols = []
    for y, ws in head:
        for w in ws:
            if w[4].upper() != 'FTE':
                continue
            x, year, ver = xc(w), None, None
            best = 99
            for y2, ws2 in head:
                for w2 in ws2:
                    m = YEAR.match(w2[4])
                    if m and abs(xc(w2) - x) < best and abs(xc(w2) - x) < 25:
                        best, year = abs(xc(w2) - x), spring(m)
                    if w2[4].lower() in VERSIONS and abs(xc(w2) - x) < 40 and y2 <= y:
                        if ver is None or abs(xc(w2) - x) < ver[0]:
                            ver = (abs(xc(w2) - x), w2[4].lower())
            cols.append((x, ver[1] if ver else None, year))
    return cols


def read_table(page, top=0, mode='fte'):
    lines = lines_of(page)
    first_code = next((y for y, ws in lines if y > top and CODE.match(ws[0][4])), None)
    if first_code is None:
        return []
    cols = (mode if isinstance(mode, list) else year_columns(lines, top, first_code - 1) if mode == 'years'
            else fte_columns(lines, top, first_code - 1))
    if not cols:
        return []
    rows, pending = [], None
    for y, ws in lines:
        if y < first_code - 1:
            continue
        lead = ws[0][4]
        is_code = bool(CODE.match(lead)) and ws[0][0] < 120
        vals = {}
        for w in ws:
            if NUM.match(w[4]) or w[4] in DASH:
                for i, (x, ver, yr) in enumerate(cols):
                    if abs(xc(w) - x) < 14:
                        vals[i] = 0.0 if w[4] in DASH else num(w[4])
        if any('total' in w[4].lower() for w in ws[:3]):
            pending = None   # a total line never belongs to the row above
            continue
        if is_code:
            name = ' '.join(w[4] for w in ws[1:] if not NUM.match(w[4]) and w[4] not in DASH and xc(w) < cols[0][0] - 60
                            ).strip(' -')
            rec = dict(code=CODE.match(lead).group(1), name=name, y=y, vals=vals)
            rows.append(rec)
            pending = rec if not vals else None
        elif pending is not None and vals and y - pending['y'] < 20:
            pending['vals'] = vals
            pending = None
        elif vals and rows and not rows[-1]['vals'].keys() >= vals.keys() and y - rows[-1]['y'] < 6:
            rows[-1]['vals'].update(vals)   # a value printed a hair below its row
        elif not vals and pending is not None and y - pending['y'] < 20:
            pending['name'] += ' ' + ' '.join(w[4] for w in ws)
    tot = {}   # (code, version, year) -> row; columns of the same year and version, and rows of the same code, add up
    for r in rows:
        if r['code'].endswith('000'):
            continue   # subtotal lines (1000 Instruction Total ...)
        for i, (x, ver, yr) in enumerate(cols):
            if i in r['vals']:
                k = (r['code'], ver, yr)
                if k not in tot:
                    tot[k] = dict(function_code=r['code'], function_name=r['name'].title(), version=ver,
                                  fiscal_year=yr, fte=0.0, y=r['y'])
                tot[k]['fte'] = round(tot[k]['fte'] + r['vals'][i], 4)
    return list(tot.values())


def read_total_rows(d, doc):
    """Books with one detail block per function: the FTE are on the block's total line (rowpat, group 1 the code),
    in the columns doc['cols'] gives. Pages: doc['pages'] (1-based, inclusive), else all. With gf_end, rows before the
    first line matching it are the General Fund's and rows after it the other funds' (fund 'General Fund' / 'other
    funds')."""
    out = {}
    lo, hi = doc.get('pages', (1, len(d)))
    tol = doc.get('tol', 10)
    gf = True
    for i in range(lo - 1, hi):
        page = d[i]
        for y, ws in lines_of(page):
            text = ' '.join(w[4] for w in ws)
            if doc.get('gf_end') and re.search(doc['gf_end'], text):
                gf = False
            m = re.search(doc['rowpat'], text)
            if not m:
                continue
            for x, ver, yr in doc['cols']:
                v = [w for w in ws if abs(xc(w) - x) < tol and (NUM.match(w[4]) or w[4] in DASH)]
                if v:
                    k = (m.group(1), ver, yr, gf)
                    out.setdefault(k, dict(page=i + 1, function_code=m.group(1), function_name='', version=ver,
                                           fiscal_year=yr, fte=0.0))
                    if doc.get('gf_end'):
                        out[k]['fund'] = 'General Fund' if gf else 'other funds'
                    out[k]['fte'] += 0.0 if v[0][4] in DASH else num(v[0][4])
    return list(out.values())


def read_blocks(d, doc):
    """Books with a function x object detail section: a heading line (codepat, group 1 the function code) opens each
    function's block, and the FTE sit on its object lines (objpat: salary objects such as '112 Regular Classified',
    found left of the first FTE column; the heading line may carry the first object too). With totalpat, the FTE are
    instead on the block's total line (e.g. 'Total Major Function'). Pages: those in doc['pages'] (1-based,
    inclusive) whose text matches doc['title'], if given. Other total lines are skipped."""
    codepat = re.compile(doc.get('codepat', r'^(\d{4}) ?[-–]'))
    objpat = re.compile(doc.get('objpat', r'^\d{3}$'))
    tol = doc.get('tol', 10)
    totalpat = doc.get('totalpat')
    cols = doc.get('cols')
    out, code, gf = {}, None, True
    lo, hi = doc.get('pages', (1, len(d)))
    for i in range(lo - 1, hi):
        page = d[i]
        if 'title' in doc and not re.search(doc['title'], page.get_text()):
            code = None
            continue
        lines = lines_of(page)
        if doc.get('fte_cols'):
            # columns found on each page: the k-th "FTE" header word, on the header line with the most of them
            # (pages of one book sit at different offsets and scales)
            heads = max(([w for w in ws if w[4] == 'FTE'] for _, ws in lines), key=len)
            if len(heads) > max(k for k, _, _ in doc['fte_cols']):
                xs = sorted(xc(w) for w in heads)
                cols = [(xs[k], ver, yr) for k, ver, yr in doc['fte_cols']]
            if cols is None:
                continue
        left = min(x for x, _, _ in cols) - 20
        for y, ws in lines:
            text = ' '.join(w[4] for w in ws)
            if doc.get('gf_end') and re.search(doc['gf_end'], text):
                gf, code = False, None
                continue
            m = codepat.search(text)
            if m:
                code = m.group(1)
            if code is None:
                continue
            is_total = bool(re.search(totalpat, text)) if totalpat else 'total' in text.lower()
            if is_total and not m:
                block, code = code, None   # a block's total closes it: summaries after the last block aren't its
            else:
                block = code
            if totalpat:
                if not re.search(totalpat, text):
                    continue
            elif is_total or not any(objpat.match(w[4]) for w in ws if xc(w) < left):
                continue
            code_here = block
            for x, ver, yr in cols:
                v = [w for w in ws if abs(xc(w) - x) < tol and (NUM.match(w[4]) or w[4] in DASH)]
                if v and v[0][4] not in DASH:
                    k = (code_here, ver, yr, gf)
                    out.setdefault(k, dict(page=i + 1, function_code=code_here, function_name='', version=ver,
                                           fiscal_year=yr, fte=0.0))
                    if doc.get('gf_end'):
                        out[k]['fund'] = 'General Fund' if gf else 'other funds'
                    out[k]['fte'] = round(out[k]['fte'] + num(v[0][4]), 4)
    return list(out.values())


def category(code, cat):
    """ERS category of a function code; a sub-function (2321, 2542) takes its function's (2320, 2540)."""
    for c in (code, code[:3] + '0'):
        if c in cat:
            return cat[c]
    near = sorted(c for c in cat if c[:3] == code[:3])
    return cat[near[0]] if near else ('school' if code[0] == '1' else '')


def fund_name(title, doc):
    m = re.search(doc.get('fund', r'(?!x)x'), title)
    return m.group(1).strip() if m else title


def fetch(doc):
    path = os.path.join(DIR, doc['slug'], doc['file'])
    if not os.path.exists(path) and doc.get('url'):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        get(doc['url'], path)
    return path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--fetch', action='store_true', help='download documents that have a URL and are missing')
    ap.add_argument('--only', default='', help='comma-separated slugs')
    a = ap.parse_args()
    only = set(filter(None, a.only.split(',')))
    X = pd.read_csv(os.path.join(ROOT, 'data', 'ers', 'function_crosswalk_OR.csv'), dtype=str)
    cat = dict(zip(X.function_code, X.ers_category))
    recs = []
    for doc in DOCS:
        if only and doc['slug'] not in only:
            continue
        path = fetch(doc) if a.fetch else os.path.join(DIR, doc['slug'], doc['file'])
        if not os.path.exists(path):
            print(f"missing {path}")
            continue
        d = pymupdf.open(path)
        n, fund = 0, None
        district, leaid = DISTRICTS[doc['slug']]
        if doc.get('rowpat') or doc.get('mode') == 'blocks':
            got = read_total_rows(d, doc) if doc.get('rowpat') else read_blocks(d, doc)
            for r in got:
                recs.append(dict(slug=doc['slug'], district=district, leaid=leaid, document=doc['file'],
                                 scope=doc.get('scope', 'all funds'), **{'fund': doc.get('fund_label', ''), **r},
                                 ers_category=category(r['function_code'], cat)))
            print(f"{doc['slug']:<20} {doc['file']:<40} {len(got)} values")
            continue
        for i, page in enumerate(d):
            text = page.get_text()
            titles = [(y, ' '.join(w[4] for w in ws)) for y, ws in lines_of(page)
                      if re.search(doc['title'], ' '.join(w[4] for w in ws))]
            if titles:
                spans = [(y, t) for y, t in titles]
            elif fund and doc.get('cont', r'Description by Function') and re.search(doc.get('cont', r'Description by Function'), text):
                spans = [(0, fund)]   # a table continued from the page before
            else:
                fund = None
                continue
            for k, (top, t) in enumerate(spans):
                bottom = spans[k + 1][0] if k + 1 < len(spans) else 1e9
                fund = t
                for r in read_table(page, top, doc.get('cols', 'fte')):
                    if r.pop('y') >= bottom:
                        continue
                    if doc.get('versions'):
                        r['version'] = doc['versions'].get(r['fiscal_year'], r['version'])
                    recs.append(dict(slug=doc['slug'], district=district, leaid=leaid, document=doc['file'],
                                     page=i + 1, scope=doc.get('scope', 'all funds'), fund=doc.get('fund_label') or fund_name(t, doc), **r,
                                     ers_category=category(r['function_code'], cat)))
                    n += 1
        print(f"{doc['slug']:<20} {doc['file']:<40} {n} values")
    R = pd.DataFrame(recs)
    if R.empty:
        sys.exit('nothing read')
    # one table per document: a title found on several pages (continued tables) keeps all of them
    R = R.drop_duplicates(['slug', 'document', 'fund', 'version', 'fiscal_year', 'function_code'], keep='first')
    R = R[R.fiscal_year.notna()]
    out = os.path.join(DERIVED, 'or_budget_fte.csv')
    if only and os.path.exists(out):
        old = pd.read_csv(out, dtype={'leaid': str, 'function_code': str})
        R = pd.concat([old[~old.slug.isin(only)], R])
    R = R[['slug', 'district', 'leaid', 'document', 'page', 'scope', 'fund', 'fiscal_year', 'version', 'function_code',
           'function_name', 'fte', 'ers_category']]
    R.to_csv(out, index=False, lineterminator='\n')
    print(f"wrote {out}: {len(R)} rows")
    S = (R.assign(lm=R.fte.where(R.ers_category == 'lm', 0), lm_ex2190=R.fte.where(
            (R.ers_category == 'lm') & (R.function_code != '2190'), 0))
         .groupby(['slug', 'document', 'fund', 'version', 'fiscal_year'])[['fte', 'lm', 'lm_ex2190']].sum().round(1))
    print(S.to_string())


if __name__ == '__main__':
    main()
