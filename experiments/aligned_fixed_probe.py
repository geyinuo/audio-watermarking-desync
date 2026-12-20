"""Probe: duration-aware alignment then fixed-band (search=False) on TSM cases.

For TSM the pitch is preserved, so the true band factor is 1; after alignment to
the original sample grid we decode without frequency search.
"""
import argparse
import csv
import json
from pathlib import Path

import numpy as np
from scipy.io import loadmat

from core.aligned_extract import align_sample_grid
from experiments.paper_formula import Interpretation, extract_formula
from metrics import ber


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--condition', default='fft512_lock1')
    args = parser.parse_args()
    root = args.manifest.parent.resolve()
    args.output.mkdir(parents=True, exist_ok=True)
    spec = json.loads(args.manifest.read_text(encoding='utf-8'))

    rows = []
    for i, job in enumerate(spec['jobs'], 1):
        if job['attack'] != 'TSM':
            continue
        if 'condition' in job and job['condition']['name'] != args.condition:
            continue
        audio = loadmat(root / f'case_{i:03d}.mat')['received'].ravel()
        with np.load(job['reference_npz']) as data:
            target = data['bits']
        choice = Interpretation(**job['interpretation'])
        original = int(job['original_samples'])
        aligned, adjusted = align_sample_grid(audio, job['params'], original)
        fixed = extract_formula(aligned, adjusted, choice, search=False)
        rows.append(dict(source=job['source'], bps=str(job['bps']),
                         duration=str(job.get('duration', '')), profile=job['profile'],
                         condition=job.get('condition', {}).get('name', args.condition),
                         attack='TSM', factor=str(job['factor']),
                         original_samples=original,
                         aligned_fixed_ber=ber(target, fixed['bits'])))
        if i % 64 == 0:
            print(f'DECODED {i}/{len(spec["jobs"])}', flush=True)

    out_csv = args.output / 'aligned_fixed.csv'
    with out_csv.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print('wrote', out_csv)


if __name__ == '__main__':
    main()
