"""Test a noncentral-chi-square noise decoder without reference-bit fitting."""
import argparse
import csv
from pathlib import Path
import numpy as np
from scipy.fft import dct
from scipy.stats import ncx2
from config import PARAMS
from attacks import apply_attack
from core.crypto import encrypt
from core.embed import embed
from core.common import band_indices,frame_audio
from core.robust_extract import extract_robust
from experiments.run_experiments import load_wav
from metrics import ber


def likelihood_decode(audio,p,initial):
    frames,width=frame_audio(audio,p['n_bits'])
    spectrum=dct(frames,norm='ortho',axis=1)
    factor=initial['estimated_factor']
    start,stop=band_indices(width,p['f3']*factor,p['f4']*factor,p['fs'])
    energy=(spectrum[:,start:stop]**2).sum(axis=1)
    variance=initial['noise_power'];gamma=initial['gamma']
    if variance<=1e-14:return initial['bits']
    estimate=np.sqrt(np.maximum(0,energy-(stop-start)*variance))
    cells=np.floor(estimate/gamma).astype(int)
    candidates=np.maximum(0,cells[:,None]+np.arange(-2,3))
    marks=np.stack([candidates+.25,candidates+.75],axis=-1).reshape(len(cells),-1)*gamma
    likelihood=ncx2.logpdf(energy[:,None]/variance,stop-start,marks**2/variance)
    chosen=np.argmax(likelihood,axis=1)
    return (chosen%2==0).astype(int)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('wav',type=Path,nargs='+')
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--seed',type=int,default=601)
    parser.add_argument('--embedding',choices=['svd','weighted'],default='svd')
    args=parser.parse_args()
    with args.output.open('x',newline='',encoding='utf-8') as stream:
        writer=None
        for path in args.wav:
            host=load_wav(path,44100);n=round(len(host)*40/44100)
            p=dict(PARAMS,n_bits=n)
            bits=encrypt(np.random.default_rng(args.seed).integers(0,2,n))
            if args.embedding=='weighted':
                from experiments.perceptual_embed import embed_weighted
                marked=embed_weighted(host,bits,p)
            else:marked=embed(host,bits,p)
            for db in (10,15,20):
                audio=apply_attack(marked,'AWGN',snr_db=db,seed=args.seed)
                initial=extract_robust(audio,p,original_samples=len(host))
                decoded=likelihood_decode(audio,p,initial)
                row=dict(source=path.name,seed=args.seed,bps=40,k=p['k'],noise_db=db,embedding=args.embedding,
                         original=ber(bits,initial['bits']),likelihood=ber(bits,decoded),
                         factor=initial['estimated_factor'])
                if writer is None:
                    writer=csv.DictWriter(stream,fieldnames=row);writer.writeheader()
                writer.writerow(row);stream.flush()
            print(path.name,flush=True)


if __name__=='__main__':main()
