"""Two cuts: test a fixed set of editing ratios, with random splits as controls."""
import argparse
import csv
from pathlib import Path

import numpy as np

from config import PARAMS
from core.crop_recovery import AmbiguousSplice, recover_crop
from core.crypto import encrypt
from core.embed import embed
from experiments.crop_equal import recover_equal
from experiments.crop_warning import pcm16, random_cuts
from experiments.run_experiments import load_wav


def recover_ratios(audio, p, original_samples, base):
    """Only accept a unique supported middle grid. No deletion metadata except length."""
    total = original_samples - len(audio)
    found = None
    for num, denom in ((1,2),(1,3),(2,3),(1,4),(3,4)):
        result = recover_equal(audio, p, original_samples, base, first=total*num//denom)
        if result is not base:
            if found is not None:
                return base
            found = result
    return base if found is None else found


def cases(marked, seed):
    yield from random_cuts(marked, seed)
    total = round(.10*len(marked))
    a, b = sorted(np.random.default_rng(seed+10000).choice(len(marked)-total+1,2,replace=False))
    for num, denom in ((1,2),(1,3),(3,4),(2,5)):
        first = total*num//denom
        yield f'{num}/{denom}', np.r_[marked[:a],marked[a+first:b+first],marked[b+total:]]


def evaluate(path, rate, seed):
    host = load_wav(path,44100)
    n = round(len(host)*rate/44100)
    p = dict(PARAMS,n_bits=n,k=.23)
    bits = encrypt(np.random.default_rng(seed).integers(0,2,n))
    marked = pcm16(embed(host,bits,p))
    for mode, audio in cases(marked,seed):
        try:
            raw = recover_crop(audio,p,len(host))
            equal = recover_equal(audio,p,len(host),raw)
            new = recover_ratios(audio,p,len(host),raw)
        except AmbiguousSplice:
            raw = equal = new = dict(bits=np.zeros(n),valid=np.zeros(n,dtype=bool))
        row = dict(source=path.name,bps=rate,seed=seed,mode=mode,accepted=new is not raw)
        for label, result in [('single',raw),('equal',equal),('ratios',new)]:
            mask = result['valid']
            errors = np.where(mask,result['bits'],0) != bits
            row[label] = errors.mean()
        row.update(erased=1-mask.mean(),retained=errors[mask].mean() if mask.any() else '')
        yield row


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',type=Path)
    parser.add_argument('output',type=Path)
    args = parser.parse_args()
    with args.output.open('x',newline='',encoding='utf8') as stream:
        writer = None
        for i,path in enumerate(sorted(args.folder.glob('*.wav'))):
            for rate in (30,40):
                for row in evaluate(path,rate,1101+i):
                    if writer is None:
                        writer = csv.DictWriter(stream,fieldnames=list(row))
                        writer.writeheader()
                    writer.writerow(row)
            stream.flush()
