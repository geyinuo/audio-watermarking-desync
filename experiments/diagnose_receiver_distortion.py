"""Paired receiver diagnosis on saved native attack waveforms."""
import argparse,csv,json
from pathlib import Path
import numpy as np
from scipy.io import loadmat
from scipy.fft import dct
from core.common import frame_audio
from core.aligned_extract import align_sample_grid
from experiments.paper_formula import Interpretation,features,decode,extract_formula

def spectrum(x,p):
    return dct(frame_audio(x,p['n_bits'])[0],norm='ortho',axis=1)

def calibrate(v,g):
    # Fit the common odd-quarter lattice, regularized toward low-band estimate.
    grid=np.linspace(.85,1.15,61)
    z=v[None,:]/(g*grid[:,None]); residual=np.mean(abs(z%.5-.25),axis=1)
    return g*grid[np.argmin(residual+.08*abs(np.log(grid)))]

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--input',type=Path,required=True);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    root=args.input;args.output.mkdir(parents=True,exist_ok=False)
    jobs=json.loads((root/'manifest.json').read_text(encoding='utf-8'))['jobs'];rows=[];details=[];cache={}
    for i,j in enumerate(jobs,1):
        if j['profile']!='N_literal' or j['condition']['name'] not in ('fft512_lock0','fft512_lock1'):continue
        p=j['params'];c=Interpretation(**j['interpretation']); x=loadmat(root/f'case_{i:03d}.mat')['received'].ravel(); key=j['input_mat']
        if key not in cache:
            clean=loadmat(key)['marked'].ravel();bits=np.load(j['reference_npz'])['bits'];cleanv,cleang,_=features(spectrum(clean,p),p,c);cache[key]=(bits,cleanv,cleang)
        bits,cleanv,cleang=cache[key];nominal=j['factor'] if j['attack']=='PSM' else 1.;base=extract_formula(x,p,c);v,g,_=features(spectrum(x,p),p,c,nominal)
        y,q=align_sample_grid(x,p,j['original_samples']); av,ag,_=features(spectrum(y,q),q,c,nominal);aligned=extract_formula(y,q,c)
        # DCT norm changes approximately with square root of frame-length ratio.
        reference_gamma=cleang*np.sqrt((len(x)//p['n_bits'])/(j['original_samples']//p['n_bits']))
        err=lambda a,b:float(np.mean(decode(a,b,c.quantizer)!=bits))
        gc=calibrate(base['features'],base['gamma']); ac=calibrate(aligned['features'],aligned['gamma'])
        row=dict(case=i,source=j['source'],bps=j['bps'],attack=j['attack'],condition=j['condition']['name'],factor=j['factor'],auto=err(base['features'],base['gamma']),nominal=err(v,g),original_gamma=err(v,reference_gamma),aligned_nominal=err(av,ag),aligned_original_gamma=err(av,cleang),aligned_auto=err(aligned['features'],aligned['gamma']),calibrated_auto=err(base['features'],gc),aligned_calibrated=err(aligned['features'],ac),gamma_ratio=g/reference_gamma,aligned_gamma_ratio=ag/cleang,feature_mae=float(np.mean(abs(av/ag-cleanv/cleang))),clean_check=err(cleanv,cleang))
        rows.append(row)
        for k in range(len(bits)):details.append(dict(case=i,frame=k+1,bit=bits[k],clean_normalized=cleanv[k]/cleang,received_normalized=v[k]/g,aligned_normalized=av[k]/ag,nominal_error=int(decode(v[k],g,c.quantizer)!=bits[k]),aligned_error=int(decode(av[k],ag,c.quantizer)!=bits[k])))
    for name,records in [('summary',rows),('frames',details)]:
        with (args.output/f'{name}.csv').open('w',newline='',encoding='utf-8') as f:w=csv.DictWriter(f,fieldnames=list(records[0]));w.writeheader();w.writerows(records)
    cols=['auto','nominal','original_gamma','aligned_nominal','aligned_original_gamma','aligned_auto','calibrated_auto','aligned_calibrated'];print(cols)
    for a in ('TSM','PSM'):
        for condition in ('fft512_lock0','fft512_lock1'):
            for bps in (30,40):
                subset=[r for r in rows if r['attack']==a and r['condition']==condition and r['bps']==bps];print(a,condition,bps,len(subset),*[round(100*np.mean([r[k] for r in subset]),3) for k in cols])
if __name__=='__main__':main()
