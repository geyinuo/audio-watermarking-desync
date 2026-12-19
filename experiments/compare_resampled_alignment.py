"""Paired baseline vs duration-aware extraction; no oracle attack factors."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from pathlib import Path
import numpy as np
from attacks import apply_attack
from config import PARAMS
from core.crypto import encrypt
from core.embed import embed
from core.extract import extract_diagnostics
from core.aligned_extract import extract_aligned
from experiments.compare_temporal import rubberband
from experiments.run_experiments import load_wav
from metrics import ber


def evaluate(job):
    path, bps, seed, engine = job
    host = load_wav(path, 44100)
    n = round(len(host)*bps/44100)
    p = dict(PARAMS, n_bits=n, k=0.23)
    bits = encrypt(np.random.default_rng(seed).integers(0, 2, n))
    marked = embed(host, bits, p)
    rows = []
    for attack in ('NONE', 'TSM', 'PSM'):
        for factor in ((1.,) if attack == 'NONE' else (0.8, 0.9, 1.1, 1.2)):
            if attack == 'NONE':
                received = marked
            elif engine == 'rubberband_smooth':
                received = rubberband(marked, attack, factor, 44100, smooth=True)
            else:
                kw = {'fs': 44100} if attack == 'PSM' else {}
                received = apply_attack(marked, attack, factor=factor, **kw)
            baseline = extract_diagnostics(received, p)
            aligned = extract_aligned(received, p, len(host))
            rows.append(dict(source=path.name, bps=bps, seed=seed, engine=engine,
                             attack=attack, factor=factor, baseline=ber(bits, baseline['bits']),
                             aligned=ber(bits, aligned['bits']),
                             baseline_factor=baseline['estimated_factor'],
                             aligned_factor=aligned['estimated_factor']))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('wav', nargs='+', type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--seeds', nargs='+', type=int, default=[42])
    parser.add_argument('--workers', type=int, default=3)
    args = parser.parse_args()
    jobs = [(path, bps, seed, engine) for path in args.wav for bps in (30,40)
            for seed in args.seeds for engine in ('librosa', 'rubberband_smooth')]
    apply_attack(np.zeros(4096), 'TSM', factor=1.)
    with args.output.open('x', newline='', encoding='utf-8') as stream:
        writer = None
        with ThreadPoolExecutor(args.workers) as pool:
            for i, rows in enumerate(pool.map(evaluate, jobs)):
                if writer is None:
                    writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
                    writer.writeheader()
                writer.writerows(rows)
                stream.flush()
                print(f'{i+1}/{len(jobs)}', flush=True)


if __name__ == '__main__':
    main()
