"""R1: compare fixed-band vs residual-search decoding for formula interpretations.

For every native_formula case (received audio is already saved as job_*.mat), the
fixed-band decoding is recomputed with search=False (factor = 1) and paired with
the stored search BER (normalized=True rows of trials.csv).
"""
import argparse
import csv
import json
from pathlib import Path

import numpy as np
from scipy.io import loadmat

from experiments.paper_formula import Interpretation, extract_formula
from metrics import ber


def mean(values):
    values = list(values)
    return sum(values) / len(values) if values else float('nan')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=Path('results/native_formula_20261219'))
    parser.add_argument('--output', type=Path, default=Path('results/fixed_search_20261220'))
    args = parser.parse_args()
    root = args.source.resolve()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)

    spec = json.loads((root / 'manifest.json').read_text(encoding='utf-8'))
    trials = list(csv.DictReader((root / 'trials.csv').open(encoding='utf-8')))
    search = {}
    for row in trials:
        if row['normalized'] != 'True':
            continue
        search[(row['source'], row['profile'], row['attack'], row['factor'])] = row

    rows = []
    for i, job in enumerate(spec['jobs'], 1):
        choice = Interpretation(**job['interpretation'])
        for attack in ('TSM', 'PSM'):
            for f, factor in enumerate((.8, .9, 1.1, 1.2), 1):
                received = loadmat(root / f'job_{i:02d}_{attack}_{f}.mat')['received'].ravel()
                fixed = extract_formula(received, job['params'], choice, search=False)
                with np.load(root / f'reference_{i:02d}.npz') as data:
                    bits = data['bits']
                fixed_ber = ber(bits, fixed['bits'])
                stored = search[(job['source'], job['profile'], attack, str(factor))]
                rows.append(dict(source=job['source'], genre=job['genre'], bps=str(job['bps']),
                                 profile=job['profile'], attack=attack, factor=str(factor),
                                 fixed_ber=fixed_ber, search_ber=float(stored['ber']),
                                 search_estimated_factor=stored['estimated_factor']))
        if i % 8 == 0:
            print(f'DECODED {i}/{len(spec["jobs"])}', flush=True)

    out_csv = out / 'fixed_search.csv'
    with out_csv.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    print('\n=== mean BER % (fixed vs search), 4 factors per cell ===')
    for profile in sorted({r['profile'] for r in rows}):
        for bps in ('30', '40'):
            for attack in ('TSM', 'PSM'):
                cell = [r for r in rows if r['profile'] == profile and r['bps'] == bps
                        and r['attack'] == attack]
                if not cell:
                    continue
                print(f'{profile:11} {bps} {attack:3}  '
                      f'fixed {mean(float(r["fixed_ber"]) * 100 for r in cell):6.2f}  '
                      f'search {mean(float(r["search_ber"]) * 100 for r in cell):6.2f}  '
                      f'n={len(cell)}')
    print('wrote', out_csv)


if __name__ == '__main__':
    main()
