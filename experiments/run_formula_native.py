"""Native attack/PEAQ comparison of explicit interpretations of paper formulas."""
import argparse,csv,hashlib,json,os,subprocess
from dataclasses import asdict
from pathlib import Path
import numpy as np
from scipy.io import savemat,loadmat,wavfile
from scipy.signal import resample_poly
from config import PARAMS
from core.crypto import encrypt
from experiments.paper_formula import Interpretation,embed_formula,extract_formula
from experiments.run_experiments import load_wav
from experiments.evaluate_quality import quote
from metrics import ber,snr

PROFILES={
    'existing':Interpretation(),
    'N_nearest':Interpretation(mapping='N',endpoints='matlab'),
    'N_literal':Interpretation(mapping='N',endpoints='matlab',quantizer='literal'),
    'N_zero_bit0':Interpretation(mapping='N',endpoints='matlab',quantizer='zero_bit0'),
}


def prepare(args):
    root=args.output.resolve();root.mkdir(parents=True,exist_ok=False)
    jobs=[]
    for path in args.wav:
        genre=path.stem.split('_')[0]
        rate=30 if genre in ('blues','classical','hip-hop') else 40
        host=load_wav(path,44100)[:441000]
        if len(host)!=441000:raise ValueError('input shorter than ten seconds')
        p=dict(PARAMS,n_bits=rate*10)
        bits=encrypt(np.random.default_rng(args.seed).integers(0,2,p['n_bits']))
        reference=resample_poly(host,160,147).astype(np.float32)
        for profile in args.profiles:
            choice=PROFILES[profile]
            marked,info=embed_formula(host,bits,p,choice)
            clean=extract_formula(marked,p,choice)
            if ber(bits,clean['bits']):raise ValueError('clean decoding failed')
            i=len(jobs)+1
            input_path=root/f'input_{i:02d}.mat';savemat(input_path,dict(marked=marked[:,None]),do_compression=True)
            np.savez_compressed(root/f'reference_{i:02d}.npz',bits=bits)
            ref_path=root/f'reference_{i:02d}.wav';test_path=root/f'marked_{i:02d}.wav'
            wavfile.write(ref_path,48000,reference)
            wavfile.write(test_path,48000,resample_poly(marked,160,147).astype(np.float32))
            if i==1:
                noise=np.random.default_rng(args.seed).normal(0,np.sqrt(np.mean(reference**2)),len(reference))
                wavfile.write(root/'control_0db.wav',48000,(reference+noise).astype(np.float32))
            jobs.append(dict(source=path.name,genre=genre,bps=rate,seed=args.seed,profile=profile,
                             source_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                             original_samples=len(host),params=p,interpretation=asdict(choice),
                             snr_db=snr(host,marked),negative_targets=info['negative_targets'],
                             input_mat=str(input_path),reference_wav=str(ref_path),marked_wav=str(test_path)))
    spec=dict(jobs=jobs,peaq_dir=str(Path('results/peaq_dependency/compatible').resolve()),
              compat_dir=str(Path('experiments/matlab_compat').resolve()),control_wav=str(root/'control_0db.wav'),
              quality_only=False,source_interval_seconds=[0,10],
              code_sha256={name:hashlib.sha256(Path(name).read_bytes()).hexdigest() for name in
                           ['experiments/paper_formula.py','experiments/native_reproduction.m',__file__]},
              note='Unconfirmed interpretations; fixed k; no receiver enhancements; Table III genre/rate grouping.')
    (root/'manifest.json').write_text(json.dumps(spec,indent=2),encoding='utf-8')
    return spec


def collect(root,spec):
    quality=json.loads((root/'quality.json').read_text(encoding='utf-8'))
    if isinstance(quality,dict):quality=[quality]
    with (root/'trials.csv').open('x',newline='',encoding='utf-8') as stream:
        writer=None
        for i,job in enumerate(spec['jobs'],1):
            with np.load(root/f'reference_{i:02d}.npz') as data:bits=data['bits']
            for attack in ('TSM','PSM'):
                for f,factor in enumerate((.8,.9,1.1,1.2),1):
                    received=loadmat(root/f'job_{i:02d}_{attack}_{f}.mat')['received'].ravel()
                    for normalized in (True,False):
                        choice=Interpretation(**dict(job['interpretation'],normalized=normalized))
                        result=extract_formula(received,job['params'],choice)
                        row=dict(source=job['source'],genre=job['genre'],bps=job['bps'],seed=job['seed'],
                                 profile=job['profile'],normalized=normalized,attack=attack,factor=factor,
                                 ber=ber(bits,result['bits']),estimated_factor=result['factor'],
                                 snr_db=job['snr_db'],odg=quality[i-1]['odg'],quality_error=quality[i-1]['error'],
                                 negative_targets=job['negative_targets'])
                        if writer is None:writer=csv.DictWriter(stream,fieldnames=row);writer.writeheader()
                        writer.writerow(row)
            stream.flush();print(f'DECODED {i}/{len(spec["jobs"])}',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('wav',type=Path,nargs='*');parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--matlab',default='D:/Apps/MATLAB/bin/matlab.exe')
    parser.add_argument('--profiles',choices=list(PROFILES),nargs='+',default=list(PROFILES))
    parser.add_argument('--seed',type=int,default=701)
    parser.add_argument('--resume',action='store_true');parser.add_argument('--collect-only',action='store_true')
    args=parser.parse_args();root=args.output.resolve()
    if not args.wav and not(args.resume or args.collect_only):parser.error('provide WAV inputs')
    spec=json.loads((root/'manifest.json').read_text(encoding='utf-8')) if args.resume or args.collect_only else prepare(args)
    if not args.collect_only:
        env=os.environ.copy();env['MATLAB_PREFDIR']=str(Path('results/matlab-pref').resolve())
        command=f"addpath('{quote(Path(__file__).parent)}');native_reproduction('{quote(root/'manifest.json')}');"
        with (root/'matlab.log').open('a' if args.resume else 'w',encoding='utf-8') as log:
            result=subprocess.run([args.matlab,'-wait','-nosplash','-batch',command],env=env,
                                  stdout=log,stderr=subprocess.STDOUT,timeout=1800)
        if result.returncode:raise RuntimeError('native MATLAB batch failed; inspect matlab.log')
    if not(root/'native_complete.json').exists():raise RuntimeError('native batch incomplete')
    collect(root,spec)
