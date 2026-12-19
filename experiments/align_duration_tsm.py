"""Apply duration-aware alignment to experiment A TSM cases (metadata extension).

For every TSM case in results/native_durations_20261219, decode with the
duration-aware sample-grid alignment (needs original_samples as side info) and
compare against the baseline decode stored in trials.csv. PSM cases are skipped
because their length is unchanged and alignment would be a no-op.
"""
import csv
import json
from pathlib import Path

import numpy as np
from scipy.io import loadmat

from core.aligned_extract import align_sample_grid
from experiments.paper_formula import Interpretation, extract_formula
from metrics import ber


def main(root=Path('results/native_durations_20261219')):
    root = Path(root)
    spec = json.loads((root / 'manifest.json').read_text(encoding='utf-8'))
    embeds = json.loads((root / 'embeds.json').read_text(encoding='utf-8'))
    trials = list(csv.DictReader((root / 'trials.csv').open(encoding='utf-8')))
    if len(trials) != len(spec['jobs']):
        raise ValueError('trials.csv does not match manifest jobs')

    rows = []
    for i, (job, trial) in enumerate(zip(spec['jobs'], trials), 1):
        if job['attack'] != 'TSM':
            continue
        emb = embeds[job['index'] - 1]
        received = loadmat(root / f'case_{i:03d}.mat')['received'].ravel()
        aligned, adjusted = align_sample_grid(received, job['params'], int(emb['original_samples']))
        choice = Interpretation(**job['interpretation'])
        result = extract_formula(aligned, adjusted, choice)
        with np.load(job['reference_npz']) as data:
            bits = data['bits']
        rows.append(dict(
            source=job['source'], genre=job['genre'], bps=str(job['bps']), duration=str(job['duration']),
            profile=job['profile'], condition=job['condition']['name'], attack='TSM',
            factor=job['factor'], original_samples=int(emb['original_samples']),
            received_samples=len(received), baseline_ber=float(trial['ber']),
            aligned_ber=ber(bits, result['bits']), aligned_factor=result['factor']))
        if i % 64 == 0:
            print(f'DECODED {i}/{len(spec["jobs"])}', flush=True)

    out = root / 'alignment_tsm.csv'
    with out.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    def mean(xs):
        xs = list(xs)
        return sum(xs) / len(xs) if xs else float('nan')

    print('\n=== TSM: baseline vs aligned BER % (mean over 4 factors) ===')
    for profile in sorted({r['profile'] for r in rows}):
        for bps in ('30', '40'):
            for cond in ('default', 'fft512_lock1'):
                for duration in ('10', '30', '60', '120'):
                    cell = [r for r in rows if r['profile'] == profile and r['bps'] == bps
                            and r['condition'] == cond and r['duration'] == duration]
                    if not cell:
                        continue
                    print(f'{profile:11} {bps} {cond:13} {duration:>4}s  '
                          f'base {mean(float(r["baseline_ber"]) * 100 for r in cell):6.2f} -> '
                          f'aligned {mean(float(r["aligned_ber"]) * 100 for r in cell):6.2f}')
    print(f'\nwrote {out} ({len(rows)} rows)')


if __name__ == '__main__':
    main()
