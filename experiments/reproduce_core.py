"""Paired paper-method evaluation; oracle frequencies are diagnostics only.

No parameter fitting and no optional recovery extensions. Outputs include raw
rows, input/code hashes, environment versions and per-track aggregation.
"""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
import importlib.metadata
import json
from pathlib import Path
import platform
import subprocess

import numpy as np
from scipy.fft import dct

from attacks import apply_attack
from config import PARAMS
from core.common import frame_audio
from core.crypto import encrypt, decrypt
from core.embed import embed
from core.extract import extract_diagnostics
from core.search import scaling_residuals
from experiments.run_experiments import load_wav
from metrics import ber, snr


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def corr(a, b):
    if np.std(a) == 0 or np.std(b) == 0:
        return None
    return float(np.corrcoef(a, b)[0, 1])


def cases(marked, seed, k):
    yield 'NONE', 1., marked
    # PCM16 is an explicit separate round trip, not silently applied to attacks.
    pcm = np.clip(np.rint(marked * 32768), -32768, 32767) / 32768
    yield 'PCM16', 1., pcm
    for attack in ('PSM', 'TSM'):
        for factor in (0.8, 0.9, 1.1, 1.2):
            kw = {'fs': 44100} if attack == 'PSM' else {}
            yield attack, factor, apply_attack(marked, attack, factor=factor, **kw)
    if k == 0.23:
        settings = [('AM08', 'AM', dict(gain=0.8)),
                    ('AM12', 'AM', dict(gain=1.2)),
                    ('AWGN15', 'AWGN', dict(snr_db=15, seed=seed)),
                    ('AWGN20', 'AWGN', dict(snr_db=20, seed=seed)),
                    ('AWGN25', 'AWGN', dict(snr_db=25, seed=seed)),
                    ('LPF', 'LPF', dict(fs=44100, cutoff=8000)),
                    ('MF', 'MF', dict(window=3)),
                    ('RS', 'RS', dict(fs=44100, target_fs=22050)),
                    ('RQ', 'RQ', dict(bits=8)),
                    ('MP3_64', 'MP3', dict(fs=44100, bitrate=64)),
                    ('MP3_128', 'MP3', dict(fs=44100, bitrate=128)),
                    ('JIT', 'JIT', dict(interval=100, seed=seed)),
                    ('CRP10', 'CRP', dict(fraction=0.1, random_position=True, seed=seed))]
        for label, attack, kw in settings:
            yield label, 1., apply_attack(marked, attack, **kw)


def evaluate(job, output):
    path, bps, k, seed = job
    host = load_wav(path, 44100)
    n = round(len(host) / 44100 * bps)
    params = dict(PARAMS, n_bits=n, k=k)
    bits = np.random.default_rng(seed).integers(0, 2, n)
    cipher = encrypt(bits)
    marked = embed(host, cipher, params)
    reference = extract_diagnostics(marked, params, False)
    rows = []
    for name, factor, received in cases(marked, seed, k):
        fixed = extract_diagnostics(received, params, False)
        searched = extract_diagnostics(received, params)
        expected = factor if name == 'PSM' else 1.
        oracle = extract_diagnostics(received, params, diagnostic_factor=expected)
        row = dict(source=path.name, bps=bps, k=k, seed=seed, attack=name,
                   factor=factor, bits=n, samples=len(received), snr_db=snr(host, marked),
                   peak=float(np.max(np.abs(marked))),
                   outside_pcm=int(np.count_nonzero((marked < -1) | (marked >= 1))),
                   estimated_factor=searched['estimated_factor'],
                   frequency_error=abs(searched['estimated_factor'] - expected),
                   fixed_ber=ber(bits, decrypt(fixed['bits'])),
                   search_ber=ber(bits, decrypt(searched['bits'])),
                   oracle_ber=ber(bits, decrypt(oracle['bits'])),
                   fixed_corr=corr(reference['features'], fixed['features']),
                   search_corr=corr(reference['features'], searched['features']),
                   oracle_corr=corr(reference['features'], oracle['features']),
                   gamma_ratio=searched['gamma']/reference['gamma'])
        if name == 'NONE' and (row['fixed_ber'] or row['search_ber']):
            raise RuntimeError(f'Clean round trip failed: {row}')
        rows.append(row)
        if path.stem == 'brahms' and bps == 30 and seed == 42 and name == 'PSM' and factor == 1.2:
            folder = output / f'example_k{k}'
            folder.mkdir()
            frames, width = frame_audio(received, n)
            profile = scaling_residuals(dct(frames, norm='ortho', axis=1), width, params)
            write_csv(folder/'residuals.csv', profile)
            np.savez_compressed(folder/'features.npz', reference_features=reference['features'],
                                fixed_features=fixed['features'], searched_features=searched['features'],
                                true_factor=np.array(expected), estimated_factor=np.array(searched['estimated_factor']))
            from scipy.io import wavfile
            for label, audio in [('host', host), ('marked', marked), ('attacked', received)]:
                wavfile.write(folder/f'{label}.wav', 44100, audio.astype(np.float32))
            (folder/'case.json').write_text(json.dumps(dict(params=params, result=row,
                    bits=bits.tolist(), encrypted_bits=cipher.tolist()), indent=2), encoding='utf-8')
    return rows


