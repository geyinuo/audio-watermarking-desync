"""End-to-end WAV/CLI check: the receiver never receives reference bits/audio."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
import sys
import numpy as np
from scipy.io import wavfile
from attacks import apply_attack
from config import PARAMS
from core.crypto import encrypt
from core.embed import embed
from experiments.compare_strength import select_strength
from experiments.compare_temporal import rubberband
from experiments.run_experiments import load_wav
from metrics import snr


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('wav',type=Path)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=False)
    host=load_wav(args.wav,44100)
    n=round(len(host)*40/44100)
    bits=np.random.default_rng(305).integers(0,2,n)
    cipher=encrypt(bits)
    params=dict(PARAMS,n_bits=n)
    params['k']=select_strength(host,cipher,params,25.39,max_k=1.5)
    marked=embed(host,cipher,params)
    meta=dict(params=params,original_samples=len(host),snr_db=snr(host,marked),
              seed=305,reference_bits=''.join(map(str,bits)),source=str(args.wav))
    (args.output/'encoder.json').write_text(json.dumps(meta,indent=2),encoding='utf-8')
    cases=[('clean',marked),
           ('noise15',apply_attack(marked,'AWGN',snr_db=15,seed=306)),
           ('noise10',apply_attack(marked,'AWGN',snr_db=10,seed=306)),
           ('crop10',apply_attack(marked,'CRP',fraction=.1,random_position=True,seed=306))]
    for attack in ('TSM','PSM'):
        for factor in (.8,1.2):
            cases.append((f'{attack}_{factor}',rubberband(marked,attack,factor,44100,smooth=True)))
    for name,audio in cases:
        wavfile.write(args.output/f'{name}.wav',44100,audio.astype(np.float32))

    def run(case):
        name,_=case
        output=args.output/f'{name}.decoded.json'
        command=[sys.executable,'-m','experiments.recover_watermark',str(args.output/f'{name}.wav'),
                 '--n-bits',str(n),'--original-samples',str(len(host)),
                 '--k',str(params['k']),'--encrypted','--phase-search','--output',str(output)]
        subprocess.run(command,check=True,capture_output=True,text=True,timeout=120)
        result=json.loads(output.read_text(encoding='utf-8'))
        decoded=result['bits']
        if len(decoded)!=n:raise AssertionError('payload length changed')
        errors=int(sum(c!='?' and int(c)!=bit for c,bit in zip(decoded,bits)))
        missing=decoded.count('?')
        if name in ('clean','crop10') and errors:
            raise AssertionError(f'{name}: retained bits are incorrect')
        if name=='crop10' and not missing:
            raise AssertionError('cropped payload must expose missing bits')
        return dict(case=name,method=result['method'],retained_errors=errors,
                    erasures=missing,total_bits=n,worst_case_ber=(errors+missing)/n,
                    command=command)
    with ThreadPoolExecutor(3) as pool:
        results=list(pool.map(run,cases))
    (args.output/'verification.json').write_text(json.dumps(results,indent=2),encoding='utf-8')
    for row in results:
        print(row['case'],row['method'],'errors',row['retained_errors'],'erasures',row['erasures'],flush=True)


if __name__=='__main__':
    main()
