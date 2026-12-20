"""R3 validation: duration-aware alignment on TSM cases of a condition batch."""
import argparse
import csv
import json
from pathlib import Path

import numpy as np
from scipy.io import loadmat

from core.aligned_extract import align_sample_grid
from experiments.paper_formula import Interpretation, extract_formula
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
        if job['attack'] != 'TSM':
            continue
        audio = loadmat(root / f'case_{i:03d}.mat')['received'].ravel()
        with np.load(job['reference_npz']) as data:
            target = data['bits']
        original_samples = int(job['original_samples'])
        choice = Interpretation(**job['interpretation'])
        base = extract_formula(audio, job['params'], choice)
        aligned, adjusted = align_sample_grid(audio, job['params'], original_samples)
        result = extract_formula(aligned, adjusted, choice)
        rows.append(dict(source=job['source'], genre=job.get('genre', ''), bps=str(job['bps']),
                         duration=str(job.get('duration', '')), profile=job['profile'],
                         condition=job['condition']['name'], attack='TSM',
                         factor=str(job['factor']), original_samples=original_samples,
                         baseline_ber=ber(target, base['bits']),
                         aligned_ber=ber(target, result['bits']),
                         baseline_factor=base['factor'], aligned_factor=result['factor']))
        if i % 64 == 0:
            print(f'DECODED {i}/{len(spec["jobs"])}', flush=True)

    out_csv = args.output / 'alignment_conditions.csv'
    with out_csv.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    print('\n=== TSM: baseline -> aligned BER % by condition ===')
    for condition in sorted({r['condition'] for r in rows}):
        sub = [r for r in rows if r['condition'] == condition]
        print(f'{condition:16} {mean(float(r["baseline_ber"])*100 for r in sub):6.2f} -> '
              f'{mean(float(r["aligned_ber"])*100 for r in sub):6.2f}')
    print('\n=== by profile/bps/condition (selected) ===')
    for profile in sorted({r['profile'] for r in rows}):
        for bps in ('30', '40'):
            for condition in sorted({r['condition'] for r in rows}):
                sub = [r for r in rows if r['profile'] == profile and r['bps'] == bps
                       and r['condition'] == condition]
                if not sub:
                    continue
                print(f'{profile:11} {bps} {condition:16} {mean(float(r["baseline_ber"])*100 for r in sub):6.2f} -> '
                      f'{mean(float(r["aligned_ber"])*100 for r in sub):6.2f}')
    print('wrote', out_csv)


if __name__ == '__main__':
    main()
