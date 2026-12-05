"""One row per US school district: the measures ERS used to choose comparison districts (deck slide 5), staffing,
spending and salaries, and distance to ERS's partner map dots.

Inputs (run the tools first): CCD district directory (latest year, and the latest with English learner and special
education counts), CCD school directory for every school, Census school finance (latest two fiscal years),
data/derived/ers_partner_map.json.

Measures, built to match ERS's definitions as far as public data allow:
  enrollment          CCD district membership, which includes charter schools reported under the district
  enrollment_district_managed
                      students in the district's non-charter schools
  enrollment_k12_district_managed
                      the same less pre-K (CCD school counts): ERS's "district-managed" K-12 enrollment
  state_k12_district_managed
                      the state's own count for the latest year (2025-26 where published: ERS's year), from
                      data/derived/state_enrollment/<ST>.csv
  econ_dis            directly certified students / enrollment at schools reporting it (ERS's "% Econ Dis
                      (unadjusted)": Portland's 27% matches PPS's direct certification share); where a state reports
                      none to CCD, the reported FRL share (econ_dis_source says which)
  frl_reported        free/reduced-price lunch eligible / enrollment at schools reporting it
  frl_adjusted        ERS's rule: in districts where most students are at community eligibility (CEP) schools,
                      direct certification x 1.6, capped at 100%; otherwise the reported FRL share
  cep_share           share of students at CEP schools
  ell, swd            English learners and students with disabilities / enrollment (CCD, latest year published)
  avg_school_size     enrollment / regular schools (not charter, alternative, special education, vocational or
                      mostly virtual; ERS leaves alternative schools out of school-level measures)
  small_elem_share    regular primary schools under 350 students / regular primary schools
  staff_*             CCD staff FTE by category; lea_staff_share = district-office staff / all staff
  fin_*               Census finance per student and shares of current spending; central = general administration
                      + business, central and other support services

    python analysis/district_profiles.py
writes data/derived/district_profiles.csv
"""
import glob, json, math, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools'))
import pandas as pd
from common import RAW, DERIVED

def latest(pattern):
    fs = sorted(glob.glob(os.path.join(RAW, pattern)))
    return fs[-1] if fs else None

# ---------- districts ----------
dfile = max((f for f in glob.glob(os.path.join(RAW, 'ccd_districts_*.json'))), key=lambda f: int(f[-9:-5]))
YEAR = int(dfile[-9:-5])
D = pd.DataFrame(json.load(open(dfile, encoding='utf-8')))
D = D[D.agency_type.isin([1, 2, 3, 7]) & (D.enrollment.fillna(0) > 0)].copy()  # regular, component and charter-free agencies
keep = ['leaid', 'lea_name', 'state_location', 'city_location', 'latitude', 'longitude', 'agency_type', 'urban_centric_locale',
        'number_of_schools', 'enrollment', 'teachers_total_fte', 'instructional_aides_fte', 'coordinators_fte',
        'guidance_counselors_total_fte', 'librarian_specialists_fte', 'librarian_support_staff_fte', 'lea_administrators_fte',
        'lea_admin_support_staff_fte', 'school_administrators_fte', 'school_admin_support_staff_fte', 'support_staff_students_fte',
        'support_staff_other_fte', 'staff_total_fte', 'lea_staff_total_fte', 'school_staff_total_fte']
D = D[keep].rename(columns={c: 'staff_' + c.replace('_fte', '') for c in keep if c.endswith('_fte')})
D['ccd_year'] = YEAR
D['staff_per_100_students'] = 100 * D.staff_staff_total / D.enrollment
D['teachers_per_100_students'] = 100 * D.staff_teachers_total / D.enrollment
D['lea_staff_share'] = (D.staff_lea_administrators + D.staff_lea_admin_support_staff) / D.staff_staff_total

# English learners and special education: the latest earlier file that has them
for f in sorted(glob.glob(os.path.join(RAW, 'ccd_districts_*.json')), reverse=True):
    E = pd.DataFrame(json.load(open(f, encoding='utf-8')))
    if E.english_language_learners.notna().sum() > 5000:
        E = E[E.enrollment.fillna(0) > 0]
        E = pd.DataFrame({'leaid': E.leaid, 'ell': E.english_language_learners / E.enrollment, 'swd': E.spec_ed_students / E.enrollment,
                          'ell_swd_year': int(f[-9:-5])})
        D = D.merge(E, on='leaid', how='left')
        break

