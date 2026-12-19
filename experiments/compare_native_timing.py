"""Compare blind affine timing correction on saved native attack waveforms."""
import argparse
import csv
import json
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from scipy.io import loadmat
from core.robust_extract import extract_robust
from experiments.timing_refinement import refine_timing
from metrics import ber


def trial(task):
    root,i,job,attack,f,factor=task
    audio=loadmat(root/f'job_{i:02d}_{attack}_{f}.mat')['received'].ravel()
    p=job['params']
    base=extract_robust(audio,p,original_samples=job['original_samples'],phase_search=True)
    result=refine_timing(audio,p,job['original_samples'],initial=base)
    with np.load(root/f'reference_{i:02d}.npz') as data:bits=data['bits']
    return dict(source=job['source'],strength=job['strength'],attack=attack,factor=factor,
                base=ber(bits,base['bits']),refined=ber(bits,result['bits']),
                selected=result['timing_refined'],start=result['timing_start'],
                drift=result['timing_drift'],residual=result['residual'])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--limit',type=int)
    a=p.parse_args()
    spec=json.loads((a.root/'manifest.json').read_text(encoding='utf-8'))
    tasks=[(a.root,i,job,attack,f,factor) for i,job in enumerate(spec['jobs'],1)
           for attack in ('TSM','PSM') for f,factor in enumerate((.8,.9,1.1,1.2),1)]
    if a.limit:tasks=tasks[:a.limit]
    with a.output.open('x',newline='',encoding='utf-8') as stream, ProcessPoolExecutor(3) as pool:
        writer=None
        for i,row in enumerate(pool.map(trial,tasks),1):
            if writer is None:
                writer=csv.DictWriter(stream,fieldnames=row);writer.writeheader()
            writer.writerow(row);stream.flush()
            if i%8==0:print(f'{i}/{len(tasks)}',flush=True)


if __name__=='__main__':main()
