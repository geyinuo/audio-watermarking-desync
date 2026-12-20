"""R6: same total deletion, varied locations. Original length is side information."""
import argparse
import csv
from pathlib import Path

import numpy as np

from attacks import apply_attack
from config import PARAMS
from core.crypto import encrypt
from core.crop_recovery import AmbiguousSplice, recover_crop
from core.embed import embed
from core.extract import extract
from experiments.run_experiments import load_wav


def cuts(marked, seed):
    for name, pos in [('start', 0), ('middle', .5), ('end', 1), ('random', None)]:
        kw = dict(random_position=True, seed=seed) if pos is None else dict(position=pos)
        yield name, apply_attack(marked, 'CRP', fraction=.1, **kw)
    n = len(marked)
    total = round(.1*n)
    first = total//2
    a, b = n//4, 3*n//4
    yield 'double', np.concatenate((marked[:a], marked[a+first:b], marked[b+total-first:]))


def evaluate(path, rate, seed):
    host = load_wav(path, PARAMS['fs'])
    n = round(len(host)*rate/PARAMS['fs'])
    p = dict(PARAMS, n_bits=n, k=.23)
    bits = encrypt(np.random.default_rng(seed).integers(0, 2, n))
    marked = embed(host, bits, p)
    for position, audio in cuts(marked, seed):
        raw = extract(audio, p)
        try:
            result = recover_crop(audio, p, len(host), refine=True)
            valid = result['valid']
            restored = np.where(valid, result['bits'], 0)
            residual = result['residual']
        except AmbiguousSplice:
            valid = np.zeros(n, dtype=bool)
            restored = np.zeros_like(bits)
            residual = ''
        errors = restored != bits
        yield dict(source=path.name, bps=rate, seed=seed, position=position,
                   n_bits=n, deleted=len(host)-len(audio), baseline=np.mean(raw != bits),
                   full_zero_fill=errors.mean(), erasures=int((~valid).sum()),
                   retained_ber=errors[valid].mean() if valid.any() else '',
                   residual=residual, ambiguous=not valid.any())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    with args.output.open('x', newline='', encoding='utf-8') as out:
        writer = None
        for path in sorted(args.folder.glob('*.wav')):
            for rate in (30, 40):
                for seed in (601, 602, 603):
                    for row in evaluate(path, rate, seed):
                        if writer is None:
                            writer = csv.DictWriter(out, fieldnames=list(row))
                            writer.writeheader()
                        writer.writerow(row)
            out.flush()
            print(path.name, flush=True)
