"""Validate the teammate baseline and publish separate R4-R7 evidence tables."""
import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean


def read(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def write(path, rows):
    with path.open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def group(rows, *fields):
    groups = defaultdict(list)
    for row in rows:
        groups[tuple(row[f] for f in fields)].append(row)
    return groups


def check_inputs(root):
    for folder, count in [('fma_durations', 24), ('fma_matched', 12)]:
        directory = root/'data'/folder
        tracks = json.loads((directory/'inputs.json').read_text(encoding='utf8'))['tracks']
        if len(set(t['wav'] for t in tracks)) != count:
            raise ValueError('Incomplete input manifest')
        for t in tracks:
            path = directory / Path(t['wav']).name
            if hashlib.sha256(path.read_bytes()).hexdigest() != t['wav_sha256']:
                raise ValueError(f'Audio mismatch: {path}')


def quality(root):
    directory = root/'native_durations_20261219'
    records = json.loads((directory/'quality.json').read_text(encoding='utf8'))
    trials = group(read(directory/'trials.csv'), 'source', 'profile')
    rows = []
    for (source, profile), items in sorted(trials.items()):
        if len(items) != 16 or len(group(items, 'condition', 'attack', 'factor')) != 16:
            raise ValueError('Expected 16 attack conditions per embedding')
        if len(group(items, 'snr_db', 'odg', 'bps', 'duration')) != 1:
            raise ValueError('Inconsistent quality metadata')
        rows.append({k: items[0][k] for k in ('source','genre','profile','duration','bps','snr_db','odg')})
    expected = Counter((x['source'], float(x['odg'])) for x in records if not x['error'])
    if len(rows) != 48 or Counter((x['source'], float(x['odg'])) for x in rows) != expected:
        raise ValueError('Quality records do not match')
    return rows


def noise(root, rows):
    fields = ('source','profile','bps','seed','attack')
    ref = group(read(root/'formula_common_durations_20261219.csv'), *fields)
    if len(rows) != 1008 or len(group(rows, *fields)) != 1008:
        raise ValueError('Incomplete noise trials')
    for row in rows:
        if row['seed'] == '711':
            original, = ref[tuple(row[k] for k in fields)]
            if float(original['ber']) != float(row['baseline']):
                raise ValueError(f'BER mismatch: {row}')
    summary = []
    for (profile, bps, attack), items in sorted(group(rows,'profile','bps','attack').items()):
        seeds = group(items, 'seed')
        if set(seeds) != {('711',), ('712',), ('713',)} or any(len(s)!=12 for s in seeds.values()):
            raise ValueError('Unbalanced seeds')
        values = [100*mean(float(x['compensated']) for x in s) for s in seeds.values()]
        diff = [float(x['baseline'])-float(x['compensated']) for x in items]
        summary.append(dict(profile=profile, bps=bps, attack=attack, n=len(items),
                            before_pct=100*mean(float(x['baseline']) for x in items),
                            after_pct=mean(values), seed_min_pct=min(values), seed_max_pct=max(values),
                            better=sum(d>0 for d in diff), worse=sum(d<0 for d in diff)))
    return summary


def crop(root, rows):
    ref = group([x for x in read(root/'crop_fma_20261219.csv')
                 if x['refined']=='True' and float(x['fraction'])==.1], 'source','bps','seed')
    if len(rows)!=360 or len(group(rows,'source','bps','seed','position'))!=360:
        raise ValueError('Incomplete position trials')
    for x in rows:
        if x['position']=='random' and x['seed']=='601':
            original, = ref[x['source'],x['bps'],x['seed']]
            if any(x[k]!=original[k] for k in ('erasures','retained_ber','n_bits')):
                raise ValueError(f'Crop mismatch: {x}')
    out = []
    for (pos,), items in sorted(group(rows, 'position').items()):
        valid = [x for x in items if x['retained_ber']]
        # Diagnostic only: threshold selected after inspecting first six recordings.
        flag = [x for x in items if not x['residual'] or float(x['residual']) >= .001]
        out.append(dict(position=pos, n=len(items),
                        baseline_pct=100*mean(float(x['baseline']) for x in items),
                        zero_fill_pct=100*mean(float(x['full_zero_fill']) for x in items),
                        retained_pct=100*mean(float(x['retained_ber']) for x in valid) if valid else '',
                        erased_pct=100*mean(int(x['erasures'])/int(x['n_bits']) for x in items),
                        ambiguous=len(items)-len(valid), flagged=len(flag)))
    return out


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('bundle', 'noise_csv', 'crop_csv', 'output'):
        parser.add_argument(arg, type=Path)
    args = parser.parse_args()
    check_inputs(args.bundle)
    root = args.bundle/'results'
    tables = {'quality': quality(root), 'noise': noise(root, read(args.noise_csv)),
              'crop': crop(root, read(args.crop_csv))}
    args.output.mkdir(parents=True, exist_ok=True)
    for name, rows in tables.items():
        write(args.output/(name+'.csv'), rows)
