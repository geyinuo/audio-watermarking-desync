"""Independent single-deletion trials; missing payload is counted explicitly."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from pathlib import Path
import numpy as np
from attacks import apply_attack
from config import PARAMS
from core.crypto import encrypt
from core.embed import embed
from core.crop_recovery import recover_crop, AmbiguousSplice
from experiments.run_experiments import load_wav


def evaluate(job):
    path,rate,seed=job
    host=load_wav(path,44100)
    n=round(len(host)*rate/44100)
    p=dict(PARAMS,n_bits=n)
    bits=encrypt(np.random.default_rng(seed).integers(0,2,n))
    marked=embed(host,bits,p)
    rows=[]
    for fraction in (.05,.073,.1,.15):
        received=apply_attack(marked,'CRP',fraction=fraction,random_position=True,seed=seed)
        for refined in (False,True):
            try:
                result=recover_crop(received,p,len(host),refine=refined)
                valid=result['valid']
                errors=int(np.count_nonzero((result['bits']!=bits)&valid))
                missing=int(n-valid.sum())
                row=dict(retained_ber=errors/valid.sum(),erasures=missing,
                         expected_fill_ber=(errors+.5*missing)/n,
                         worst_case_ber=(errors+missing)/n,ambiguous=False)
            except AmbiguousSplice:
                row=dict(retained_ber='',erasures=n,expected_fill_ber=.5,
                         worst_case_ber=1.,ambiguous=True)
            rows.append(dict(source=path.name,bps=rate,seed=seed,fraction=fraction,
                             refined=refined,n_bits=n,**row))
    return rows


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('wav',type=Path,nargs='+')
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--seeds',type=int,nargs='+',default=[201,202])
    a=p.parse_args()
    jobs=[(path,rate,seed) for path in a.wav for rate in (30,40) for seed in a.seeds]
    with a.output.open('x',newline='',encoding='utf-8') as stream,ThreadPoolExecutor(3) as pool:
        writer=None
        for i,rows in enumerate(pool.map(evaluate,jobs)):
            if writer is None:
                writer=csv.DictWriter(stream,fieldnames=rows[0]);writer.writeheader()
            writer.writerows(rows);stream.flush()
            print(f'{i+1}/{len(jobs)}',flush=True)


if __name__=='__main__':
    main()
