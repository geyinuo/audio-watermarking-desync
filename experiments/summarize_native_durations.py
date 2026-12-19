"""Summarize experiment A: default vs 512-lock TSM/PSM across durations."""
import csv
import json
from collections import defaultdict
from pathlib import Path

ROOT = Path('results/native_durations_20261219')


def mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else float('nan')


def main():
    rows = list(csv.DictReader((ROOT / 'trials.csv').open(encoding='utf-8')))
    embeds = json.loads((ROOT / 'embeds.json').read_text(encoding='utf-8'))
    snr_by = {}
    for e in embeds:
        snr_by.setdefault((e['profile'], str(e['bps']), str(e['duration'])), []).append(e['snr_db'])

    def cell(profile, bps, duration, condition, attack):
        vals = [float(r['ber']) * 100 for r in rows
                if r['profile'] == profile and r['bps'] == bps
                and r['duration'] == duration and r['condition'] == condition
                and r['attack'] == attack]
        return mean(vals)

    print('=== A: default vs fft512_lock1 TSM/PSM BER % (mean over 4 factors) ===')
    for profile in ('N_literal', 'N_zero_bit0'):
        for bps in ('30', '40'):
            print(f'\n--- {profile} {bps} bps ---')
            print(f'{"dur":>5} | {"def TSM":>8} {"lock TSM":>8} | {"def PSM":>8} {"lock PSM":>8} | {"SNR":>7}')
            for duration in ('10', '30', '60', '120'):
                d_tsm = cell(profile, bps, duration, 'default', 'TSM')
                l_tsm = cell(profile, bps, duration, 'fft512_lock1', 'TSM')
                d_psm = cell(profile, bps, duration, 'default', 'PSM')
                l_psm = cell(profile, bps, duration, 'fft512_lock1', 'PSM')
                s = mean(snr_by.get((profile, bps, duration), []))
                print(f'{duration:>5} | {d_tsm:8.2f} {l_tsm:8.2f} | {d_psm:8.2f} {l_psm:8.2f} | {s:7.2f}')

    # ODG if quality present
    qpath = ROOT / 'quality.json'
    if qpath.exists():
        q = json.loads(qpath.read_text(encoding='utf-8'))
        if isinstance(q, dict):
            q = [q]
        by_idx = {i + 1: q[i].get('odg') for i in range(len(q))}
        print('\n=== ODG (if PEAQ completed) ===')
        for profile in ('N_literal', 'N_zero_bit0'):
            for bps in ('30', '40'):
                keys = [(i, e) for i, e in enumerate(embeds, 1)
                        if e['profile'] == profile and str(e['bps']) == bps]
                vals = [by_idx.get(i) for i, e in keys]
                vals = [v for v in vals if v is not None and v == v]
                print(f'{profile} {bps} bps: ODG mean {mean(vals):.3f} (n={len(vals)})')


if __name__ == '__main__':
    main()
