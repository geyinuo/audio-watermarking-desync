"""Reaggregate saved baseline trials using the actual Table III genre groups.

This checks comparison scope, not the unresolved formula assumptions. No
enhanced receiver result is counted as reproduction of the paper algorithm.
"""
import argparse
import csv
import json
from pathlib import Path
from collections import defaultdict
import numpy as np


def summarize(root):
    protocol=json.loads(Path(__file__).with_name('paper_protocol.json').read_text(encoding='utf-8'))
    spec=json.loads((root/'manifest.json').read_text(encoding='utf-8'))
    for job in spec['jobs']:
        if job['strength']!='fixed' or job.get('embedding','svd')!='svd':
            raise ValueError('extension or tuned embedding is not a paper baseline')
        for key,value in protocol['parameters'].items():
            if key=='source_bits':continue
            if job['params'][key]!=value:
                raise ValueError(f'noncanonical parameter {key}: {job["params"][key]}')
        if job.get('mapping','2N')!='2N' or job.get('quantizer','nearest')!='nearest':
            raise ValueError('this audit summarizes the existing 2N/mean/nearest hypothesis only')
    with (root/'trials.csv').open(newline='',encoding='utf-8') as stream:
        rows=list(csv.DictReader(stream))
    output=[]
    for rate in ('30','40'):
        groups=protocol['table_III'][rate]
        for attack in ('TSM','PSM'):
            cells=defaultdict(list)
            for row in rows:
                genre=row['source'].split('_')[0].lower()
                if row['bps']==rate and row['attack']==attack and genre in groups:
                    cells[(genre,float(row['factor']))].append(float(row['baseline'])*100)
            if not cells:continue
            if len(cells)!=len(groups)*4:raise ValueError('incomplete genre/factor cells')
            observed=float(np.mean([np.mean(values) for values in cells.values()]))
            target=float(np.mean([value for genre in groups.values() for value in genre[attack]]))
            output.append(dict(bps=int(rate),attack=attack,genres=list(groups),
                               baseline_ber_percent=observed,paper_cell_mean_percent=target,
                               difference_percentage_points=observed-target))
    return dict(comparisons=output,exact_reproduction=False,
                implementation_hypothesis='DCT-II ortho; physical 2N indices; mean step; nearest positive lattice; Eq21 residual',
                limitations=['Different source clips and duration coverage',
                             'Native MATLAB defaults are a declared test backend, not an identified author backend',
                             'Signed TSM rates unresolved: only four-condition means compared',
                             'Paper printed formula inconsistencies remain unresolved'])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    text=json.dumps(summarize(args.root),indent=2,ensure_ascii=False)
    if args.output:
        with args.output.open('x',encoding='utf-8') as stream:stream.write(text+'\n')
    print(text)
