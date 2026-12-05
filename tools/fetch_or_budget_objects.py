"""Budgeted dollars in each district's L&M functions, split into salaries (object 100 series), benefits (200 series) and
other objects, from the budget books' function x object detail.

Each district's book prints this detail in its own layout, so each has its own reader in tools/or_objects/<slug>.py
(`read()` returns rows: slug, document, page, scope, fund, fiscal_year, version, function_code, og, object, amount;
og is 'sal' (100s), 'ben' (200s), 'svc' (300s, purchased services), 'sup' (400s), 'cap' (500s) or 'oth' (600s and up),
object the object code the book prints, or the major object where it prints only those: tools/or_objects/_og.py). This script runs them all, checks each function's object groups against the function total
in data/derived/or_budget_dollars.csv (tools/fetch_or_budget_dollars.py), and writes data/derived/or_budget_objects.csv.

    python -I tools/fetch_or_budget_objects.py
"""
import importlib.util, glob, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pandas as pd
from common import DERIVED

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(DERIVED, 'or_budget_objects.csv')
COLS = ['slug', 'document', 'page', 'scope', 'fund', 'fiscal_year', 'version', 'function_code', 'og', 'object', 'amount']


def load(path):
    spec = importlib.util.spec_from_file_location('or_objects_' + os.path.basename(path)[:-3], path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def main():
    rows = []
    for path in sorted(glob.glob(os.path.join(HERE, 'or_objects', '*.py'))):
        if os.path.basename(path).startswith('_'):
            continue
        got = load(path).read()
        print(f'{os.path.basename(path):28} {len(got):5} rows')
        rows += got
    o = pd.DataFrame(rows, columns=COLS)
    o['function_code'] = o.function_code.astype(str)
    o.to_csv(OUT, index=False, lineterminator='\n')
    print('wrote', OUT, len(o), 'rows')

    # check: per document, year, version, fund and function, the parts add up to the function total
    d = pd.read_csv(os.path.join(DERIVED, 'or_budget_dollars.csv'), dtype={'function_code': str})
    d = d[d.ers_category == 'lm']
    k = ['slug', 'document', 'fiscal_year', 'version', 'scope', 'fund', 'function_code']
    parts = o.groupby(k).amount.sum().rename('parts')
    tot = d.groupby(k).amount.sum().rename('total')
    m = pd.concat([parts, tot], axis=1)
    m = m[m.index.get_level_values('slug').isin(o.slug.unique())]
    miss = m[m.parts.isna()]
    m = m[m.parts.notna()]
    bad = m[(m.parts - m.total.fillna(0)).abs() > 1000]
    print(f'checked {len(m)} function lines: {len(m) - len(bad)} match the function totals')
    if len(bad):
        print(bad.to_string())
    if len(miss):
        print('no object split in the book (by district):', miss.groupby(level='slug').size().to_dict())


if __name__ == '__main__':
    main()
