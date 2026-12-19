"""Decode attack-condition case files into trials.csv (no MATLAB needed)."""
import csv
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.io import loadmat

from experiments.paper_formula import Interpretation, extract_formula
from metrics import ber


def decode(task):
    root, i, job = task
    audio = loadmat(root / f'case_{i:03d}.mat')['received'].ravel()
    with np.load(job['reference_npz']) as data:
        bits = data['bits']
    choice = Interpretation(**job['interpretation'])
    result = extract_formula(audio, job['params'], choice)
    return dict(source=job['source'], bps=job['bps'], profile=job['profile'],
                condition=job['condition']['name'], attack=job['attack'],
                factor=job['factor'], ber=ber(bits, result['bits']),
                estimated_factor=result['factor'], odg=job['odg'],
                snr_db=job['snr_db'])


def main(root: Path):
    spec = json.loads((root / 'manifest.json').read_text(encoding='utf-8'))
    jobs = spec['jobs']
    with (root / 'trials.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = None
        # Serial loop: multiprocessing pipes are blocked by the sandbox.
        for i, job in enumerate(jobs, 1):
            row = decode((root, i, job))
            if writer is None:
                writer = csv.DictWriter(stream, fieldnames=row)
                writer.writeheader()
            writer.writerow(row)
            stream.flush()
            if i % 64 == 0:
                print(f'DECODED {i}/{len(jobs)}', flush=True)
    print(f'done {len(jobs)}', flush=True)


if __name__ == '__main__':
    main(Path(sys.argv[1] if len(sys.argv) > 1 else 'results/native_conditions_holdout_20261219'))
