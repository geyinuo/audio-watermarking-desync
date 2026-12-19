"""Paired audit of paper index, quantizer and search-grid interpretations.

No attack factor or watermark is passed to candidate selection. Every step
uses the same received waveform; formula interpretations remain explicit.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from pathlib import Path
import numpy as np
from scipy.fft import dct
from attacks import apply_attack
from config import PARAMS
from core.common import frame_audio, band_indices
from core.crypto import encrypt
from core.embed import embed
from core.extract import decode_qim
from core.search import scaling_residuals
from experiments.compare_temporal import rubberband
from experiments.run_experiments import load_wav
from metrics import ber, snr


def decode_profiles(audio, params):
    frames, width = frame_audio(audio, params['n_bits'])
    spectrum = dct(frames, norm='ortho', axis=1)
    profile = scaling_residuals(spectrum, width, params)
    for step in (0.02, 0.1):
        candidates = [row for i, row in enumerate(profile) if step == 0.02 or i % 5 == 0]
        selected = min(candidates, key=lambda row: row['residual'])
        factor, gamma = selected['factor'], selected['gamma']
        start, stop = band_indices(width, factor*params['f3'], factor*params['f4'], params['fs'])
        values = np.linalg.norm(spectrum[:, start:stop], axis=1)
        bits = np.array([decode_qim(v, gamma) for v in values])
        yield step, factor, bits


def evaluate(job):
    path, rate, seed, mapping, mode = job
    host = load_wav(path, 44100)
    n = round(len(host)*rate/44100)
    bits = encrypt(np.random.default_rng(seed).integers(0, 2, n))
    p = dict(PARAMS, n_bits=n, k=0.23, embedding_quantizer=mode)
    if mapping == 'N':
        for key in ('f1', 'f2', 'f3', 'f4'):
            p[key] /= 2
    marked = embed(host, bits, p)
    quality = snr(host, marked)
    def cases():
        yield 'NONE', 1., 'none', marked
        yield 'AWGN15', 1., 'numpy', apply_attack(marked, 'AWGN', snr_db=15, seed=seed)
        for engine in ('librosa', 'rubberband_smooth'):
            for name in ('PSM', 'TSM'):
                for factor in (0.8, 0.9, 1.1, 1.2):
                    if engine == 'rubberband_smooth':
                        received = rubberband(marked, name, factor, 44100, smooth=True)
                    else:
                        kw = {'fs': 44100} if name == 'PSM' else {}
                        received = apply_attack(marked, name, factor=factor, **kw)
                    yield name, factor, engine, received
    rows = []
    for name, factor, engine, received in cases():
        for step, estimated, decoded in decode_profiles(received, p):
            error = ber(bits, decoded)
            if name == 'NONE' and error:
                raise RuntimeError('clean extraction failed')
            rows.append(dict(source=path.name, bps=rate, seed=seed, mapping=mapping,
                             quantizer=mode, step=step, attack=name, factor=factor,
                             engine=engine, estimated_factor=estimated, ber=error,
                             snr_db=quality, peak=float(np.abs(marked).max())))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('wav', nargs='+', type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--seeds', type=int, nargs='+', default=[42])
    parser.add_argument('--workers', type=int, default=3)
    args = parser.parse_args()
    jobs = [(path, rate, seed, mapping, mode) for path in args.wav for rate in (30,40)
            for seed in args.seeds for mapping in ('2N', 'N')
            for mode in ('nearest', 'rounded_positive')]
    apply_attack(np.zeros(4096), 'TSM', factor=1.)
    with args.output.open('x', newline='', encoding='utf-8') as stream:
        writer = None
        with ThreadPoolExecutor(args.workers) as pool:
            for index, rows in enumerate(pool.map(evaluate, jobs)):
                if writer is None:
                    writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
                    writer.writeheader()
                writer.writerows(rows)
                stream.flush()
                print(f'{index+1}/{len(jobs)} {rows[0]["source"]}', flush=True)


if __name__ == '__main__':
    main()
