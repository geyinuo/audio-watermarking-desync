"""Compare fixed and normalized search on the same saved MATLAB attacks."""
import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path, PureWindowsPath
from statistics import mean

import numpy as np
from scipy.io import loadmat

from experiments.paper_formula import Interpretation, extract_formula
from metrics import ber


def cases(root, jobs):
    for i, job in enumerate(jobs, 1):
        if 'condition' in job:
            ref = PureWindowsPath(job['reference_npz'])
            # Never follow absolute paths from a teammate's machine.
            parent = root if 'duration' in job else root.parent / 'native_formula_20261219'
            yield job, root / f'case_{i:03d}.mat', parent / ref.name
        else:
            for attack in ('TSM', 'PSM'):
                for f, factor in enumerate((.8, .9, 1.1, 1.2), 1):
                    yield (dict(job, attack=attack, factor=factor),
                           root / f'job_{i:02d}_{attack}_{f}.mat', root / f'reference_{i:02d}.npz')


def key(row):
    condition = row.get('condition', 'default')
    if isinstance(condition, dict):
        condition = condition['name']
    return (row['source'], int(row['bps']), row['profile'], condition,
            float(row.get('duration', 10)), row['attack'], float(row['factor']))


def compare(root):
    spec = json.loads((root / 'manifest.json').read_text(encoding='utf-8'))
    trials = {}
    with (root / 'trials.csv').open(encoding='utf-8-sig', newline='') as stream:
        for row in csv.DictReader(stream):
            if row.get('normalized', 'True') == 'False':
                continue
            if row.get('normalized', 'True') != 'True' or key(row) in trials:
                raise ValueError(f'Invalid or duplicate trial: {key(row)}')
            trials[key(row)] = row
    rows = []
    for job, path, ref in cases(root, spec['jobs']):
        trial = trials.pop(key(job))
        if 'seed' in trial and int(trial['seed']) != job['seed']:
            raise ValueError(f'Seed mismatch: {path}')
        choice = Interpretation(**job['interpretation'])
        if not choice.normalized:
            raise ValueError(f'Expected normalized search: {path}')
        audio = loadmat(path, variable_names=['received'])['received'].ravel()
        with np.load(ref, allow_pickle=False) as data:
            bits = data['bits'].ravel()
        if bits.size != job['params']['n_bits'] or not np.isin(bits, [0, 1]).all():
            raise ValueError(f'Invalid reference: {ref}')
        fixed = extract_formula(audio, job['params'], choice, search=False)
        rows.append(dict(trial, batch=root.name, case=path.name, reference=ref.name,
                         duration=job.get('duration', 10), condition=trial.get('condition', 'default'),
                         seed=job.get('seed', spec.get('seed')), k=job['params']['k'],
                         fixed_ber=ber(bits, fixed['bits']), search_ber=float(trial['ber'])))
    if trials or not rows:
        raise ValueError('Manifest and trials do not match')
    return rows


def summarize(rows):
    groups = defaultdict(list)
    fields = ('batch', 'profile', 'bps', 'k', 'seed', 'duration', 'condition', 'attack')
    for row in rows:
        target = float(row['factor']) if row['attack'] == 'PSM' else 1.
        error = abs(float(row['estimated_factor']) - target)
        row.update(target_factor=target, factor_error=error, exact_hit=int(error < 1e-8))
        groups[tuple(row[f] for f in fields)].append(row)
    summary = []
    for group, items in sorted(groups.items()):
        fixed = mean(float(r['fixed_ber']) for r in items)
        search = mean(float(r['search_ber']) for r in items)
        summary.append(dict(zip(fields, group), n=len(items), fixed_pct=100*fixed,
                            search_pct=100*search, gain_pp=100*(fixed-search),
                            exact_pct=100*mean(r['exact_hit'] for r in items),
                            mean_abs_error=mean(r['factor_error'] for r in items)))
    return summary


def write(root, rows):
    summary = summarize(rows)
    root.mkdir(parents=True, exist_ok=True)
    for name, table in [('fixed_search', rows), ('fixed_search_summary', summary)]:
        with (root / (name + '.csv')).open('w', encoding='utf-8', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=list(table[0]))
            writer.writeheader()
            writer.writerows(table)
    from matplotlib.figure import Figure
    fig = Figure(figsize=(12, 1.5 + .34*len(summary)), layout='constrained')
    ax = fig.subplots()
    y = np.arange(len(summary))
    for shift, field, label in [(-.18, 'fixed_pct', 'Fixed'), (.18, 'search_pct', 'Search')]:
        ax.barh(y + shift, [r[field] for r in summary], height=.35, label=label)
    ax.set_yticks(y, ['{profile}  k={k} seed={seed}  {bps} bps  {duration}s  {condition}  {attack}'.format(**r)
                      for r in summary])
    ax.invert_yaxis()
    ax.set_xlabel('Mean BER (%)  |  lower is better')
    ax.set_title(rows[0]['batch'], loc='left')
    ax.legend(loc='lower right', bbox_to_anchor=(1, 1), ncol=2)
    fig.savefig(root / 'fixed_vs_search.png', dpi=160)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('roots', type=Path, nargs='+')
    for folder in parser.parse_args().roots:
        paired = compare(folder)
        write(folder, paired)
        print(folder, len(paired), 'pairs')
