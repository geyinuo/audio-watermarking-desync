"""Check Python formula implementation against actual MATLAB DCT and SVD."""
import argparse,json,os,subprocess
from pathlib import Path
import numpy as np
from scipy.io import savemat,loadmat
from config import PARAMS
from experiments.paper_formula import Interpretation,embed_formula
from experiments.evaluate_quality import quote
from experiments.run_experiments import load_wav


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--retry',action='store_true')
    args=parser.parse_args()
    root=Path('results/formula_matlab_parity_20261219').resolve();root.mkdir(exist_ok=args.retry)
    host=load_wav(Path('data/fma_matched/jazz_006640.wav'),44100)[:44100]
    p=dict(PARAMS,n_bits=40);bits=np.random.default_rng(711).integers(0,2,40)
    records=[];labels=[]
    for mapping in ('N','2N'):
        for endpoints in ('python','matlab'):
            for step in ('mean','sum'):
                for quantizer in ('nearest','literal','zero_bit0'):
                    choice=Interpretation(mapping,endpoints,step,quantizer)
                    marked,meta=embed_formula(host,bits,p,choice)
                    records.append(dict(host=host[:,None],bits=bits[:,None],expected=marked[:,None],gamma=meta['gamma'],
                                        multiplier=1 if mapping=='N' else 2,matlab_endpoints=endpoints=='matlab',
                                        use_sum=step=='sum',quantizer=quantizer))
                    labels.append(meta)
    dtype=[(k,'O') for k in records[0]];jobs=np.empty(len(records),dtype=dtype)
    for i,row in enumerate(records):
        for k,value in row.items():jobs[i][k]=value
    savemat(root/'inputs.mat',dict(jobs=jobs),do_compression=True)
    env=os.environ.copy();env['MATLAB_PREFDIR']=str(Path('results/matlab-pref').resolve())
    command=f"addpath('{quote(Path('experiments'))}');verify_formula_matlab('{quote(root/'inputs.mat')}','{quote(root/'outputs.mat')}');"
    with (root/'matlab.log').open('w',encoding='utf-8') as log:
        result=subprocess.run(['D:/Apps/MATLAB/bin/matlab.exe','-wait','-nosplash','-batch',command],env=env,
                              stdout=log,stderr=subprocess.STDOUT,timeout=600)
    if result.returncode:raise RuntimeError('MATLAB parity check failed; inspect log')
    errors=loadmat(root/'outputs.mat')['errors']
    if np.max(errors[:,:2])>1e-9 or np.any(errors[:,2]):raise AssertionError(errors)
    out=dict(cases=len(records),max_waveform_error=float(errors[:,0].max()),max_gamma_error=float(errors[:,1].max()),
             clean_ber=float(errors[:,2].max()),interpretations=labels)
    (root/'result.json').write_text(json.dumps(out,indent=2),encoding='utf-8')
    print({k:v for k,v in out.items() if k!='interpretations'})
