"""Paired formula interpretations on exact ten-second music excerpts."""
import argparse,csv
from itertools import product
from dataclasses import asdict
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from config import PARAMS
from core.crypto import encrypt
from attacks import apply_attack
from experiments.run_experiments import load_wav
from experiments.paper_formula import Interpretation,embed_formula,extract_formula
from metrics import ber,snr


def evaluate(task):
    path,choice,seed=task
    genre=path.stem.split('_')[0]
    rate=30 if genre in ('blues','classical','hip-hop') else 40
    host=load_wav(path,44100)[:441000]
    if len(host)!=441000:raise ValueError('need ten seconds')
    p=dict(PARAMS,n_bits=rate*10)
    bits=encrypt(np.random.default_rng(seed).integers(0,2,p['n_bits']))
    marked,info=embed_formula(host,bits,p,choice)
    fixed=extract_formula(marked,p,choice,search=False)
    rows=[]
    for attack,audio in [('NONE',marked),('AWGN15',apply_attack(marked,'AWGN',snr_db=15,seed=seed)),
                         ('AM12',marked*1.2)]:
        for normalized in (True,False):
            c=Interpretation(**dict(asdict(choice),normalized=normalized))
            result=extract_formula(audio,p,c)
            rows.append(dict(source=path.name,genre=genre,bps=rate,seed=seed,**asdict(c),
                             attack=attack,ber=ber(bits,result['bits']),factor=result['factor'],
                             clean_fixed_ber=ber(bits,fixed['bits']),snr_db=snr(host,marked),
                             peak=float(abs(marked).max()),negative_targets=info['negative_targets'],
                             zero_cells=info['zero_cells'],gamma=info['gamma']))
    return rows


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('wav',nargs='+',type=Path);parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--seed',type=int,default=701)
    args=parser.parse_args()
    choices=[Interpretation(m,e,s,q) for m,e,s,q in product(('N','2N'),('python','matlab'),
             ('mean','sum'),('nearest','literal','zero_bit0'))]
    tasks=[(path,choice,args.seed) for path in args.wav for choice in choices]
    with args.output.open('x',newline='',encoding='utf-8') as stream,ProcessPoolExecutor(3) as pool:
        writer=None
        for i,rows in enumerate(pool.map(evaluate,tasks),1):
            if writer is None:writer=csv.DictWriter(stream,fieldnames=rows[0]);writer.writeheader()
            writer.writerows(rows);stream.flush()
            if i%24==0:print(f'{i}/{len(tasks)}',flush=True)