# ---------- schools ----------
sdir = max(glob.glob(os.path.join(RAW, 'ccd_schools_20??')), key=lambda d: len(os.listdir(d)))
S = pd.concat([pd.DataFrame(json.load(open(f, encoding='utf-8'))) for f in glob.glob(os.path.join(sdir, '*.json'))], ignore_index=True)
num = lambda s: pd.to_numeric(s, errors='coerce').where(lambda v: v >= 0)
for c in ('enrollment', 'free_or_reduced_price_lunch', 'direct_certification'):
    S[c] = num(S[c])
S['regular'] = (S.school_type == 1) & (S.charter != 1) & (~S.virtual.isin([1, 2])) & (S.enrollment > 0)
S['cep'] = S.lunch_program == 2  # Urban's code for community eligibility (CCD NSLPCEO)
g = S[S.enrollment > 0].groupby('leaid')
agg = pd.DataFrame({
    'schools_with_students': g.size(),
    'school_enrollment': g.enrollment.sum(),
    'cep_share': g.apply(lambda x: x.loc[x.cep, 'enrollment'].sum() / x.enrollment.sum()),
    'frl_reported': g.apply(lambda x: x.free_or_reduced_price_lunch.sum() / x.loc[x.free_or_reduced_price_lunch.notna(), 'enrollment'].sum()
                            if x.free_or_reduced_price_lunch.notna().any() else math.nan),
    'econ_dis': g.apply(lambda x: x.direct_certification.sum() / x.loc[x.direct_certification.notna(), 'enrollment'].sum()
                        if x.direct_certification.notna().any() else math.nan),
})
r = S[S.regular].groupby('leaid')
# ERS's "district-managed" enrollment: students in schools other than charters (PPS 2024-25: 40,589 against ERS's
# 40,511 for 2025-26; CCD's district membership, 43,357, also counts charters reported under the district)
agg['enrollment_district_managed'] = S[(S.charter != 1) & (S.enrollment > 0)].groupby('leaid').enrollment.sum()
agg['charter_enrollment'] = S[(S.charter == 1) & (S.enrollment > 0)].groupby('leaid').enrollment.sum()
pk_dir = max(glob.glob(os.path.join(RAW, 'ccd_prek_20??')), default=None)
if pk_dir:  # pre-K by school (CCD; some states, Oregon among them, report none)
    PK = pd.concat([pd.DataFrame(json.load(open(f, encoding='utf-8'))) for f in glob.glob(os.path.join(pk_dir, '*.json'))], ignore_index=True)
    PK = PK[['ncessch', 'enrollment']].rename(columns={'enrollment': 'prek'})
    PK['prek'] = num(PK.prek)
    S = S.merge(PK.groupby('ncessch', as_index=False).prek.sum(), on='ncessch', how='left')
    agg['prek_district_managed'] = S[(S.charter != 1) & (S.enrollment > 0)].groupby('leaid').prek.sum(min_count=1)
agg['regular_schools'] = r.size()
agg['avg_school_size'] = r.enrollment.mean()
agg['small_elem_share'] = S[S.regular & (S.school_level == 1)].groupby('leaid').enrollment.apply(lambda v: (v < 350).mean())
agg['regular_primary_schools'] = S[S.regular & (S.school_level == 1)].groupby('leaid').size()
agg['title1_school_share'] = g.apply(lambda x: (x.title_i_status.isin([1, 2, 3, 4, 5])).mean())
D = D.merge(agg.reset_index(), on='leaid', how='left')
# K-12 district-managed: non-charter school students less their pre-K (ERS's figures are K-12)
D['enrollment_k12_district_managed'] = D.enrollment_district_managed - D.get('prek_district_managed', 0).fillna(0)
# a state's own 2025-26 count (tools/state_enrollment/), where one has been fetched, is ERS's year and definition
se = glob.glob(os.path.join(DERIVED, 'state_enrollment', '[A-Z][A-Z].csv'))  # not side files (OR_excluded_by_type.csv)
if se:
    SE = pd.concat([pd.read_csv(f, dtype={'leaid': str, 'state_dist_code': str}) for f in se], ignore_index=True)
    SE = SE[SE.leaid.notna()].groupby('leaid', as_index=False).agg(state_k12_district_managed=('k12_district_managed', 'sum'),
                                                                   state_prek=('prek', 'sum'), state_charter_k12=('charter_k12', 'sum'),
                                                                   state_enrollment_year=('school_year', 'first'))
    D = D.merge(SE, on='leaid', how='left')
