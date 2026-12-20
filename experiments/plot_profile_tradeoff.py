"""Plot the robustness-vs-quality trade-off of the four formula interpretations.

Uses holdout tracks under the 512-point lock condition (search, lambda=0) and
the PEAQ ODG of the same embeddings.
"""
import csv
import json
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt


def read(path):
    return list(csv.DictReader(open(path, encoding='utf-8')))


def mean(values):
    values = list(values)
    return sum(values) / len(values) if values else float('nan')


def main():
    selection = json.loads(Path('data/fma_matched/selection.json').read_text(encoding='utf-8'))
    chosen = {}
    for row in selection:
        chosen.setdefault(row['genre'], row['track_id'])
    chosen = set(chosen.values())

    manifest = json.loads(Path('results/native_formula_20261219/manifest.json').read_text(encoding='utf-8'))
    quality = json.loads(Path('results/native_formula_20261219/quality.json').read_text(encoding='utf-8'))

    def track(source):
        return int(source.split('_')[-1].split('.')[0])

    odg = {}
    for job, q in zip(manifest['jobs'], quality):
        if track(job['source']) in chosen:
            continue
        odg.setdefault((job['profile'], str(job['bps'])), []).append(float(q['odg']))

    other = read('results/conditions_other_profiles_20261220/prior_conditions.csv')
    nprofile = read('results/search_prior_holdout_20261220/prior_conditions.csv')

    points = []
    for profile in ('existing', 'N_nearest', 'N_literal', 'N_zero_bit0'):
        for bps in ('30', '40'):
            if profile in ('existing', 'N_nearest'):
                rows = [r for r in other if r['profile'] == profile and r['bps'] == bps
                        and r['lam'] == '0.0' and r['condition'] == 'fft512_lock1'
                        and track(r['source']) not in chosen]
            else:
                rows = [r for r in nprofile if r['profile'] == profile and r['bps'] == bps
                        and r['lam'] == '0.0' and r['condition'] == 'fft512_lock1']
            ber = mean(float(r['ber']) * 100 for r in rows)
            points.append((profile, bps, mean(odg[(profile, bps)]), ber))

    fig, ax = plt.subplots(figsize=(8, 6))
    colors = {'existing': 'tab:red', 'N_nearest': 'tab:orange',
              'N_literal': 'tab:blue', 'N_zero_bit0': 'tab:green'}
    for profile, bps, odg_value, ber_value in points:
        ax.scatter(odg_value, ber_value, s=90, color=colors[profile],
                   marker='o' if bps == '30' else 's', edgecolor='black', zorder=3)
        ax.annotate(f'{profile}-{bps}', (odg_value, ber_value), textcoords='offset points',
                    xytext=(6, 4), fontsize=8)
    ax.axvspan(-0.81, -0.75, color='gray', alpha=.2, label='paper ODG target (−0.81/−0.75)')
    ax.axhspan(2.295, 2.605, color='purple', alpha=.08, label='paper BER target (mean TSM/PSM)')
    ax.set_xlabel('ODG (higher = better)')
    ax.set_ylabel('Holdout mean BER under 512-lock, % (lower = better)')
    ax.set_title('Interpretation trade-off: robustness vs quality')
    ax.grid(alpha=.3)
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig('docs/profile_tradeoff_20261220.png', dpi=150)
    print('points:')
    for p in points:
        print(p)
    print('saved docs/profile_tradeoff_20261220.png')


if __name__ == '__main__':
    main()
