"""Evaluate actual MATLAB shiftPitch/stretchAudio and McGill PEAQ together."""
import argparse
import csv
import hashlib
import json
import os
from itertools import product
from pathlib import Path
import subprocess
import numpy as np
from scipy.io import savemat,loadmat,wavfile
from scipy.signal import resample_poly
from config import PARAMS
from core.crypto import encrypt
from core.embed import embed
from core.extract import extract_diagnostics
from core.robust_extract import extract_robust
from experiments.compare_strength import select_strength
from experiments.evaluate_quality import quote
from experiments.run_experiments import load_wav
from metrics import ber,snr


def prepare(args):
    root=args.output.resolve()
    root.mkdir(parents=True,exist_ok=False)
    jobs=[]
    for path in args.wav:
        host=load_wav(path,44100)
        n=round(len(host)*args.bps/44100)
        bits=encrypt(np.random.default_rng(args.seed).integers(0,2,n))
        reference=resample_poly(host,160,147).astype(np.float32)
        for strength,mapping,quantizer,k in product(args.strengths,args.mappings,args.quantizers,args.k_values):
            params=dict(PARAMS,n_bits=n,embedding_quantizer=quantizer,k=k)
            if mapping=='N':
                for key in ('f1','f2','f3','f4'):params[key]/=2
            if strength=='snr':
                params['k']=select_strength(host,bits,params,{30:25.67,40:25.39}[args.bps],max_k=1.5)
            if args.embedding=='weighted':
                from experiments.perceptual_embed import embed_weighted
                marked=embed_weighted(host,bits,params)
            else:
                marked=embed(host,bits,params)
            i=len(jobs)+1
            input_path=root/f'input_{i:02d}.mat'
            savemat(input_path,dict(marked=marked[:,None]),do_compression=True)
            np.savez_compressed(root/f'reference_{i:02d}.npz',bits=bits)
            ref_path=root/f'reference_{i:02d}.wav'
            test_path=root/f'marked_{i:02d}.wav'
            wavfile.write(ref_path,48000,reference)
            wavfile.write(test_path,48000,resample_poly(marked,160,147).astype(np.float32))
            if i==1:
                noise=np.random.default_rng(args.seed).normal(0,np.sqrt(np.mean(reference**2)),len(reference))
                wavfile.write(root/'control_0db.wav',48000,(reference+noise).astype(np.float32))
            jobs.append(dict(source=path.name,source_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                             bps=args.bps,seed=args.seed,strength=strength,mapping=mapping,
                             quantizer=quantizer,embedding=args.embedding,params=params,
                             snr_db=snr(host,marked),original_samples=len(host),
                             input_mat=str(input_path),reference_wav=str(ref_path),marked_wav=str(test_path)))
    spec=dict(jobs=jobs,quality_only=args.quality_only,peaq_dir=str(args.peaq.resolve()),
              compat_dir=str((Path(__file__).parent/'matlab_compat').resolve()),
              control_wav=str(root/'control_0db.wav'),
              note='Native MATLAB defaults; actual output lengths preserved. PEAQ inputs identically resampled to 48 kHz.')
    (root/'manifest.json').write_text(json.dumps(spec,indent=2),encoding='utf-8')
    return spec


