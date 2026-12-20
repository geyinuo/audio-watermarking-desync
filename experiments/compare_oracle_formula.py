"""R1 diagnostics: fixed, search and oracle (true scaling factor) on native_formula.

Oracle uses the true factor applied by the attack (L = 1 for TSM because pitch is
preserved; L = attack factor for PSM). It is diagnostic only, not a blind method.
"""
import argparse
import csv
import json
from pathlib import Path

import numpy as np
from scipy.io import loadmat

from experiments.paper_formula import Interpretation
from experiments.search_prior_formula import candidate_profile
from metrics import ber


def mean(values):
    values = list(values)
    return sum(values) / len(values) if values else float('nan')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=Path('results/native_formula_20261219'))
    parser.add_argument('--output', type=Path, default=Path('results/oracle_formula_20261220'))
    args = parser.parse_args()
    root = args.source.resolve()
    args.output.mkdir(parents=True, exist_ok=True)

    spec = json.loads((root / 'manifest.json').read_text(encoding='utf-8'))
    rows = []
    for i, job in enumerate(spec['jobs'], 1):
        choice = Interpretation(**job['interpretation'])
        with np.load(root / f'reference_{i:02d}.npz') as data:
            target = data['bits']
        for attack in ('TSM', 'PSM'):
            for f, factor in enumerate((.8, .9, 1.1, 1.2), 1):
                audio = loadmat(root / f'job_{i:02d}_{attack}_{f}.mat')['received'].ravel()
                factors, residuals, bits = candidate_profile(audio, job['params'], choice)
                true_l = 1.0 if attack == 'TSM' else factor
                fixed_idx = int(np.argmin(np.abs(factors - 1.0)))
                search_idx = int(np.argmin(residuals))
                oracle_idx = int(np.argmin(np.abs(factors - true_l)))
                rows.append(dict(source=job['source'], genre=job['genre'], bps=str(job['bps']),
                                 profile=job['profile'], attack=attack, factor=str(factor),
                                 fixed_ber=ber(target, bits[fixed_idx]),
                                 search_ber=ber(target, bits[search_idx]),
                                 oracle_ber=ber(target, bits[oracle_idx]),
                                 oracle_L=true_l, chosen_L=float(factors[search_idx])))
        if i % 8 == 0:
            print(f'PROFILED {i}/{len(spec["jobs"])}', flush=True)

    out_csv = args.output / 'oracle_formula.csv'
    with out_csv.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    print('\n=== mean BER %: fixed / search / oracle ===')
    for profile in sorted({r['profile'] for r in rows}):
        for bps in ('30', '40'):
            for attack in ('TSM', 'PSM'):
                cell = [r for r in rows if r['profile'] == profile and r['bps'] == bps
                        and r['attack'] == attack]
                if not cell:
                    continue
                print(f'{profile:11} {bps} {attack:3}  '
                      f'fixed {mean(float(r["fixed_ber"])*100 for r in cell):6.2f}  '
                      f'search {mean(float(r["search_ber"])*100 for r in cell):6.2f}  '
                      f'oracle {mean(float(r["oracle_ber"])*100 for r in cell):6.2f}')
    print('wrote', out_csv)


if __name__ == '__main__':
    main()
