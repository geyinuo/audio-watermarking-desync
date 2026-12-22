"""Measure low/mid feature scaling and test development-only Gamma correction."""
import csv,json
from pathlib import Path
import numpy as np
from scipy.io import loadmat
from scipy.fft import dct
from core.common import frame_audio
from core.aligned_extract import align_sample_grid
from experiments.paper_formula import Interpretation,features,indices,decode,extract_formula

def bands(x,p,c,f):
    s=dct(frame_audio(x,p['n_bits'])[0],norm='ortho',axis=1)
    v,g,_=features(s,p,c,f)
    low=np.linalg.norm(s[:,indices(s.shape[1],p['f1']*f,p['f2']*f,p['fs'],c)],axis=1)
    return low,v,g

def measure(root,split):
    jobs=json.loads((root/'manifest.json').read_text(encoding='utf-8'))['jobs'];out=[];frames=[];cache={}
    for i,j in enumerate(jobs,1):
        if j['profile']!='N_literal' or j['condition']['name'] not in ('fft512_lock0','fft512_lock1'):continue
        p=j['params'];c=Interpretation(**j['interpretation']);key=j['input_mat']
        if key not in cache:
            clean=loadmat(key)['marked'].ravel();cache[key]=(*bands(clean,p,c,1),np.load(j['reference_npz'])['bits'])
        l0,m0,g0,bits=cache[key];x=loadmat(root/f'case_{i:03d}.mat')['received'].ravel()
        # Use the original duration as side information for TSM; PSM is unchanged.
        y,q=align_sample_grid(x,p,j['original_samples']) if j['attack']=='TSM' else (x,p)
        nominal=j['factor'] if j['attack']=='PSM' else 1.
        l,m,g=bands(y,q,c,nominal); auto=extract_formula(y,q,c)
        # Median across non-negligible clean features; avoid unstable ratios near zero.
        lm=l0>np.quantile(l0,.1);mm=m0>np.quantile(m0,.1)
        lr=float(l.sum()/l0.sum()); mr=float(m.sum()/m0.sum()); med=float(np.median(m[mm]/m0[mm])); ratio=mr/lr
        err=lambda v,h:float(np.mean(decode(v,h,c.quantizer)!=bits))
        row=dict(split=split,case=i,source=j['source'],attack=j['attack'],condition=j['condition']['name'],bps=j['bps'],factor=j['factor'],low_ratio=lr,mid_ratio=mr,mid_median_ratio=med,relative_ratio=ratio,low_ratio_iqr=float(np.quantile((l[lm]/l0[lm]),.75)-np.quantile((l[lm]/l0[lm]),.25)),mid_ratio_iqr=float(np.quantile((m[mm]/m0[mm]),.75)-np.quantile((m[mm]/m0[mm]),.25)),nominal_ber=err(m,g),oracle_ratio_ber=err(m,g*ratio),auto_ber=err(auto['features'],auto['gamma']),auto_factor=auto['factor'])
        out.append((row,bits,c,auto,m,g))
        for k in range(len(bits)):frames.append(dict(split=split,case=i,source=j['source'],frame=k+1,low_before=l0[k],low_after=l[k],mid_before=m0[k],mid_after=m[k],bit=bits[k]))
    return out,frames

def save(path,rows):
    with path.open('w',newline='',encoding='utf-8') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def main():
    dest=Path('results/feature_ratio_condition_20261221');dest.mkdir(exist_ok=False)
    dev,df=measure(Path('results/native_conditions_20261219'),'development'); print('development',len(dev),flush=True)
    hold,hf=measure(Path('results/native_conditions_holdout_20261219'),'holdout');print('holdout',len(hold),flush=True)
    # Learn one gain per known attack class and rate, pooling all factors and both window settings.
    gains={}
    for attack in ('TSM','PSM'):
        for rate in (30,40):
            gains[(attack,rate)]=float(np.median([r['relative_ratio'] for r,*_ in dev if r['attack']==attack and r['bps']==rate]))
    condition_gains={}
    for attack in ('TSM','PSM'):
        for rate in (30,40):
            for condition in ('fft512_lock0','fft512_lock1'):
                condition_gains[(attack,rate,condition)]=float(np.median([r['relative_ratio'] for r,*_ in dev if r['attack']==attack and r['bps']==rate and r['condition']==condition]))
    for row,bits,c,auto,m,g in dev+hold:
        gain=gains[(row['attack'],row['bps'])];row['learned_gain']=gain;row['learned_nominal_ber']=float(np.mean(decode(m,g*gain,c.quantizer)!=bits));row['learned_auto_ber']=float(np.mean(decode(auto['features'],auto['gamma']*gain,c.quantizer)!=bits))
        cg=condition_gains[(row['attack'],row['bps'],row['condition'])];row['condition_gain']=cg;row['condition_auto_ber']=float(np.mean(decode(auto['features'],auto['gamma']*cg,c.quantizer)!=bits))
        # Blind lattice fit with a development-derived prior and regularization.
        grid=np.linspace(.85,1.15,61); z=auto['features'][None,:]/(auto['gamma']*grid[:,None]); scores=np.mean(abs(z%.5-.25),axis=1)+.08*abs(np.log(grid/cg)); fit=grid[np.argmin(scores)];row['prior_fit_gain']=float(fit);row['prior_fit_ber']=float(np.mean(decode(auto['features'],auto['gamma']*fit,c.quantizer)!=bits))
    save(dest/'cases.csv',[r[0] for r in dev+hold]);save(dest/'frames.csv',df+hf)
    cols=['low_ratio','mid_ratio','relative_ratio','mid_ratio_iqr','nominal_ber','oracle_ratio_ber','auto_ber','learned_auto_ber','condition_gain','condition_auto_ber','prior_fit_ber']; print(cols)
    for attack in ('TSM','PSM'):
        for rate in (30,40):
            for cond in ('fft512_lock0','fft512_lock1'):
                subset=[r for r,*_ in hold if r['attack']==attack and r['bps']==rate and r['condition']==cond]; print(attack,rate,cond,'gain',round(gains[(attack,rate)],4),*[round(np.mean([r[k] for r in subset]),4) for k in cols])
if __name__=='__main__':main()