def write_csv(path, rows):
    with Path(path).open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def summarize(rows, output):
    fields = ('fixed_ber', 'search_ber', 'oracle_ber', 'fixed_corr', 'search_corr',
              'frequency_error', 'snr_db')
    groups = defaultdict(list)
    for row in rows:
        groups[(row['k'], row['bps'], row['attack'])].append(row)
    summary = []
    for (k, bps, attack), selected in sorted(groups.items()):
        tracks = sorted({r['source'] for r in selected})
        item = dict(k=k, bps=bps, attack=attack, conditions=len(selected), tracks=len(tracks))
        for field in fields:
            means = [np.mean([r[field] for r in selected if r['source']==s and r[field] is not None]) for s in tracks]
            item[field] = float(np.mean(means))
        summary.append(item)
    write_csv(output/'summary.csv', summary)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 2, figsize=(11, 4), sharey=True)
    for ax, k in zip(axes, (0.15, 0.23)):
        chosen = [r for r in summary if r['k']==k and r['attack'] in ('PSM', 'TSM')]
        positions = np.arange(len(chosen))
        for offset, field, label in [(-.25,'fixed_ber','Fixed band'), (0,'search_ber','Residual search'),(.25,'oracle_ber','Known frequency (diagnostic)')]:
            ax.bar(positions+offset, [100*r[field] for r in chosen], width=.25, label=label)
        ax.set_xticks(positions, [f"{r['attack']} {r['bps']}bps" for r in chosen])
        ax.set_title(f'k={k}'); ax.set_ylabel('BER (%)'); ax.grid(axis='y', alpha=.2)
    axes[0].legend(fontsize=8)
    fig.suptitle('Substitute music; librosa attacks; equal weight per track')
    fig.tight_layout(); fig.savefig(output/'comparison.png', dpi=160); plt.close(fig)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('wav', type=Path, nargs='+')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--seeds', type=int, nargs='+', default=[42,43,44])
    parser.add_argument('--workers', type=int, default=3)
    args = parser.parse_args()
    if args.workers < 1 or len(set(args.seeds)) != len(args.seeds) or len({p.name for p in args.wav}) != len(args.wav):
        parser.error('Positive workers and unique seeds/input names required')
    args.output.mkdir(parents=True, exist_ok=False)
    code = [Path('config.py'), *Path('core').glob('*.py'), *Path('attacks').glob('*.py'), Path(__file__)]
    jobs = [(path, rate, k, seed) for path in args.wav for rate in (30,40) for k in (.15,.23) for seed in args.seeds]
    manifest = dict(python=platform.python_version(), params=PARAMS, jobs=len(jobs), seeds=args.seeds,
                    inputs={str(p):digest(p) for p in args.wav}, code={str(p):digest(p) for p in code},
                    dependencies={p:importlib.metadata.version(p) for p in ('numpy','scipy','librosa','soundfile','imageio-ffmpeg')},
                    revision=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
                    working_tree=subprocess.check_output(['git','status','--porcelain'],text=True).strip(),
                    assumptions='2N mapping; mean Gamma; nearest positive QIM; Eq28 normalized; encrypted; float attack pipeline; PCM16 separate',
                    scope='Substitute music, not original Table I; known frequency is diagnostic only', complete=False)
    manifest_path=args.output/'manifest.json'
    manifest_path.write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    apply_attack(np.zeros(4096), 'TSM', factor=1.)
    rows=[]
    with (args.output/'trials.csv').open('w',newline='',encoding='utf-8') as stream:
        writer=None
        with ThreadPoolExecutor(args.workers) as pool:
            for index, result in enumerate(pool.map(lambda job:evaluate(job,args.output),jobs),1):
                if writer is None:
                    writer=csv.DictWriter(stream,fieldnames=list(result[0]));writer.writeheader()
                writer.writerows(result);stream.flush();rows.extend(result)
                print(f'{index}/{len(jobs)} jobs; {len(rows)} conditions',flush=True)
    summarize(rows,args.output)
    manifest.update(complete=True,conditions=len(rows))
    manifest_path.write_text(json.dumps(manifest,indent=2),encoding='utf-8')


if __name__ == '__main__':
    main()
