"""Helpers shared by the state enrollment fetchers (tools/state_enrollment/fetch_<st>.py)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import ccd_districts, write_state_enrollment  # noqa: E402

CHARTER_AGENCY = 7  # CCD agency_type: independent charter agency


def ccd_charter_leaids(st):
    """LEAIDs CCD lists as independent charter agencies (agency_type 7) in a state."""
    import glob, json
    from common import RAW
    f = max(glob.glob(os.path.join(RAW, 'ccd_districts_20??.json')), key=lambda p: int(p[-9:-5]))
    return {r['leaid'] for r in json.load(open(f, encoding='utf-8')) if r['state_location'] == st and r['agency_type'] == CHARTER_AGENCY}


def finish(out, st, norm, charter_lea_by_name=None):
    """Join out.state_dist_code to NCES LEAIDs (norm(code) is applied to both the state's codes and CCD's state_leaid),
    treat whole charter LEAs (CCD agency_type 7, or names matching charter_lea_by_name) as all-charter, print
    unmatched districts over 5,000 students, and write the contract file."""
    C = ccd_districts(st)
    key = dict(zip(C.state_leaid.map(norm), C.leaid))
    out = out.copy()
    out['leaid'] = out.state_dist_code.map(norm).map(key)
    ch = out.leaid.isin(ccd_charter_leaids(st))
    if charter_lea_by_name:
        ch |= out.district.str.contains(charter_lea_by_name, case=False, regex=True)
    # a charter LEA's own students are all charter students: not district-managed
    out.loc[ch, 'charter_k12'] = out.loc[ch, 'k12_total']
    out['k12_district_managed'] = out.k12_total - out.charter_k12
    miss = out[out.leaid.isna() & (out.k12_total > 5000)]
    for _, r in miss.iterrows():
        print(f'  UNMATCHED over 5,000: {r.state_dist_code} {r.district} {r.k12_total:,.0f}')
    unm = out.leaid.isna()
    if unm.any():
        print(f'  {unm.sum()} smaller districts unmatched ({out[unm].k12_total.sum():,.0f} K-12 students)')
    print(f'  {ch.sum()} charter LEAs counted as all-charter ({out[ch].k12_total.sum():,.0f} K-12)')
    return write_state_enrollment(out, st)
