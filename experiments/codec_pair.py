"""Paired codec diagnostics. No attack label enters the calibration."""
import argparse
import csv
from pathlib import Path
import numpy as np

from attacks import apply_attack
from config import PARAMS
from core.crypto import encrypt
from experiments.paper_formula import decode, embed_formula, extract_formula
from experiments.run_formula_native import PROFILES
from experiments.run_experiments import load_wav
from metrics import ber


def calibrate(raw, choice):
    # Fit a common step change only if both halves of the frames support it.
    values = raw['features']/raw['gamma']
    scales = np.linspace(.95, 1.05, 101)
    loss = abs(values[:,None] / scales % .5 - .25)
    best = loss.mean(axis=0).argmin()
    gain = loss[:,50]-loss[:,best]
    if best == 50 or any(len(g)==0 or g.mean() <= 2*g.std()/np.sqrt(len(g))
                         for g in (gain[::2],gain[1::2])):
        return raw['bits'], 1.
    return decode(values, scales[best], choice.quantizer), scales[best]


def run(path, seed):
    rate = 30 if path.stem.split('_')[0] in ('blues','classical','hip-hop') else 40
    host = load_wav(path,44100)
    p = dict(PARAMS,n_bits=round(len(host)*rate/44100),k=.23)
    bits = encrypt(np.random.default_rng(seed).integers(0,2,p['n_bits']))
    for profile in ('N_literal','N_zero_bit0'):
        choice = PROFILES[profile]
        marked, _ = embed_formula(host,bits,p,choice)
        for name, audio in [('NONE',marked),('RQ',apply_attack(marked,'RQ',bits=8)),
                            ('MP3_64',apply_attack(marked,'MP3',fs=44100,bitrate=64))]:
            raw = extract_formula(audio,p,choice)
            candidate, scale = calibrate(raw,choice)
            yield dict(source=path.name,profile=profile,bps=rate,seed=seed,attack=name,
                       factor=raw['factor'],scale=scale,baseline=ber(bits,raw['bits']),
                       calibrated=ber(bits,candidate))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--seeds',type=int,nargs='+',default=[711])
    args = parser.parse_args()
    with args.output.open('x',newline='',encoding='utf8') as stream:
        writer = None
        for path in sorted(args.folder.glob('*.wav')):
            for row in (item for seed in args.seeds for item in run(path,seed)):
                if writer is None:
                    writer = csv.DictWriter(stream,fieldnames=list(row))
                    writer.writeheader()
                writer.writerow(row)
            stream.flush()
