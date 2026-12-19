"""Table II plus deletion diagnostics using declared formula interpretations.

Full source duration is retained. No enhancement, attack truth or original
duration is passed to the decoder. AWGN20 is tested separately because the
prose says 20 dB whereas the actual Table II row says AWGN25.
"""
import argparse,csv
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from config import PARAMS
from core.crypto import encrypt
from attacks import apply_attack
from experiments.run_formula_native import PROFILES
from experiments.paper_formula import embed_formula,extract_formula
from experiments.run_experiments import load_wav
from metrics import ber,snr


def evaluate(task):
    path,profile,seed=task
    genre=path.stem.split('_')[0];rate=30 if genre in ('blues','classical','hip-hop') else 40
    host=load_wav(path,44100);p=dict(PARAMS,n_bits=round(len(host)*rate/44100))
    bits=encrypt(np.random.default_rng(seed).integers(0,2,p['n_bits']))
    choice=PROFILES[profile];marked,info=embed_formula(host,bits,p,choice)
    settings=[('NONE',None,{}),('AS80','AM',{'gain':.8}),('AS120','AM',{'gain':1.2}),
              ('RS','RS',{'fs':44100,'target_fs':22050}),('RQ','RQ',{'bits':8}),
              ('LPF','LPF',{'fs':44100,'cutoff':8000}),('MF','MF',{'window':3}),
              ('AWGN25','AWGN',{'snr_db':25,'seed':seed}),('AWGN20','AWGN',{'snr_db':20,'seed':seed}),
              ('AWGN15','AWGN',{'snr_db':15,'seed':seed}),
              ('MP3_128','MP3',{'fs':44100,'bitrate':128}),('MP3_64','MP3',{'fs':44100,'bitrate':64}),
              ('JIT','JIT',{'interval':100,'seed':seed}),
              ('CRP10','CRP',{'fraction':.1,'random_position':True,'seed':seed})]
    rows=[]
    for name,attack,kw in settings:
        received=apply_attack(marked,attack,**kw) if attack else marked
        result=extract_formula(received,p,choice)
        error=ber(bits,result['bits'])
        if name=='NONE' and error:raise ValueError('clean extraction failed')
        rows.append(dict(source=path.name,genre=genre,bps=rate,duration=len(host)/44100,
                         profile=profile,seed=seed,attack=name,ber=error,factor=result['factor'],
                         snr_db=snr(host,marked),peak=float(abs(marked).max()),n_bits=p['n_bits'],
                         negative_targets=info['negative_targets']))
    return rows


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('wav',nargs='+',type=Path);parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--profiles',nargs='+',choices=list(PROFILES),default=['existing','N_literal','N_zero_bit0'])
    parser.add_argument('--seed',type=int,default=711);args=parser.parse_args()
    tasks=[(path,profile,args.seed) for path in args.wav for profile in args.profiles]
    with args.output.open('x',newline='',encoding='utf-8') as stream,ProcessPoolExecutor(3) as pool:
        writer=None
        for i,rows in enumerate(pool.map(evaluate,tasks),1):
            if writer is None:writer=csv.DictWriter(stream,fieldnames=rows[0]);writer.writeheader()
            writer.writerows(rows);stream.flush();print(f'{i}/{len(tasks)}',flush=True)