def collect(root,spec):
    quality=json.loads((root/'quality.json').read_text(encoding='utf-8'))
    if isinstance(quality,dict):quality=[quality]
    rows=[]
    for i,job in enumerate(spec['jobs'],1):
        params=job['params']
        if spec.get('quality_only',False):
            rows.append(dict(bps=job['bps'],seed=job['seed'],embedding=job.get('embedding','svd'),
                             mapping=job.get('mapping','2N'),quantizer=job.get('quantizer','nearest'),
                             k=params['k'],snr_db=job['snr_db'],**quality[i-1]))
            continue
        with np.load(root/f'reference_{i:02d}.npz') as data:bits=data['bits']
        for attack in ('TSM','PSM'):
            for f,factor in enumerate((.8,.9,1.1,1.2),1):
                received=loadmat(root/f'job_{i:02d}_{attack}_{f}.mat')['received'].ravel()
                baseline=extract_diagnostics(received,params)
                enhanced=extract_robust(received,params,original_samples=job['original_samples'],phase_search=True)
                rows.append(dict(source=job['source'],bps=job['bps'],seed=job['seed'],strength=job['strength'],
                                 k=params['k'],snr_db=job['snr_db'],odg=quality[i-1]['odg'],
                                 mapping=job.get('mapping','2N'),quantizer=job.get('quantizer','nearest'),
                                 embedding=job.get('embedding','svd'),
                                 self_odg=quality[i-1]['self_odg'],quality_error=quality[i-1]['error'],
                                 attack=attack,factor=factor,samples=len(received),
                                 baseline=ber(bits,baseline['bits']),enhanced=ber(bits,enhanced['bits'])))
        print(f'DECODED {i}/{len(spec["jobs"])}',flush=True)
    with (root/'trials.csv').open('x',newline='',encoding='utf-8') as stream:
        writer=csv.DictWriter(stream,fieldnames=rows[0]);writer.writeheader();writer.writerows(rows)
    return rows


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('wav',type=Path,nargs='*')
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--matlab',default='matlab')
    p.add_argument('--peaq',type=Path,default=Path('results/peaq_dependency/compatible'))
    p.add_argument('--bps',type=int,choices=[30,40],default=40)
    p.add_argument('--seed',type=int,default=401)
    p.add_argument('--strengths',nargs='+',choices=['fixed','snr'],default=['fixed','snr'])
    p.add_argument('--mappings',nargs='+',choices=['2N','N'],default=['2N'])
    p.add_argument('--quantizers',nargs='+',choices=['nearest','rounded_positive'],default=['nearest'])
    p.add_argument('--k-values',nargs='+',type=float,default=[.23])
    p.add_argument('--quality-only',action='store_true',help='measure embedding quality without generating attacks')
    p.add_argument('--embedding',choices=['svd','weighted'],default='svd')
    p.add_argument('--collect-only',action='store_true')
    p.add_argument('--resume-native',action='store_true',help='continue the same prepared manifest after an interrupted native run')
    a=p.parse_args();root=a.output.resolve()
    if any(not np.isfinite(k) or k<=0 for k in a.k_values):p.error('k values must be positive and finite')
    if 'snr' in a.strengths and 'rounded_positive' in a.quantizers:
        p.error('SNR strength calibration currently supports nearest quantization only')
    if 'snr' in a.strengths and a.embedding!='svd':p.error('SNR calibration is only defined for SVD embedding')
    if a.collect_only and a.resume_native:p.error('choose collect-only or resume-native')
    if a.collect_only or a.resume_native:
        spec=json.loads((root/'manifest.json').read_text(encoding='utf-8'))
    else:
        if not a.wav:p.error('provide WAV inputs')
        if not (a.peaq/'PQevalAudio.m').is_file():p.error('PEAQ installation missing')
        spec=prepare(a)
    if not a.collect_only:
        env=os.environ.copy()
        env['MATLAB_PREFDIR']=str((Path('results')/'matlab-pref').resolve())
        command=f"addpath('{quote(Path(__file__).parent)}');native_reproduction('{quote(root/'manifest.json')}');"
        with (root/'matlab.log').open('a' if a.resume_native else 'w',encoding='utf-8') as log:
            process=subprocess.run([a.matlab,'-wait','-nosplash','-batch',command],env=env,
                                   stdout=log,stderr=subprocess.STDOUT,timeout=1800)
        if process.returncode:raise RuntimeError(f'MATLAB failed; see {root/"matlab.log"}')
    if not (root/'native_complete.json').is_file():raise RuntimeError('native batch incomplete')
    collect(root,spec)


if __name__=='__main__':
    main()
