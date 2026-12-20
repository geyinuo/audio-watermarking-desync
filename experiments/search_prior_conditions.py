"""R2 validation: search prior on condition batches using case_%03d.mat files.

Reads a manifest whose cases are stored as case_001.mat, case_002.mat, ... in the
manifest directory. usable for native_conditions_* and native_durations_*.
"""
import argparse
import csv
import json
from pathlib import Path

import numpy as np
from scipy.io import loadmat

from experiments.paper_formula import Interpretation
from experiments.search_prior_formula import LAMBDAS, candidate_profile
from metrics import ber


def mean(values):
    values = list(values)
    return sum(values) / len(values) if values else float('nan')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    root = args.manifest.parent.resolve()
    spec = json.loads(args.manifest.read_text(encoding='utf-8'))
    args.output.mkdir(parents=True, exist_ok=True)

    rows = []
    for i, job in enumerate(spec['jobs'], 1):
        audio = loadmat(root / f'case_{i:03d}.mat')['received'].ravel()
        with np.load(job['reference_npz']) as data:
            target = data['bits']
        choice = Interpretation(**job['interpretation'])
        factors, residuals, bits = candidate_profile(audio, job['params'], choice)
        penalty = np.abs(np.log(factors))
        fixed_idx = int(np.argmin(np.abs(factors - 1.0)))
        fixed_ber = ber(target, bits[fixed_idx])
        search_idx = int(np.argmin(residuals))
        search_ber = ber(target, bits[search_idx])
        for lam in LAMBDAS:
            idx = int(np.argmin(residuals + lam * penalty))
            rows.append(dict(source=job['source'], genre=job.get('genre', ''),
                             bps=str(job['bps']), duration=str(job.get('duration', '')),
                             profile=job['profile'], condition=job['condition']['name'],
                             attack=job['attack'], factor=str(job['factor']), lam=lam,
                             chosen_L=float(factors[idx]), ber=ber(target, bits[idx]),
                             fixed_ber=fixed_ber, search_ber=search_ber))
        if i % 64 == 0:
            print(f'PROFILED {i}/{len(spec["jobs"])}', flush=True)

    out_csv = args.output / 'prior_conditions.csv'
    with out_csv.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    print('\n=== mean BER % by lambda (all rows) ===')
    for lam in LAMBDAS:
        sub = [r for r in rows if r['lam'] == lam]
        print(f'lambda={lam:5.2f}  all {mean(float(r["ber"])*100 for r in sub):6.2f}  '
              f'TSM {mean(float(r["ber"])*100 for r in sub if r["attack"]=="TSM"):6.2f}  '
              f'PSM {mean(float(r["ber"])*100 for r in sub if r["attack"]=="PSM"):6.2f}')

    print('\n=== mean BER % by condition at lambda=0 and 0.05 ===')
    for condition in sorted({r['condition'] for r in rows}):
        for lam in (0.0, 0.05):
            sub = [r for r in rows if r['condition'] == condition and r['lam'] == lam]
            print(f'{condition:16} lam={lam:4.2f}  {mean(float(r["ber"])*100 for r in sub):6.2f}')
    print('wrote', out_csv)


if __name__ == '__main__':
    main()
