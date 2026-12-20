"""R5/R7 paired trials. Keep the formula receiver unchanged for the baseline."""
import argparse
import csv
from decimal import Decimal
from pathlib import Path

import numpy as np
from scipy.fft import dct

from attacks import apply_attack
from config import PARAMS
from core.common import frame_audio
from core.crypto import encrypt
from core.search import band_norms, estimate_noise_power
from experiments.paper_formula import decode, embed_formula, extract_formula, indices
from experiments.run_experiments import load_wav
from experiments.run_formula_native import PROFILES
from metrics import ber


def compensate(audio, p, choice, baseline):
    """Use only receiver data. Preserve an exact fit and reject worse residuals."""
    if not choice.normalized or choice.step != 'mean':
        raise ValueError('Requires normalized mean-step profiles')
    if baseline['residual'] / p['n_bits'] < 1e-8:
        return baseline
    frames, width = frame_audio(audio, p['n_bits'])
    spectrum = dct(frames, norm='ortho', axis=1)
    power = estimate_noise_power(spectrum)
    best = baseline
    lo, hi, step = (Decimal(str(p[k])) for k in ('L1', 'L2', 'search_step'))
    for i in range(int((hi - lo) // step) + 1):
        factor = float(lo + i * step)
        low = indices(width, factor*p['f1'], factor*p['f2'], p['fs'], choice)
        mid = indices(width, factor*p['f3'], factor*p['f4'], p['fs'], choice)
        gamma = p['k'] * band_norms(spectrum[:, low], power).mean()
        if gamma <= 1e-12:
            continue
        values = band_norms(spectrum[:, mid], power)
        residual = abs(values % (gamma/2) - gamma/4).sum() / gamma
        if residual < best['residual']:
            best = dict(residual=residual, factor=factor, bits=decode(values, gamma, choice.quantizer))
    return best


def trials(path, rate, seed, profile):
    host = load_wav(path, PARAMS['fs'])
    duration = len(host) / PARAMS['fs']
    p = dict(PARAMS, n_bits=round(rate*duration))
    bits = encrypt(np.random.default_rng(seed).integers(0, 2, p['n_bits']))
    choice = PROFILES[profile]
    marked, _ = embed_formula(host, bits, p, choice)
    conditions = [('NONE', None, {}), ('RQ', 'RQ', {'bits': 8})]
    conditions += [(f'MP3_{kb}', 'MP3', dict(fs=p['fs'], bitrate=kb)) for kb in (64, 128)]
    conditions += [(f'AWGN{db}', 'AWGN', dict(snr_db=db, seed=seed)) for db in (15, 20, 25)]
    for label, attack, kwargs in conditions:
        audio = apply_attack(marked, attack, **kwargs) if attack else marked
        raw = extract_formula(audio, p, choice)
        corrected = compensate(audio, p, choice, raw)
        yield dict(source=path.name, duration=duration, bps=rate, seed=seed, k=p['k'],
                   profile=profile, attack=label, baseline=ber(bits, raw['bits']),
                   compensated=ber(bits, corrected['bits']), selected=corrected is not raw,
                   before_factor=raw['factor'], after_factor=corrected['factor'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--seeds', type=int, nargs='+', default=[711, 712, 713])
    parser.add_argument('--genre-rates', action='store_true', help='Match run_formula_common on FMA')
    args = parser.parse_args()
    files = sorted(args.folder.glob('*.wav'))
    if not files:
        parser.error('No WAV files')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x', encoding='utf-8', newline='') as stream:
        writer = None
        for path in files:
            genre = path.stem.split('_')[0]
            rate = 30 if genre in ('blues', 'classical', 'hip-hop') else 40
            for bps in ([rate] if args.genre_rates else [30, 40]):
                for profile in ('N_literal', 'N_zero_bit0'):
                    for seed in args.seeds:
                        for row in trials(path, bps, seed, profile):
                            if writer is None:
                                writer = csv.DictWriter(stream, fieldnames=list(row))
                                writer.writeheader()
                            writer.writerow(row)
            stream.flush()
            print(path.name, flush=True)
