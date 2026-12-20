"""Build a 512-lock condition manifest for the other formula interpretations."""
import argparse
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=Path('results/native_formula_20261219'))
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--profiles', nargs='+', default=['existing', 'N_nearest'])
    parser.add_argument('--holdout-only', action='store_true')
    args = parser.parse_args()
    src = args.source.resolve()
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)

    manifest = json.loads((src / 'manifest.json').read_text(encoding='utf-8'))
    selection = json.loads(Path('data/fma_matched/selection.json').read_text(encoding='utf-8'))
    chosen = {}
    for row in selection:
        chosen.setdefault(row['genre'], row['track_id'])
    chosen_ids = set(chosen.values())

    condition = dict(name='fft512_lock1', n_fft=512, lock_phase=True)
    jobs = []
    for i, job in enumerate(manifest['jobs'], 1):
        track = int(Path(job['source']).stem.split('_')[-1])
        if job['profile'] not in args.profiles:
            continue
        if args.holdout_only and track in chosen_ids:
            continue
        for attack in ('TSM', 'PSM'):
            for factor in (.8, .9, 1.1, 1.2):
                jobs.append(dict(**job, condition=condition, attack=attack, factor=factor,
                                 reference_npz=str(src / f'reference_{i:02d}.npz')))
    spec = dict(jobs=jobs, conditions=[condition], holdout=False,
                note='Other formula interpretations under 512-point phase lock.')
    (out / 'manifest.json').write_text(json.dumps(spec, indent=2), encoding='utf-8')
    print('jobs', len(jobs))


if __name__ == '__main__':
    main()
