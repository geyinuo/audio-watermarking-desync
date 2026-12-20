"""R2: regularized residual search (prior toward L = 1) on formula interpretations.

For each native_formula case compute the per-candidate residual profile once, then
evaluate several lambdas of the penalty  lambda * |log(L)|  (residual is per bit).
lambda = 0 is the original search; large lambda approaches fixed-band L = 1.
"""
import argparse
import csv
import json
import math
from decimal import Decimal
from pathlib import Path

import numpy as np
from scipy.io import loadmat
from scipy.fft import dct

from core.common import frame_audio
from experiments.paper_formula import Interpretation, features, decode
from metrics import ber

LAMBDAS = (0.0, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1.0)


def candidate_profile(audio, p, choice):
    frames, width = frame_audio(audio, p['n_bits'])
    spectrum = dct(frames, norm='ortho', axis=1)
    lo, hi, step = (Decimal(str(p[key])) for key in ('L1', 'L2', 'search_step'))
    grid = [float(lo + i * step) for i in range(int((hi - lo) // step) + 1)]
    factors, residuals, bits = [], [], []
    for factor in grid:
        values, gamma, _ = features(spectrum, p, choice, factor)
        residual = float(abs(values % (gamma / 2) - gamma / 4).sum())
        if choice.normalized:
            residual /= gamma
        factors.append(factor)
        residuals.append(residual / p['n_bits'])
        bits.append(decode(values, gamma, choice.quantizer))
    return np.array(factors), np.array(residuals), np.array(bits)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=Path('results/native_formula_20261219'))
    parser.add_argument('--output', type=Path, default=Path('results/search_prior_20261220'))
    args = parser.parse_args()
    root = args.source.resolve()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)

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
                penalty = np.abs(np.log(factors))
                fixed_idx = int(np.argmin(np.abs(factors - 1.0)))
                fixed_ber = ber(target, bits[fixed_idx])
                search_idx = int(np.argmin(residuals))
                search_ber = ber(target, bits[search_idx])
                for lam in LAMBDAS:
                    idx = int(np.argmin(residuals + lam * penalty))
                    rows.append(dict(source=job['source'], genre=job['genre'], bps=str(job['bps']),
                                     profile=job['profile'], attack=attack, factor=str(factor),
                                     lam=lam, chosen_L=float(factors[idx]),
                                     ber=ber(target, bits[idx]), fixed_ber=fixed_ber,
                                     search_ber=search_ber))
        if i % 8 == 0:
            print(f'PROFILED {i}/{len(spec["jobs"])}', flush=True)

    out_csv = out / 'prior_sweep.csv'
    with out_csv.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    def mean(values):
        values = list(values)
        return sum(values) / len(values) if values else float('nan')

    print('\n=== mean BER % by lambda ===')
    for lam in LAMBDAS:
        sub = [r for r in rows if r['lam'] == lam]
        print(f'lambda={lam:5.2f}  all {mean(float(r["ber"])*100 for r in sub):6.2f}  '
              f'TSM {mean(float(r["ber"])*100 for r in sub if r["attack"]=="TSM"):6.2f}  '
              f'PSM {mean(float(r["ber"])*100 for r in sub if r["attack"]=="PSM"):6.2f}')
    fixed = mean(float(r['fixed_ber']) * 100 for r in rows if r['lam'] == 0)
    search = mean(float(r['search_ber']) * 100 for r in rows if r['lam'] == 0)
    print(f'fixed-band mean {fixed:.2f}  search mean {search:.2f}')

    print('\n=== per profile/bps/attack: search(0) -> best lambda? (BER %) ===')
    for profile in sorted({r['profile'] for r in rows}):
        for bps in ('30', '40'):
            for attack in ('TSM', 'PSM'):
                cell = [r for r in rows if r['profile'] == profile and r['bps'] == bps
                        and r['attack'] == attack and r['lam'] == 0]
                if not cell:
                    continue
                fixed_cell = mean(float(r['fixed_ber']) * 100 for r in cell)
                values = []
                for lam in LAMBDAS:
                    sub = [r for r in rows if r['profile'] == profile and r['bps'] == bps
                           and r['attack'] == attack and r['lam'] == lam]
                    values.append(mean(float(r['ber']) * 100 for r in sub))
                best_lam = LAMBDAS[int(np.argmin(values))]
                print(f'{profile:11} {bps} {attack:3} fixed {fixed_cell:6.2f} search {values[0]:6.2f} '
                      f'best {min(values):6.2f} @lam={best_lam}')
    print('wrote', out_csv)


if __name__ == '__main__':
    main()
