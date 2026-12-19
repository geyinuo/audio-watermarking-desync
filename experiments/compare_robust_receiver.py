"""Paired receiver ablations; all candidates see identical attacked samples."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from pathlib import Path
import numpy as np
from attacks import apply_attack
from config import PARAMS
from core.crypto import encrypt
from core.embed import embed
from core.extract import extract_diagnostics
from core.robust_extract import extract_robust
from core.aligned_extract import align_sample_grid
from experiments.compare_temporal import rubberband, temporal_variants
from experiments.compare_strength import select_strength
from experiments.run_experiments import load_wav
from metrics import ber, snr


def evaluate(job):
    source, rate, seed, strength, suite, phase_search = job
    host=load_wav(source,44100)
    n=round(len(host)*rate/44100)
    p=dict(PARAMS,n_bits=n)
    bits=encrypt(np.random.default_rng(seed).integers(0,2,n))
    if strength=='snr':
        p['k']=select_strength(host,bits,p,{30:25.67,40:25.39}[rate],max_k=1.5)
    marked=embed(host,bits,p)
    def cases():
        yield 'NONE','none',1.,marked
        if suite in ('noise','all'):
            for db in (10,15,20,25):
                yield 'AWGN','numpy',db,apply_attack(marked,'AWGN',snr_db=db,seed=seed)
        if suite in ('desync','all'):
            for engine in ('librosa','rubberband_smooth'):
                for attack in ('TSM','PSM'):
                    for factor in (.8,.9,1.1,1.2):
                        if engine=='librosa':
                            kw={'fs':44100} if attack=='PSM' else {}
                            received=apply_attack(marked,attack,factor=factor,**kw)
                        else:
                            received=rubberband(marked,attack,factor,44100,smooth=True)
                        yield attack,engine,factor,received
    rows=[]
    for attack,engine,level,received in cases():
        baseline=extract_diagnostics(received,p)
        compensated=extract_diagnostics(received,dict(p,noise_compensation=True))
        aligned,adjusted=align_sample_grid(received,p,len(host))
        previous=temporal_variants(aligned,adjusted)['localized']
        robust=extract_robust(received,p,original_samples=len(host))
        noise_only=extract_robust(received,p,original_samples=len(host),temporal=False)
        phased=extract_robust(received,p,original_samples=len(host),phase_search=True) if phase_search else robust
        row=dict(source=source.name,bps=rate,seed=seed,strength=strength,k=p['k'],
                 snr_db=snr(host,marked),attack=attack,engine=engine,level=level,
                 baseline=ber(bits,baseline['bits']),compensated=ber(bits,compensated['bits']),
                 previous=ber(bits,previous['bits']),robust=ber(bits,robust['bits']),
                 noise_only=ber(bits,noise_only['bits']),factor=robust['estimated_factor'],
                 model=robust['model'],correction=robust['gamma_correction'],
                 phase=ber(bits,phased['bits']),phase_search=phase_search,phase_offset=phased['phase_offset'])
        if attack=='NONE' and (row['baseline'] or row['robust']):
            raise RuntimeError('clean decoding failed')
        rows.append(row)
    return rows


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('wav',nargs='+',type=Path)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--seeds',type=int,nargs='+',default=[101])
    p.add_argument('--rates',type=int,nargs='+',choices=[30,40],default=[40])
    p.add_argument('--strengths',nargs='+',choices=['fixed','snr'],default=['fixed','snr'])
    p.add_argument('--suite',choices=['noise','desync','all'],default='all')
    p.add_argument('--workers',type=int,default=3)
    p.add_argument('--phase',action='store_true')
    a=p.parse_args()
    jobs=[(f,r,s,k,a.suite,a.phase) for f in a.wav for r in a.rates for s in a.seeds for k in a.strengths]
    apply_attack(np.zeros(4096),'TSM',factor=1.)
    with a.output.open('x',newline='',encoding='utf-8') as stream, ThreadPoolExecutor(a.workers) as pool:
        writer=None
        for i,rows in enumerate(pool.map(evaluate,jobs)):
            if writer is None:
                writer=csv.DictWriter(stream,fieldnames=rows[0]);writer.writeheader()
            writer.writerows(rows);stream.flush()
            print(f'{i+1}/{len(jobs)}',flush=True)


if __name__=='__main__':
    main()
