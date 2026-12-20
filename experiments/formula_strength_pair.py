"""R4: one preselected lower strength, paired with the provided seed-711 baseline."""
import argparse
import csv
from pathlib import Path

import numpy as np

from attacks import apply_attack
from config import PARAMS
from core.crypto import encrypt
from experiments.compare_formula_noise import compensate
from experiments.paper_formula import embed_formula, extract_formula
from experiments.run_experiments import load_wav
from experiments.run_formula_native import PROFILES
from metrics import ber, snr


def paired(path, rate, profile):
    host = load_wav(path, 44100)
    n = round(len(host)*rate/44100)
    bits = encrypt(np.random.default_rng(711).integers(0, 2, n))
    choice = PROFILES[profile]
    for k in (.23, .18):
        p = dict(PARAMS, n_bits=n, k=k)
        marked, _ = embed_formula(host, bits, p, choice)
        clean = extract_formula(marked, p, choice)
        noisy = apply_attack(marked, 'AWGN', snr_db=15, seed=711)
        raw = extract_formula(noisy, p, choice)
        corrected = compensate(noisy, p, choice, raw)
        yield dict(source=path.name, profile=profile, bps=rate, seed=711, k=k,
                   snr_db=snr(host, marked), clean=ber(bits, clean['bits']),
                   noisy=ber(bits, raw['bits']), corrected=ber(bits, corrected['bits']))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    with args.output.open('x', encoding='utf8', newline='') as stream:
        writer = None
        for path in sorted(args.folder.glob('*.wav')):
            rate = 30 if path.stem.split('_')[0] in ('blues', 'classical', 'hip-hop') else 40
            for profile in ('N_literal', 'N_zero_bit0'):
                for row in paired(path, rate, profile):
                    if writer is None:
                        writer = csv.DictWriter(stream, fieldnames=list(row))
                        writer.writeheader()
                    writer.writerow(row)
            stream.flush()
