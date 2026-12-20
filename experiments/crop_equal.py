"""Experimental equal-length two-cut fallback. Original length required."""
import argparse
import csv
from pathlib import Path

import numpy as np
from scipy.fft import dct

from config import PARAMS
from core.common import band_indices
from core.crop_recovery import recover_crop, AmbiguousSplice
from core.crypto import encrypt
from core.embed import embed
from core.extract import decode_qim
from experiments.crop_warning import pcm16, random_cuts
from experiments.run_experiments import load_wav


def recover_equal(audio, p, original_samples, base, *, first=None):
    """Check three possible sample offsets without using cut positions or bits."""
    if base['residual'] < .001:
        return base
    n = p['n_bits']
    width = original_samples // n
    total = original_samples - len(audio)
    if first is None:
        first = total//2
    if not 0 < first < total:
        return base
    # Whole-frame shifts make the middle grid indistinguishable from
    # an outer grid. Do not infer bit indices from that evidence.
    if first % width == 0 or (total-first) % width == 0:
        return base
    gamma = base['gamma']
    band = slice(*band_indices(width, p['f3'], p['f4'], p['fs']))
    losses = np.ones((3, n))
    values = np.zeros_like(losses)
    for j, offset in enumerate((0, first, total)):
        start = (offset + width - 1)//width
        stop = min(n, (len(audio)+offset)//width)
        frames = audio[start*width-offset:stop*width-offset].reshape(-1, width)
        spectrum = dct(frames, norm='ortho', axis=1)
        v = np.linalg.norm(spectrum[:, band], axis=1)
        values[j, start:stop] = v
        losses[j, start:stop] = abs(v/gamma % .5 - .25)
    # Find the longest supported middle interval. A few damaged frames
    # should not split the run. Trim one uncertain frame on each cut edge.
    # All thresholds are exploratory, selected on seeds 901-912.
    good = losses < .005
    if n < 10:
        return base
    supported = np.convolve(good[1].astype(int), np.ones(10), mode='valid') >= 9
    starts = np.flatnonzero(np.diff(np.r_[False, supported, False]))
    if not len(starts):
        return base
    a, b = max(starts.reshape(-1, 2), key=lambda pair: pair[1]-pair[0])
    # Convert window starts to frame indices, trim two per side.
    a, b = a+2, b+9-2
    # Allow two uncertain frames on the other side of each gap too.
    left_gap, right_gap = first//width, (total-first)//width
    valid = np.zeros(n, dtype=bool)
    bits = np.zeros(n, dtype=int)
    for j, (lo, hi) in enumerate(((0,a-left_gap-4), (a,b), (b+right_gap+4,n))):
        if hi > lo:
            valid[lo:hi] = good[j,lo:hi]
            bits[lo:hi] = [decode_qim(v, gamma) for v in values[j,lo:hi]]
    if valid.sum() < .97 * (len(audio)//width):
        return base
    return dict(bits=bits, valid=valid)


def evaluate(path, rate, seed):
    host = load_wav(path, 44100)
    n = round(rate*len(host)/44100)
    p = dict(PARAMS, n_bits=n, k=.23)
    bits = encrypt(np.random.default_rng(seed).integers(0, 2, n))
    marked = pcm16(embed(host, bits, p))
    total = round(.1*len(host))
    a, b = sorted(np.random.default_rng(seed+10000).choice(len(host)-total+1, 2, replace=False))
    equal = np.r_[marked[:a], marked[a+total//2:b+total//2], marked[b+total:]]
    for mode, audio in [*random_cuts(marked, seed), ('equal', equal)]:
        try:
            raw = recover_crop(audio, p, len(host), refine=True)
            new = recover_equal(audio, p, len(host), raw)
        except AmbiguousSplice:
            raw = new = dict(bits=np.zeros(n), valid=np.zeros(n, dtype=bool))
        row = dict(source=path.name, bps=rate, seed=seed, mode=mode, accepted=new is not raw)
        for label, result in [('before', raw), ('after', new)]:
            mask = result['valid']
            errors = np.where(mask, result['bits'], 0) != bits
            row[label] = errors.mean()
            row[label+'_erased'] = 1-mask.mean()
            row[label+'_retained'] = errors[mask].mean() if mask.any() else ''
        yield row


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--seed', type=int, default=901)
    args = parser.parse_args()
    with args.output.open('x', encoding='utf8', newline='') as stream:
        writer = None
        for i, path in enumerate(sorted(args.folder.glob('*.wav'))):
            for rate in (30, 40):
                for row in evaluate(path, rate, args.seed+i):
                    if writer is None:
                        writer = csv.DictWriter(stream, fieldnames=list(row))
                        writer.writeheader()
                    writer.writerow(row)
            stream.flush()
