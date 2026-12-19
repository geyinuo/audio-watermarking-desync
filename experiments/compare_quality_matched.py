"""Quality-matched sensitivity study; k differs from the paper's fixed 0.23.

Strength is selected BEFORE attacks from embedding SNR alone. This does not
establish equivalent perceptual quality (ODG). Enhanced decoding is explicitly
an extension, uses duration metadata, and never receives the target bits.
"""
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
from core.aligned_extract import align_sample_grid
from experiments.compare_strength import select_strength
from experiments.compare_temporal import rubberband, temporal_variants
from experiments.run_experiments import load_wav
from metrics import ber, snr


def evaluate(job):
    path, bps, seed, mode, max_k = job
    host = load_wav(path, 44100)
    n = round(len(host)*bps/44100)
    p = dict(PARAMS, n_bits=n, k=0.23)
    bits = encrypt(np.random.default_rng(seed).integers(0, 2, n))
    if mode == 'snr_matched':
        p['k'] = select_strength(host, bits, p, {30:25.67,40:25.39}[bps], max_k=max_k)
    marked = embed(host, bits, p)
    quality = snr(host, marked)
    def cases():
        yield 'NONE', 1., 'none', marked
        yield 'AWGN15', 1., 'numpy', apply_attack(marked, 'AWGN', snr_db=15, seed=seed)
        for engine in ('librosa', 'rubberband_smooth'):
            for attack in ('TSM', 'PSM'):
                for factor in (0.8,0.9,1.1,1.2):
                    if engine == 'librosa':
                        kw = {'fs':44100} if attack == 'PSM' else {}
                        received = apply_attack(marked, attack, factor=factor, **kw)
                    else:
                        received = rubberband(marked, attack, factor, 44100, smooth=True)
                    yield attack, factor, engine, received
    rows = []
    for attack, factor, engine, received in cases():
        baseline = extract_diagnostics(received, p)
        aligned, adjusted = align_sample_grid(received, p, len(host))
        aligned_result = extract_diagnostics(aligned, adjusted)
        enhanced = temporal_variants(aligned, adjusted)['localized']
        errors = {key:ber(bits, result['bits']) for key,result in
                  (('baseline',baseline), ('aligned',aligned_result), ('enhanced',enhanced))}
        if attack == 'NONE' and any(errors.values()):
            raise RuntimeError('clean round trip failed')
        rows.append(dict(source=path.name,bps=bps,seed=seed,mode=mode,k=p['k'],
                         snr_db=quality,peak=float(np.abs(marked).max()),max_k=max_k,attack=attack,
                         factor=factor,engine=engine,**errors))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('wav', nargs='+', type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--seeds', nargs='+', type=int, default=[71,72])
    parser.add_argument('--workers', type=int, default=3)
    parser.add_argument('--max-strength', type=float, default=0.6)
    args = parser.parse_args()
    jobs = [(p,b,s,m,args.max_strength) for p in args.wav for b in (30,40) for s in args.seeds
            for m in ('fixed_k','snr_matched')]
    apply_attack(np.zeros(4096),'TSM',factor=1.)
    with args.output.open('x',newline='',encoding='utf-8') as stream:
        writer = None
        with ThreadPoolExecutor(args.workers) as pool:
            for i, rows in enumerate(pool.map(evaluate,jobs)):
                if writer is None:
                    writer=csv.DictWriter(stream,fieldnames=list(rows[0]))
                    writer.writeheader()
                writer.writerows(rows)
                stream.flush()
                print(f'{i+1}/{len(jobs)}',flush=True)


if __name__ == '__main__':
    main()
