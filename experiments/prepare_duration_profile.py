"""Prepare the existing (2N/nearest) profile on FMA-full durations for 512-lock attacks."""
import argparse
import hashlib
import json
from dataclasses import asdict
from pathlib import Path

import numpy as np
from scipy.io import savemat, wavfile
from scipy.signal import resample_poly

from config import PARAMS
from core.crypto import encrypt
from experiments.paper_formula import Interpretation, embed_formula, extract_formula
from experiments.run_experiments import load_wav
from metrics import ber, snr

PROFILES = {'existing': Interpretation()}
CONDITIONS = [dict(name='fft512_lock1', n_fft=512, lock_phase=True)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--profiles', nargs='+', default=['existing'])
    parser.add_argument('--seed', type=int, default=701)
    args = parser.parse_args()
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
                        snr_db=emb['snr_db'], original_samples=emb['original_samples']))

    spec = dict(jobs=jobs, conditions=CONDITIONS, seed=args.seed, profiles=args.profiles,
                note='existing (2N/nearest) profile on FMA-full durations, fft512_lock1 only.')
    (root / 'manifest.json').write_text(json.dumps(spec, indent=2), encoding='utf-8')
    qspec = dict(jobs=[dict(source=e['source'], index=idx,
                            reference_wav=e['reference_wav'], marked_wav=e['marked_wav'])
                       for idx, e in enumerate(embeds, 1)],
                 peaq_dir=str(Path('results/peaq_dependency/compatible').resolve()),
                 compat_dir=str(Path('experiments/matlab_compat').resolve()))
    (root / 'quality_manifest.json').write_text(json.dumps(qspec, indent=2), encoding='utf-8')
    (root / 'embeds.json').write_text(json.dumps(embeds, indent=2), encoding='utf-8')
    print(f'prepared {len(embeds)} embeds, {len(jobs)} attack jobs')


if __name__ == '__main__':
    main()
