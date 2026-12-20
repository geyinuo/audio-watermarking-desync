"""Blind time-grid alignment probe: can the length scale be estimated without metadata?

For TSM cases, the true original length is unknown to the receiver. Here the
assumed original length is  received_len * s  for a grid of s; every candidate
is scored by the minimum residual of the ordinary frequency search. The blind
choice is the s with the smallest score.
"""
import argparse
import csv
import json
from pathlib import Path

import numpy as np
from scipy.io import loadmat

from core.aligned_extract import align_sample_grid
from experiments.paper_formula import Interpretation
from experiments.search_prior_formula import candidate_profile
from metrics import ber

SCALES = tuple(np.round(np.arange(0.80, 1.201, 0.05), 2))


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

    summary = []
    detail = []
    selected = [i for i, job in enumerate(spec['jobs'], 1)
                if job['attack'] == 'TSM' and job['condition']['name'] == args.condition]
    for count, i in enumerate(selected, 1):
        job = spec['jobs'][i - 1]
        audio = loadmat(root / f'case_{i:03d}.mat')['received'].ravel()
        with np.load(job['reference_npz']) as data:
            target = data['bits']
        choice = Interpretation(**job['interpretation'])
        received_len = len(audio)
        true_orig = int(job['original_samples'])
        true_factor = float(job['factor'])

        candidates = []
        for s in args.scales:
            assumed = int(round(received_len * s))
            aligned, adjusted = align_sample_grid(audio, job['params'], assumed)
            factors, residuals, bits = candidate_profile(aligned, adjusted, choice)
            idx = int(np.argmin(residuals))
            candidates.append(dict(scale=s, assumed=assumed, score=float(residuals[idx]),
                                   chosen_L=float(factors[idx]), ber=ber(target, bits[idx])))
        best = min(candidates, key=lambda c: c['score'])

        aligned_true, adjusted_true = align_sample_grid(audio, job['params'], true_orig)
        f_true, r_true, b_true = candidate_profile(aligned_true, adjusted_true, choice)
        idx_true = int(np.argmin(r_true))
        true_ber = ber(target, b_true[idx_true])

        _, residuals_none, bits_none = candidate_profile(audio, job['params'], choice)
        none_ber = ber(target, bits_none[int(np.argmin(residuals_none))])

        summary.append(dict(source=job['source'], bps=str(job['bps']), profile=job['profile'],
                            factor=str(job['factor']), true_factor=true_factor,
                            true_ber=true_ber, blind_ber=best['ber'], blind_scale=best['scale'],
                            blind_score=best['score'], none_ber=none_ber))
        for c in candidates:
            detail.append(dict(source=job['source'], bps=str(job['bps']), profile=job['profile'],
                               factor=str(job['factor']), true_factor=true_factor, **c))
        if count % 12 == 0:
            print(f'DECODED {count}/{len(selected)}', flush=True)

    out_dir = args.output
    with (out_dir / 'blind_alignment_summary.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(summary[0]))
        writer.writeheader()
        writer.writerows(summary)
    with (out_dir / 'blind_alignment_detail.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(detail[0]))
        writer.writeheader()
        writer.writerows(detail)

    print('\n=== TSM 512-lock mean BER % ===')
    print(f'no alignment   {mean(float(r["none_ber"])*100 for r in summary):6.2f}')
    print(f'true metadata  {mean(float(r["true_ber"])*100 for r in summary):6.2f}')
    print(f'blind scale    {mean(float(r["blind_ber"])*100 for r in summary):6.2f}')
    print(f'blind scale accuracy: {sum(abs(float(r["blind_scale"])-float(r["true_factor"]))<0.03 for r in summary)}'
          f'/{len(summary)} within 0.03 of true factor')
    print('wrote', out_dir)


if __name__ == '__main__':
    main()
