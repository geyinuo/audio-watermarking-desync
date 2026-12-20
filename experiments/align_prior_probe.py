"""Probe: duration-aware alignment combined with the search prior (TSM only)."""
import argparse
import csv
import json
from pathlib import Path

import numpy as np
from scipy.io import loadmat

from core.aligned_extract import align_sample_grid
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
    parser.add_argument('--condition', default='fft512_lock1')
    args = parser.parse_args()
    root = args.manifest.parent.resolve()
    spec = json.loads(args.manifest.read_text(encoding='utf-8'))
    args.output.mkdir(parents=True, exist_ok=True)

    rows = []
    selected = [i for i, job in enumerate(spec['jobs'], 1)
                if job['attack'] == 'TSM' and job['condition']['name'] == args.condition]
    for count, i in enumerate(selected, 1):
        job = spec['jobs'][i - 1]
        audio = loadmat(root / f'case_{i:03d}.mat')['received'].ravel()
        with np.load(job['reference_npz']) as data:
            target = data['bits']
        aligned, adjusted = align_sample_grid(audio, job['params'], int(job['original_samples']))
        choice = Interpretation(**job['interpretation'])
        factors, residuals, bits = candidate_profile(aligned, adjusted, choice)
        penalty = np.abs(np.log(factors))
        for lam in LAMBDAS:
            idx = int(np.argmin(residuals + lam * penalty))
            rows.append(dict(source=job['source'], bps=str(job['bps']), profile=job['profile'],
                             condition=args.condition, factor=str(job['factor']), lam=lam,
                             chosen_L=float(factors[idx]), ber=ber(target, bits[idx])))
        if count % 12 == 0:
            print(f'DECODED {count}/{len(selected)}', flush=True)

    out_csv = args.output / 'align_prior.csv'
    with out_csv.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    print('\n=== aligned TSM, mean BER % by lambda ===')
    for lam in LAMBDAS:
        sub = [r for r in rows if r['lam'] == lam]
        print(f'lambda={lam:5.2f}  {mean(float(r["ber"])*100 for r in sub):6.2f}')
    print('wrote', out_csv)


if __name__ == '__main__':
    main()
