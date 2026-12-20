"""Plot a 2x2 summary of the 2026-12-20 optimization results."""
import csv

import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def read(path):
    return list(csv.DictReader(open(path, encoding='utf-8')))


def m(values):
    values = list(values)
    return sum(values) / len(values) if values else float('nan')


def main():
    fig, axes = plt.subplots(2, 2, figsize=(14, 10))

    # R1: fixed / search / oracle
    rows = read('results/oracle_formula_20261220/oracle_formula.csv')
    groups, fixed, search, oracle = [], [], [], []
    for profile, abbr in (('N_literal', 'Lit'), ('N_zero_bit0', 'Z0')):
        for bps in ('30', '40'):
            for attack in ('TSM', 'PSM'):
                cell = [r for r in rows if r['profile'] == profile and r['bps'] == bps
                        and r['attack'] == attack]
                groups.append(f'{abbr}-{bps}-{attack}')
                fixed.append(m(float(r['fixed_ber']) * 100 for r in cell))
                search.append(m(float(r['search_ber']) * 100 for r in cell))
                oracle.append(m(float(r['oracle_ber']) * 100 for r in cell))
    x = np.arange(len(groups))
    w = 0.27
    ax = axes[0, 0]
    ax.bar(x - w, fixed, w, label='fixed (L=1)')
    ax.bar(x, search, w, label='search')
    ax.bar(x + w, oracle, w, label='oracle (diag)')
    ax.set_xticks(x)
    ax.set_xticklabels(groups, rotation=45, ha='right', fontsize=8)
    ax.set_ylabel('BER (%)')
    ax.set_title('R1: fixed vs search vs oracle (default MATLAB attacks)')
    ax.legend(fontsize=8)
    ax.grid(axis='y', alpha=.3)

    # R2: lambda curves
    lams = ['0.0', '0.01', '0.02', '0.05', '0.1', '0.2']

    def curve(path):
        data = read(path)
        return [m(float(r['ber']) * 100 for r in data if r['lam'] == lam) for lam in lams]

    ax = axes[0, 1]
    xs = [float(v) for v in lams]
    ax.plot(xs, curve('results/search_prior_20261220/prior_sweep.csv'), 'o-', label='dev default')
    ax.plot(xs, curve('results/search_prior_dev_20261220/prior_conditions.csv'), 's-',
            label='dev conditions')
    ax.plot(xs, curve('results/search_prior_holdout_20261220/prior_conditions.csv'), '^-',
            label='holdout conditions')
    ax.set_xlabel('lambda')
    ax.set_ylabel('mean BER (%)')
    ax.set_title('R2: search prior lambda * |log L|')
    ax.legend(fontsize=8)
    ax.grid(alpha=.3)

    # R3: alignment on holdout
    rows = read('results/align_holdout_20261220/alignment_conditions.csv')
    conditions = sorted({r['condition'] for r in rows})
    base = [m(float(r['baseline_ber']) * 100 for r in rows if r['condition'] == c)
            for c in conditions]
    aligned = [m(float(r['aligned_ber']) * 100 for r in rows if r['condition'] == c)
               for c in conditions]
    x = np.arange(len(conditions))
    w = 0.35
    ax = axes[1, 0]
    ax.bar(x - w / 2, base, w, label='baseline')
    ax.bar(x + w / 2, aligned, w, label='aligned')
    ax.set_xticks(x)
    ax.set_xticklabels(conditions, rotation=20, fontsize=8)
    ax.set_ylabel('TSM BER (%)')
    ax.set_title('R3: alignment on holdout (TSM)')
    ax.legend(fontsize=8)
    ax.grid(axis='y', alpha=.3)

    # R3: long-duration TSM (N_literal, 40 bps)
    rows = read('results/native_durations_20261219/alignment_tsm.csv')
    rows = [r for r in rows if r['profile'] == 'N_literal' and r['bps'] == '40'
            and r['attack'] == 'TSM']
    durations = ['10', '30', '60', '120']

    def series(condition, column):
        return [m(float(r[column]) * 100 for r in rows
                  if r['condition'] == condition and r['duration'] == d) for d in durations]

    ax = axes[1, 1]
    ax.plot(durations, series('default', 'baseline_ber'), 'o-', label='default attack')
    ax.plot(durations, series('fft512_lock1', 'baseline_ber'), 's-', label='512 lock')
    ax.plot(durations, series('fft512_lock1', 'aligned_ber'), '^-', label='512 lock + aligned')
    ax.set_xlabel('duration (s)')
    ax.set_ylabel('TSM BER (%)')
    ax.set_title('R3: long-duration TSM (N_literal, 40 bps)')
    ax.legend(fontsize=8)
    ax.grid(alpha=.3)

    fig.tight_layout()
    fig.savefig('docs/native_optimization_20261220.png', dpi=140)
    print('saved docs/native_optimization_20261220.png')


if __name__ == '__main__':
    main()
