"""Decode duration-profile cases: baseline search, aligned search, aligned fixed."""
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
    args.output.mkdir(parents=True, exist_ok=True)
    spec = json.loads(args.manifest.read_text(encoding='utf-8'))

    rows = []
    for i, job in enumerate(spec['jobs'], 1):
        audio = loadmat(root / f'case_{i:03d}.mat')['received'].ravel()
        with np.load(job['reference_npz']) as data:
            target = data['bits']
        choice = Interpretation(**job['interpretation'])
        base = extract_formula(audio, job['params'], choice)
        row = dict(source=job['source'], genre=job.get('genre', ''), bps=str(job['bps']),
                   duration=str(job.get('duration', '')), profile=job['profile'],
                   condition=job.get('condition', {}).get('name', ''),
                   attack=job['attack'], factor=str(job['factor']),
                   baseline_ber=ber(target, base['bits']))
        if job['attack'] == 'TSM':
            aligned, adjusted = align_sample_grid(audio, job['params'],
                                                  int(job['original_samples']))
            aligned_result = extract_formula(aligned, adjusted, choice)
            aligned_fixed = extract_formula(aligned, adjusted, choice, search=False)
            row['aligned_ber'] = ber(target, aligned_result['bits'])
            row['aligned_fixed_ber'] = ber(target, aligned_fixed['bits'])
        else:
            row['aligned_ber'] = row['baseline_ber']
            row['aligned_fixed_ber'] = row['baseline_ber']
        rows.append(row)
        if i % 32 == 0:
            print(f'DECODED {i}/{len(spec["jobs"])}', flush=True)

    out_csv = args.output / 'decoded.csv'
    with out_csv.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    print('\n=== mean BER % by duration/attack (baseline -> aligned -> aligned fixed) ===')
    for bps in ('30', '40'):
        for attack in ('TSM', 'PSM'):
            for duration in ('10', '30', '60', '120'):
                cell = [r for r in rows if r['bps'] == bps and r['attack'] == attack
                        and r['duration'] == duration]
                if not cell:
                    continue
                print(f'{bps} {attack:3} {duration:>4}s  '
                      f'base {mean(float(r["baseline_ber"])*100 for r in cell):6.2f}  '
                      f'aligned {mean(float(r["aligned_ber"])*100 for r in cell):6.2f}  '
                      f'aligned_fixed {mean(float(r["aligned_fixed_ber"])*100 for r in cell):6.2f}')
    print('wrote', out_csv)


if __name__ == '__main__':
    main()
