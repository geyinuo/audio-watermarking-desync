"""Fine residual band localization around a blind coarse estimate."""
import argparse
import csv
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
from scipy.io import loadmat
from core.aligned_extract import align_sample_grid
from core.robust_extract import extract_robust
from metrics import ber


def refine_frequency(audio,params,original_samples,initial=None):
    base=initial if initial is not None else extract_robust(
        audio,params,original_samples=original_samples,phase_search=True)
    result=dict(base,frequency_refined=False)
    if base['residual']<1e-8:return result
    aligned,p=align_sample_grid(audio,params,original_samples)
    offset=base['phase_offset']
    if offset:
        shifted=np.zeros_like(aligned)
        if offset>0:shifted[:-offset]=aligned[offset:]
        else:shifted[-offset:]=aligned[:offset]
        aligned=shifted
    factor=base['estimated_factor']
    p.update(L1=max(params['L1'],round(factor-.02,6)),
             L2=min(params['L2'],round(factor+.02,6)),search_step=.002)
    trial=extract_robust(aligned,p,phase_search=False)
    old_loss=abs(base['features']/base['gamma'] % .5-.25)
    new_loss=abs(trial['features']/trial['gamma'] % .5-.25)
    gain=old_loss-new_loss
    fold=(np.arange(len(gain))//16)%2==0
    if all(f.sum()>=16 and gain[f].mean()>2*gain[f].std()/np.sqrt(f.sum())
           for f in (fold,~fold)):
        trial.update(phase_offset=offset,frequency_refined=True)
        return trial
    return result


def evaluate(task):
    root,i,job,attack,f,factor=task
    audio=loadmat(root/f'job_{i:02d}_{attack}_{f}.mat')['received'].ravel()
    base=extract_robust(audio,job['params'],original_samples=job['original_samples'],phase_search=True)
    result=refine_frequency(audio,job['params'],job['original_samples'],base)
    with np.load(root/f'reference_{i:02d}.npz') as data:bits=data['bits']
    return dict(source=job['source'],strength=job['strength'],attack=attack,factor=factor,
                base=ber(bits,base['bits']),refined=ber(bits,result['bits']),
                selected=result['frequency_refined'],coarse_factor=base['estimated_factor'],
                fine_factor=result['estimated_factor'])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    spec=json.loads((a.root/'manifest.json').read_text(encoding='utf-8'))
    tasks=[(a.root,i,job,attack,f,factor) for i,job in enumerate(spec['jobs'],1)
           for attack in ('TSM','PSM') for f,factor in enumerate((.8,.9,1.1,1.2),1)]
    with a.output.open('x',newline='',encoding='utf-8') as stream,ProcessPoolExecutor(3) as pool:
        writer=None
        for i,row in enumerate(pool.map(evaluate,tasks),1):
            if writer is None:
                writer=csv.DictWriter(stream,fieldnames=row);writer.writeheader()
            writer.writerow(row);stream.flush()
            if i%8==0:print(f'{i}/{len(tasks)}',flush=True)


if __name__=='__main__':main()
