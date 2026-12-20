"""Optional sender headroom adjustment before PCM8 export, never a decoder fix."""
import argparse
import csv
from pathlib import Path

import numpy as np

from attacks import apply_attack
from config import PARAMS
from core.crypto import encrypt
from experiments.paper_formula import embed_formula, extract_formula
from experiments.run_experiments import load_wav
from experiments.run_formula_native import PROFILES
from metrics import ber, snr


def compare(path, seed):
    rate = 30 if path.stem.split('_')[0] in ('blues','classical','hip-hop') else 40
    host = load_wav(path,44100)
    p = dict(PARAMS,n_bits=round(len(host)*rate/44100),k=.23)
    bits = encrypt(np.random.default_rng(seed).integers(0,2,p['n_bits']))
    for profile in ('N_literal','N_zero_bit0'):
        choice = PROFILES[profile]
        marked, _ = embed_formula(host,bits,p,choice)
        gain = .95 / np.max(abs(marked))
        row = dict(source=path.name,profile=profile,bps=rate,seed=seed,gain=gain)
        for key, scale in [('original',1.), ('normalized',gain)]:
            received = apply_attack(marked*scale,'RQ',bits=8)
            row[key] = ber(bits,extract_formula(received,p,choice)['bits'])
            # Compare distortion after level matching, never feed gain to extraction.
            row[key+'_snr'] = snr(host,received/scale)
        yield row


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('output',type=Path)
    args = parser.parse_args()
    with args.output.open('x',newline='',encoding='utf8') as stream:
        writer = None
        for path in sorted(args.folder.glob('*.wav')):
            for seed in (711,712,713):
                for row in compare(path,seed):
                    if writer is None:
                        writer = csv.DictWriter(stream,fieldnames=list(row))
                        writer.writeheader()
                    writer.writerow(row)
            stream.flush()