D['frl_adjusted'] = [min(1.0, e * 1.6) if c and c > 0.5 and e == e else f for c, e, f in zip(D.cep_share, D.econ_dis, D.frl_reported)]
# States that report no direct certification to CCD (TX, NY, NJ, NC, KS, ...): fall back on the reported FRL share,
# which is how several of them define "economically disadvantaged" anyway; the source is kept per district.
D['econ_dis_source'] = ['direct certification' if e == e else 'reported FRL' if f == f else '' for e, f in zip(D.econ_dis, D.frl_reported)]
D['econ_dis'] = D.econ_dis.fillna(D.frl_reported)
D['school_year'] = os.path.basename(sdir)[-4:]

# ---------- finance ----------
for f in sorted(glob.glob(os.path.join(DERIVED, 'census_finance_*.csv')))[-1:]:
    F = pd.read_csv(f, dtype={'leaid': str})
    fy = int(F.fiscal_year.iloc[0])
    F = F[F.fall_membership > 0]
    out = pd.DataFrame({'leaid': F.leaid, 'fin_year': fy, 'fin_membership': F.fall_membership,
                        'fin_current_per_student': 1000 * F.exp_current / F.fall_membership,
                        'fin_salaries_per_student': 1000 * F.sal_total / F.fall_membership})
    cur = F.exp_current
    for k in ('instruction', 'pupil_support', 'instr_staff_support', 'general_admin', 'school_admin', 'operations_maintenance',
              'transportation', 'business_central_other', 'food'):
        out[f'fin_share_{k}'] = F[f'exp_{k}'] / cur
    out['fin_share_central'] = (F.exp_general_admin + F.exp_business_central_other) / cur
    out['fin_share_school'] = (F.exp_instruction + F.exp_pupil_support + F.exp_instr_staff_support + F.exp_school_admin) / cur
    out['fin_sal_share_central'] = (F.sal_general_admin + F.sal_business_central_other) / F.sal_total
    out['fin_sal_share_school'] = (F.sal_instruction + F.sal_pupil_support + F.sal_instr_staff_support + F.sal_school_admin) / F.sal_total
    out['fin_central_per_student'] = 1000 * (F.exp_general_admin + F.exp_business_central_other) / F.fall_membership
    D = D.merge(out, on='leaid', how='left')

# ---------- ERS partner map ----------
pm = os.path.join(DERIVED, 'ers_partner_map.json')
if os.path.exists(pm):
    dots = json.load(open(pm, encoding='utf-8'))['dots']
    def nearest(lat, lon, kind):
        best = math.inf
        for d in dots:
            if d['kind'] != kind: continue
            p = math.pi / 180
            h = math.sin((d['lat'] - lat) * p / 2) ** 2 + math.cos(lat * p) * math.cos(d['lat'] * p) * math.sin((d['lon'] - lon) * p / 2) ** 2
            best = min(best, 12742 * math.asin(math.sqrt(h)))
        return best
    D['km_current_partner_dot'] = [nearest(a, b, 'current') for a, b in zip(D.latitude, D.longitude)]
    D['km_past_partner_dot'] = [nearest(a, b, 'past') for a, b in zip(D.latitude, D.longitude)]

out = os.path.join(DERIVED, 'district_profiles.csv')
D.sort_values('enrollment', ascending=False).to_csv(out, index=False, lineterminator='\n', float_format='%.4f')
print(len(D), 'districts ->', out)
pps = D[D.leaid == '4110040'].iloc[0]
print('PPS check:', {k: (round(pps[k], 3) if isinstance(pps[k], float) else pps[k]) for k in
      ('enrollment', 'econ_dis', 'frl_reported', 'frl_adjusted', 'cep_share', 'ell', 'swd', 'avg_school_size', 'small_elem_share',
       'regular_schools', 'fin_share_central', 'km_current_partner_dot')})
