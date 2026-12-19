"""Summarize holdout phase-lock validation vs MATLAB-default, and update trial parity."""
import csv
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path('results/native_conditions_holdout_20261219')
SRC = Path('results/native_formula_20261219')

selection = json.loads((Path('data/fma_matched/selection.json')).read_text(encoding='utf-8'))
chosen = {}
for r in selection:
    chosen.setdefault(r['genre'], r['track_id'])
ids = set(chosen.values())

# holdout trials (fraction BER)
rows = list(csv.DictReader((ROOT / 'trials.csv').open(encoding='utf-8')))
# default trials from source, normalized=True only
def_trials = [r for r in csv.DictReader((SRC / 'trials.csv').open(encoding='utf-8')) if r['normalized'] == 'True']


def track_of(source):
    return int(source.split('_')[-1].split('.')[0])


def agg(pairs, keyfn):
    d = defaultdict(list)
    for r in pairs:
        d[keyfn(r)].append(float(r['ber']) * 100)
    return {k: sum(v) / len(v) for k, v in d.items()}


# holdout aggregate
profiles = ['N_literal', 'N_zero_bit0']
conds = ['default', 'fft256_lock0', 'fft512_lock0', 'fft512_lock1', 'fft1024_lock1']

print('=== HOLD-OUT mean BER % (profile x bps x attack) ===')
print('profile bps | ' + ' | '.join(f'{c:>12}' for c in conds))
print('-' * 90)
for profile in profiles:
    for bps in ('30', '40'):
        line = f'{profile:12} {bps:>3} |'
        for cond in conds:
            if cond == 'default':
                pairs = [r for r in def_trials if r['profile'] == profile and r['bps'] == bps and track_of(r['source']) not in ids]
            else:
                pairs = [r for r in rows if r['profile'] == profile and r['bps'] == bps and r['condition'] == cond]
            pairs = [r for r in pairs if r['attack'] in ('TSM', 'PSM')]
            mean = sum(float(r['ber']) * 100 for r in pairs) / len(pairs) if pairs else float('nan')
            line += f'{mean:>13.2f}'
        print(line)
print()

# split TSM vs PSM for the key comparison (default vs fft512_lock1)
print('=== key pair: default vs fft512_lock1 (TSM / PSM) ===')
for profile in profiles:
    for bps in ('30', '40'):
        def_tsm = [float(r['ber'])*100 for r in def_trials if r['profile']==profile and r['bps']==bps and track_of(r['source']) not in ids and r['attack']=='TSM']
        def_psm = [float(r['ber'])*100 for r in def_trials if r['profile']==profile and r['bps']==bps and track_of(r['source']) not in ids and r['attack']=='PSM']
        lk_tsm = [float(r['ber'])*100 for r in rows if r['profile']==profile and r['bps']==bps and r['condition']=='fft512_lock1' and r['attack']=='TSM']
        lk_psm = [float(r['ber'])*100 for r in rows if r['profile']==profile and r['bps']==bps and r['condition']=='fft512_lock1' and r['attack']=='PSM']
        d_tsm = sum(def_tsm)/len(def_tsm); d_psm = sum(def_psm)/len(def_psm)
        l_tsm = sum(lk_tsm)/len(lk_tsm); l_psm = sum(lk_psm)/len(lk_psm)
        print(f'{profile:12} {bps:>3}  default TSM {d_tsm:6.2f} -> lock512 {l_tsm:6.2f}   | default PSM {d_psm:6.2f} -> lock512 {l_psm:6.2f}')
print()

# per-track default vs lock512 for N_literal 40 bps
print('=== per-track N_literal 40 bps: default vs fft512_lock1 TSM/PSM ===')
for r in rows:
    pass
hold_tracks_40 = sorted({track_of(r['source']) for r in rows if r['bps'] == '40'})
for t in hold_tracks_40:
    def_t = [float(r['ber'])*100 for r in def_trials if r['profile']=='N_literal' and r['bps']=='40' and track_of(r['source'])==t]
    lk_t = [float(r['ber'])*100 for r in rows if r['profile']=='N_literal' and r['bps']=='40' and r['condition']=='fft512_lock1' and track_of(r['source'])==t]
    def_t = sum(def_t)/len(def_t); lk_t = sum(lk_t)/len(lk_t)
    print(f'track {t}: default {def_t:6.2f} -> lock512 {lk_t:6.2f}')

# report backend and checks existence
print()
print('complete.json exists:', (ROOT/'complete.json').exists())
print('tone_checks exists:', (ROOT/'tone_checks.json').exists())
print('backend.json exists:', (ROOT/'backend.json').exists())
print('trials rows:', len(rows))
