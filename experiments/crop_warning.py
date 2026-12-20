"""Independent positions and seeds to test a single-cut confidence warning on PCM16."""
import argparse
import csv
from io import BytesIO
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from config import PARAMS
from core.crypto import encrypt
from core.crop_recovery import AmbiguousSplice, recover_crop
from core.embed import embed
from experiments.run_experiments import load_wav


def pcm16(signal):
    buffer = BytesIO()
    wavfile.write(buffer, 44100, np.clip(np.rint(signal*32768), -32768, 32767).astype(np.int16))
    buffer.seek(0)
    return wavfile.read(buffer)[1].astype(float)/32768


def random_cuts(signal, seed):
    rng = np.random.default_rng(seed)
    n = len(signal)
    count = round(.1*n)
    start = rng.integers(n-count+1)
    yield 'single', np.r_[signal[:start], signal[start+count:]]
    first = rng.integers(count//5, 4*count//5)
    a, b = sorted(rng.choice(n-count+1, size=2, replace=False))
    yield 'double', np.r_[signal[:a], signal[a+first:b+first], signal[b+count:]]


def evaluate(path, rate, seed):
    host = load_wav(path, 44100)
    n = round(rate*len(host)/44100)
    p = dict(PARAMS, n_bits=n, k=.23)
    bits = encrypt(np.random.default_rng(seed).integers(0, 2, n))
    marked = pcm16(embed(host, bits, p))
    for mode, audio in random_cuts(marked, seed):
        try:
            result = recover_crop(audio, p, len(host), refine=True)
            mask = result['valid']
            error = np.mean(bits[mask] != result['bits'][mask])
            residual = result['residual']
        except AmbiguousSplice:
            error, residual = '', ''
        yield dict(source=path.name, bps=rate, seed=seed, mode=mode,
                   retained_ber=error, residual=residual,
                   warning=residual == '' or residual >= .001)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    with args.output.open('x', encoding='utf8', newline='') as stream:
        writer = None
        for i, path in enumerate(sorted(args.folder.glob('*.wav'))):
            for rate in (30, 40):
                for seed in (801+2*i, 802+2*i):
                    for row in evaluate(path, rate, seed):
                        if writer is None:
                            writer = csv.DictWriter(stream, fieldnames=list(row))
                            writer.writeheader()
                        writer.writerow(row)
            stream.flush()
