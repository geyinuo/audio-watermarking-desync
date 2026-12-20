"""R3 metadata dependence: alignment BER vs assumed original length scale.

For TSM cases in one attack condition, run the duration-aware extraction with the
true original_samples replaced by a deliberately wrong length (scale * true).
A correct metadata value should minimise BER.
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

SCALES = (0.90, 0.95, 0.98, 1.00, 1.02, 1.05, 1.10)


def mean(values):
    values = list(values)
    return sum(values) / len(values) if values else float('nan')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--condition', default='fft512_lock1')
    parser.add_argument('--scales', nargs='+', type=float, default=list(SCALES))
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
        choice = Interpretation(**job['interpretation'])
        true = int(job['original_samples'])
        for scale in args.scales:
            assumed = int(round(true * scale))
            aligned, adjusted = align_sample_grid(audio, job['params'], assumed)
            result = extract_formula(aligned, adjusted, choice)
            rows.append(dict(source=job['source'], bps=str(job['bps']), profile=job['profile'],
                             condition=args.condition, factor=str(job['factor']),
                             true_samples=true, assumed_samples=assumed, scale=scale,
                             ber=ber(target, result['bits'])))
        if count % 12 == 0:
            print(f'DECODED {count}/{len(selected)}', flush=True)

    out_csv = args.output / 'metadata_check.csv'
    with out_csv.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    print('\n=== mean BER % by assumed length scale ===')
    for scale in args.scales:
        sub = [r for r in rows if r['scale'] == scale]
        print(f'{scale:5.2f}  {mean(float(r["ber"])*100 for r in sub):6.2f}')
    print('wrote', out_csv)


if __name__ == '__main__':
    main()
