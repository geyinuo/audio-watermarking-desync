"""R5 paired noise extension, R4 existing-quality analysis, R6 crop audit.

Run: python -m experiments.receiver_tasks --output docs/receiver_tasks_20261220
Outputs are exclusive-created. No MATLAB or new PEAQ evaluation is performed.
"""
import argparse
import csv
import hashlib
import json
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from attacks import apply_attack
from config import PARAMS
from core.crypto import encrypt
from core.embed import embed
from core.crop_recovery import recover_crop
from experiments.paper_formula import embed_formula, extract_formula
from experiments.run_formula_native import PROFILES
from experiments.run_experiments import load_wav


def read_csv(path):
    with Path(path).open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def write_csv(path, rows):
    with Path(path).open('x', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def noise_job(task):
    path, profile, seed = task
    host = load_wav(path, 44100)
    genre = path.stem.split('_')[0]
    rate = 30 if genre in ('blues', 'classical', 'hip-hop') else 40
    p = dict(PARAMS, n_bits=round(len(host)*rate/44100))
    bits = encrypt(np.random.default_rng(seed).integers(0, 2, p['n_bits']))
    choice = PROFILES[profile]
    marked, _ = embed_formula(host, bits, p, choice)
    rows = []
    for attack, level in [('NONE', None), ('AWGN25', 25), ('AWGN20', 20), ('AWGN15', 15)]:
        received = marked if level is None else apply_attack(marked, 'AWGN', snr_db=level, seed=seed)
        base = extract_formula(received, p, choice)
        row = dict(source=path.name, genre=genre, bps=rate, duration=len(host)/44100,
                   profile=profile, seed=seed, attack=attack, n_bits=len(bits),
                   ber_baseline=float(np.mean(bits != base['bits'])), ber_compensated=None,
                   factor_baseline=base['factor'], factor_compensated=None, error='')
        try:
            comp = extract_formula(received, p, choice, noise_compensation=True)
            row.update(ber_compensated=float(np.mean(bits != comp['bits'])), factor_compensated=comp['factor'])
        except ValueError as exc:
            row['error'] = str(exc)
        rows.append(row)
    return rows


def noise(output, paths, workers, check_historical=True):
    tasks = [(p, profile, seed) for p in paths for profile in ('N_literal', 'N_zero_bit0') for seed in (711, 712)]
    rows = []
    with (output/'noise_trials.csv').open('x', newline='', encoding='utf-8') as f, ThreadPoolExecutor(workers) as pool:
        writer = None
        for i, batch in enumerate(pool.map(noise_job, tasks), 1):
            if writer is None:
                writer = csv.DictWriter(f, fieldnames=list(batch[0])); writer.writeheader()
            writer.writerows(batch); f.flush(); rows.extend(batch)
            print(f'NOISE {i}/{len(tasks)}', flush=True)
    historical = {(r['source'], r['profile'], r['attack']): r for r in read_csv('results/formula_common_durations_20261219.csv')}
    checks = [abs(r['ber_baseline']-float(historical[r['source'], r['profile'], r['attack']]['ber'])) for r in rows if r['seed']==711] if check_historical else []
    if checks and max(checks) > 1e-12:
        raise ValueError('baseline differs from historical seed 711')
    (output/'baseline_parity.json').write_text(json.dumps(dict(cases=len(checks), max_ber_difference=max(checks) if checks else None), indent=2))
    groups = defaultdict(list)
    for r in rows: groups[r['profile'], r['bps'], r['attack']].append(r)
    summary = []
    for (profile, rate, attack), rs in sorted(groups.items()):
        valid = [r for r in rs if not r['error']]
        summary.append(dict(profile=profile, bps=rate, attack=attack, cases=len(rs), failures=len(rs)-len(valid),
                            baseline_mean=np.mean([r['ber_baseline'] for r in rs]),
                            compensated_mean=np.mean([r['ber_compensated'] for r in valid]) if valid else None,
                            compensated_max=max((r['ber_compensated'] for r in valid), default=None),
                            improved=sum(r['ber_compensated']<r['ber_baseline'] for r in valid),
                            worse=sum(r['ber_compensated']>r['ber_baseline'] for r in valid)))
    write_csv(output/'noise_summary.csv', summary)


def quality(output):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    raw = read_csv('results/native_durations_20261219/trials.csv')
    unique = {}
    for r in raw:
        key = (r['source'], r['profile'])
        if key in unique:
            assert all(r[c]==unique[key][c] for c in ('snr_db', 'odg', 'bps', 'duration'))
        unique[key] = r
    embeds = json.loads(Path('results/native_durations_20261219/embeds.json').read_text(encoding='utf-8'))
    q = json.loads(Path('results/native_durations_20261219/quality.json').read_text(encoding='utf-8'))
    rows = []
    for e, score in zip(embeds, q):
        assert e['source']==score['source'] and not score['error']
        r = unique[e['source'], e['profile']]
        assert abs(float(r['odg'])-score['odg'])<1e-9
        rows.append(dict(source=e['source'], genre=e['genre'], profile=e['profile'], bps=e['bps'],
                         duration=e['duration'], snr_db=float(r['snr_db']), odg=score['odg'], self_odg=score['self_odg']))
    assert len(rows)==len(unique)==48
    write_csv(output/'quality_embeddings.csv', rows)
    by_track = defaultdict(list)
    for r in rows: by_track[r['genre'], r['profile']].append(r)
    write_csv(output/'quality_by_track.csv', [dict(genre=k[0], profile=k[1], excerpts=len(rs),
        odg_mean=np.mean([r['odg'] for r in rs]), odg_min=min(r['odg'] for r in rs),
        odg_max=max(r['odg'] for r in rs)) for k,rs in sorted(by_track.items())])
    groups = defaultdict(list)
    for r in rows: groups[r['profile'], r['bps'], r['duration']].append(r)
    write_csv(output/'quality_summary.csv', [dict(profile=k[0], bps=k[1], duration=k[2], count=len(rs),
        odg_mean=np.mean([r['odg'] for r in rs]), odg_min=min(r['odg'] for r in rs), odg_max=max(r['odg'] for r in rs),
        snr_mean=np.mean([r['snr_db'] for r in rs])) for k,rs in sorted(groups.items())])
    fig, ax = plt.subplots(figsize=(7,4))
    for profile in ('N_literal','N_zero_bit0'):
        rs = [r for r in rows if r['profile']==profile]
        ax.scatter([r['snr_db'] for r in rs], [r['odg'] for r in rs], label=profile, alpha=.75)
    ax.axhline(-.81, color='grey', ls='--', label='Paper 40 bps target')
    ax.set(xlabel='SNR (dB)', ylabel='ODG', title='FMA-full: 48 distinct embeddings')
    ax.legend(); fig.tight_layout(); fig.savefig(output/'quality_scatter.png', dpi=160); plt.close(fig)
    stats = dict(embeddings=len(rows), pearson_snr_odg=float(np.corrcoef([r['snr_db'] for r in rows], [r['odg'] for r in rows])[0,1]),
                 self_odg_min=min(r['self_odg'] for r in rows), self_odg_max=max(r['self_odg'] for r in rows),
                 note='Descriptive association only; nested excerpts and fixed k cannot identify causal effects of duration or strength. No new PEAQ run.')
    (output/'quality_checks.json').write_text(json.dumps(stats, indent=2))


def crop(output, paths):
    old = read_csv('results/crop_fma_20261219.csv')
    rows = []
    for r in old:
        n = int(r['n_bits']); erased = int(r['erasures']); retained = float(r['retained_ber'])
        worst = erased/n + (1-erased/n)*retained
        assert abs(worst-float(r['worst_case_ber']))<1e-12
        rows.append(dict(source=r['source'], bps=r['bps'], fraction=r['fraction'], refined=r['refined'],
                         retained_ber=retained, erasure_rate=erased/n, full_error_with_erasures=worst,
                         random_fill_expected_ber=(1-erased/n)*retained+erased/(2*n)))
    write_csv(output/'crop_historical_metrics.csv', rows)
    groups=defaultdict(list)
    for r in rows: groups[r['bps'],r['fraction'],r['refined']].append(r)
    write_csv(output/'crop_summary.csv', [dict(bps=k[0], fraction=k[1], refined=k[2], count=len(rs),
        **{c:np.mean([r[c] for r in rs]) for c in ('retained_ber','erasure_rate','full_error_with_erasures','random_fill_expected_ber')}) for k,rs in sorted(groups.items())])
    fresh=[]
    for path in paths:
        if not path.stem.endswith('_10s'): continue
        host=load_wav(path,44100); genre=path.stem.split('_')[0]
        rate=30 if genre in ('blues','classical','hip-hop') else 40
        p=dict(PARAMS,n_bits=round(len(host)*rate/44100))
        for seed in (711,712):
            bits=encrypt(np.random.default_rng(seed).integers(0,2,p['n_bits']))
            marked=embed(host,bits,p)
            received=apply_attack(marked,'CRP',fraction=.1,random_position=True,seed=seed)
            try:
                out=recover_crop(received,p,len(host));valid=out['valid'];errors=int(np.sum(out['bits'][valid]!=bits[valid]));erased=int(np.sum(~valid))
                fresh.append(dict(source=path.name,bps=rate,seed=seed,original_samples=len(host),
                    retained_ber=errors/int(np.sum(valid)),erasure_rate=erased/len(bits),
                    full_error_with_erasures=(errors+erased)/len(bits),error=''))
            except ValueError as exc:
                fresh.append(dict(source=path.name,bps=rate,seed=seed,original_samples=len(host),
                    retained_ber=None,erasure_rate=None,full_error_with_erasures=None,error=str(exc)))
        print('CROP',path.name,flush=True)
    write_csv(output/'crop_spotcheck.csv',fresh)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--workers',type=int,default=3)
    parser.add_argument('--input-dir',type=Path,default=Path('data/fma_durations'))
    parser.add_argument('--noise-only',action='store_true')
    args=parser.parse_args(); args.output.mkdir(parents=True,exist_ok=False)
    paths=sorted(args.input_dir.glob('*.wav'))
    if not paths: raise ValueError('No input WAV files')
    manifest=dict(extension=True,seeds=[711,712],profiles=['N_literal','N_zero_bit0'],k=PARAMS['k'],
                  inputs={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
                  note='R5 receiver-only extension; no search rule changes. R4 existing PEAQ; R6 requires original length, single deletion. BER fractions.')
    (args.output/'manifest.json').write_text(json.dumps(manifest,indent=2))
    if not args.noise_only:
        quality(args.output);crop(args.output,paths)
    noise(args.output,paths,args.workers,check_historical=args.input_dir==Path('data/fma_durations'))


if __name__=='__main__':main()
