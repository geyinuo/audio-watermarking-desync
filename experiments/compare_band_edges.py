"""Audit nominal Hz edges versus the actual encoder DCT-bin boundaries."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from pathlib import Path
import numpy as np
from config import PARAMS
from core.crypto import encrypt
from core.embed import embed
from core.robust_extract import extract_robust
from experiments.compare_strength import select_strength
from experiments.compare_temporal import rubberband
from experiments.run_experiments import load_wav
from metrics import ber


def evaluate(path):
    host=load_wav(path,44100)
    n=round(len(host)*40/44100)
    p=dict(PARAMS,n_bits=n)
    bits=encrypt(np.random.default_rng(101).integers(0,2,n))
    p['k']=select_strength(host,bits,p,25.39,max_k=1.5)
    marked=embed(host,bits,p)
    rows=[]
    for attack in ('NONE','TSM','PSM'):
        for factor in ((1.,) if attack=='NONE' else (.8,.9,1.1,1.2)):
            received=marked if attack=='NONE' else rubberband(marked,attack,factor,44100,smooth=True)
            row=dict(source=path.name,bps=40,seed=101,k=p['k'],attack=attack,factor=factor)
            for name,enabled in (('nominal',False),('encoded',True)):
                result=extract_robust(received,p,original_samples=len(host),phase_search=True,encoded_bands=enabled)
                row[name]=ber(bits,result['bits'])
                row[name+'_factor']=result['estimated_factor']
                if attack=='NONE' and row[name]:raise RuntimeError('clean extraction failed')
            rows.append(row)
    return rows


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('wav',type=Path,nargs='+')
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    with a.output.open('x',newline='',encoding='utf-8') as stream,ThreadPoolExecutor(3) as pool:
        writer=None
        for i,rows in enumerate(pool.map(evaluate,a.wav)):
            if writer is None:
                writer=csv.DictWriter(stream,fieldnames=rows[0]);writer.writeheader()
            writer.writerows(rows);stream.flush()
            print(f'{i+1}/{len(a.wav)}',flush=True)


if __name__=='__main__':
    main()
