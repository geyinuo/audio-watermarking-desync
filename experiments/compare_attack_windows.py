"""Attack-window sensitivity with fixed, declared DSP profiles.

The sqrt-Hann/1024 profile shares window parameters documented for MATLAB
shiftPitch, but is a librosa implementation, NOT a MATLAB-equivalent port.
https://www.mathworks.com/help/audio/ref/shiftpitch.html
https://librosa.org/doc/0.11.0/generated/librosa.effects.pitch_shift.html
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
from pathlib import Path
import numpy as np
from attacks import apply_attack
from config import PARAMS
from core.crypto import encrypt
from core.embed import embed
from core.extract import extract_diagnostics
from core.robust_extract import extract_robust
from experiments.compare_strength import select_strength
from experiments.run_experiments import load_wav
from metrics import ber,snr


PROFILES=((2048,'hann'),(1024,'hann'),(512,'hann'),(1024,'sqrt_hann'),(512,'sqrt_hann'))


def evaluate(job):
    path,strength,seed=job
    host=load_wav(path,44100)
    n=round(len(host)*40/44100)
    p=dict(PARAMS,n_bits=n)
    bits=encrypt(np.random.default_rng(seed).integers(0,2,n))
    if strength=='snr':p['k']=select_strength(host,bits,p,25.39,max_k=1.5)
    marked=embed(host,bits,p)
    quality=snr(host,marked)
    rows=[]
    for n_fft,window in PROFILES:
        for attack in ('TSM','PSM'):
            for factor in (.8,.9,1.1,1.2):
                settings=dict(factor=factor,n_fft=n_fft,window=window,hop_length=n_fft//4)
                if attack=='PSM':settings['fs']=44100
                received=apply_attack(marked,attack,**settings)
                baseline=extract_diagnostics(received,p)
                enhanced=extract_robust(received,p,original_samples=len(host),phase_search=True)
                rows.append(dict(source=path.name,seed=seed,bps=40,strength=strength,k=p['k'],
                                 snr_db=quality,attack=attack,factor=factor,n_fft=n_fft,window=window,
                                 hop_length=n_fft//4,samples=len(received),
                                 baseline=ber(bits,baseline['bits']),enhanced=ber(bits,enhanced['bits'])))
    return rows


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('wav',type=Path,nargs='+')
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--strengths',nargs='+',choices=['fixed','snr'],default=['fixed','snr'])
    p.add_argument('--seeds',type=int,nargs='+',default=[401])
    a=p.parse_args()
    jobs=[(f,k,s) for f in a.wav for k in a.strengths for s in a.seeds]
    with a.output.open('x',newline='',encoding='utf-8') as stream,ProcessPoolExecutor(3) as pool:
        writer=None
        for i,rows in enumerate(pool.map(evaluate,jobs)):
            if writer is None:
                writer=csv.DictWriter(stream,fieldnames=rows[0]);writer.writeheader()
            writer.writerows(rows);stream.flush()
            print(f'{i+1}/{len(jobs)}',flush=True)


if __name__=='__main__':
    main()
