"""Experiment A: duration generalization of the phase-lock clue.

Embeds the two quality-close interpretations (N_literal, N_zero_bit0) into the
24 FMA-full excerpts (10/30/60/120 s), then prepares two MATLAB manifests:
  - manifest.json        : native TSM/PSM attacks under 'default' and 'fft512_lock1'
  - quality_manifest.json: PEAQ ODG for each embedding (separate slow pass)

MATLAB is invoked externally (not from this script) because it requires full
filesystem access that the confined sandbox denies at startup. Decoding runs
serially (multiprocessing pipes are blocked by the sandbox).
"""
import argparse
import csv
import hashlib
import json
from dataclasses import asdict
from pathlib import Path

import numpy as np
from scipy.io import savemat, loadmat, wavfile
from scipy.signal import resample_poly

from config import PARAMS
from core.crypto import encrypt
from experiments.paper_formula import Interpretation, embed_formula, extract_formula
from experiments.run_experiments import load_wav
from metrics import ber, snr

PROFILES = {
    'N_literal': Interpretation(mapping='N', endpoints='matlab', quantizer='literal'),
    'N_zero_bit0': Interpretation(mapping='N', endpoints='matlab', quantizer='zero_bit0'),
}

CONDITIONS = [
    dict(name='default', is_default=True),
    dict(name='fft512_lock1', n_fft=512, lock_phase=True),
]


def prepare(args):
    root = args.output.resolve()
    root.mkdir(parents=True, exist_ok=False)
    info = json.loads(Path('data/fma_durations/inputs.json').read_text(encoding='utf-8'))
    embeds = []
    for track in info['tracks']:
        path = Path('data/fma_durations') / track['wav']
        genre = track['genre'].lower()
        rate = 30 if genre in ('blues', 'classical', 'hip-hop') else 40
        host = load_wav(path, 44100)
        p = dict(PARAMS, n_bits=round(len(host) * rate / 44100))
        bits = encrypt(np.random.default_rng(args.seed).integers(0, 2, p['n_bits']))
        reference = resample_poly(host, 160, 147).astype(np.float32)
        for profile in args.profiles:
            choice = PROFILES[profile]
            marked, meta = embed_formula(host, bits, p, choice)
            clean = extract_formula(marked, p, choice)
            if ber(bits, clean['bits']):
                raise ValueError('clean decode failed')
            i = len(embeds) + 1
            input_path = root / f'input_{i:02d}.mat'
            savemat(input_path, dict(marked=marked[:, None]), do_compression=True)
            np.savez_compressed(root / f'reference_{i:02d}.npz', bits=bits)
            ref_path = root / f'reference_{i:02d}.wav'
            test_path = root / f'marked_{i:02d}.wav'
            wavfile.write(ref_path, 48000, reference)
            wavfile.write(test_path, 48000, resample_poly(marked, 160, 147).astype(np.float32))
            embeds.append(dict(
                source=track['wav'], genre=genre, bps=rate, duration=track['seconds'],
                seed=args.seed, profile=profile,
                source_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                original_samples=len(host), params=p, interpretation=asdict(choice),
                snr_db=snr(host, marked), negative_targets=meta['negative_targets'],
                input_mat=str(input_path), reference_wav=str(ref_path), marked_wav=str(test_path)))

    jobs = []
    for idx, emb in enumerate(embeds, 1):
        for attack in ('TSM', 'PSM'):
            for factor in (.8, .9, 1.1, 1.2):
                for cond in CONDITIONS:
                    jobs.append(dict(
                        index=idx, source=emb['source'], genre=emb['genre'], bps=emb['bps'],
                        duration=emb['duration'], profile=emb['profile'],
                        condition=cond, attack=attack, factor=factor,
                        input_mat=emb['input_mat'],
                        reference_npz=str(root / f'reference_{idx:02d}.npz'),
                        params=emb['params'], interpretation=emb['interpretation'],
                        snr_db=emb['snr_db']))

    spec = dict(jobs=jobs, conditions=CONDITIONS, seed=args.seed, profiles=args.profiles,
                note='Experiment A: duration generalization of the phase-lock clue. '
                     'Default MATLAB stretchAudio/shiftPitch vs 512-point sqrt-Hann + phase lock. '
                     'Nested excerpts from six recordings; author Table I tracks unavailable.')
    (root / 'manifest.json').write_text(json.dumps(spec, indent=2), encoding='utf-8')
    qspec = dict(jobs=[dict(source=e['source'], index=idx,
                            reference_wav=e['reference_wav'], marked_wav=e['marked_wav'])
                       for idx, e in enumerate(embeds, 1)],
                 peaq_dir=str(Path('results/peaq_dependency/compatible').resolve()),
                 compat_dir=str(Path('experiments/matlab_compat').resolve()))
    (root / 'quality_manifest.json').write_text(json.dumps(qspec, indent=2), encoding='utf-8')
    (root / 'embeds.json').write_text(json.dumps(embeds, indent=2), encoding='utf-8')
    print(f'prepared {len(embeds)} embeds, {len(jobs)} attack jobs')


def collect(args):
    root = args.output.resolve()
    spec = json.loads((root / 'manifest.json').read_text(encoding='utf-8'))
    quality = {}
    qpath = root / 'quality.json'
    if qpath.exists():
        q = json.loads(qpath.read_text(encoding='utf-8'))
        if isinstance(q, dict):
            q = [q]
        quality = {i + 1: q[i].get('odg') for i in range(len(q))}
    with (root / 'trials.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = None
        for i, job in enumerate(spec['jobs'], 1):
            received = loadmat(root / f'case_{i:03d}.mat')['received'].ravel()
            with np.load(job['reference_npz']) as data:
                bits = data['bits']
            choice = Interpretation(**job['interpretation'])
            result = extract_formula(received, job['params'], choice)
            row = dict(source=job['source'], genre=job['genre'], bps=job['bps'],
                       duration=job['duration'], profile=job['profile'],
                       condition=job['condition']['name'], attack=job['attack'],
                       factor=job['factor'], ber=ber(bits, result['bits']),
                       estimated_factor=result['factor'], snr_db=job['snr_db'],
                       odg=quality.get(job['index']))
            if writer is None:
                writer = csv.DictWriter(stream, fieldnames=row)
                writer.writeheader()
            writer.writerow(row)
            if i % 128 == 0:
                print(f'DECODED {i}/{len(spec["jobs"])}', flush=True)
        stream.flush()
    print(f'decoded {len(spec["jobs"])} rows', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=('prepare', 'collect'))
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--profiles', nargs='+', choices=list(PROFILES),
                        default=['N_literal', 'N_zero_bit0'])
    parser.add_argument('--seed', type=int, default=701)
    args = parser.parse_args()
    if args.mode == 'prepare':
        prepare(args)
    else:
        collect(args)


if __name__ == '__main__':
    main()
