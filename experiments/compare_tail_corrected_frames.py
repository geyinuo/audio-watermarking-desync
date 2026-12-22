"""Compare fixed-width and rounded cumulative boundaries on saved TSM files."""
import csv,json
from pathlib import Path
import numpy as np
from scipy.fft import dct
from scipy.io import loadmat
from scipy.signal import resample
from experiments.paper_formula import Interpretation,extract_formula,indices,decode
from core.aligned_extract import align_sample_grid

def variable_extract(x,p,c):
    n=p['n_bits']; edges=np.floor(np.arange(n+1)*len(x)/n+.5).astype(int); widths=np.diff(edges); groups=[]
    for width in np.unique(widths):
        ids=np.flatnonzero(widths==width);frames=x[edges[ids,None]+np.arange(width)]; groups.append((ids,width,dct(frames,norm='ortho',axis=1)))
    best=None
    for f in np.round(np.arange(.5,1.501,.02),2):
        low=np.empty(n);mid=np.empty(n)
        for ids,width,s in groups:
            # Normalize the small frame-width difference in orthonormal DCT norms.
            scale=np.sqrt((len(x)/n)/width)
            low[ids]=np.linalg.norm(s[:,indices(width,p['f1']*f,p['f2']*f,p['fs'],c)],axis=1)*scale
            mid[ids]=np.linalg.norm(s[:,indices(width,p['f3']*f,p['f4']*f,p['fs'],c)],axis=1)*scale
        g=p['k']*(low.mean() if c.step=='mean' else low.sum());r=np.sum(abs(mid%(g/2)-g/4))/g
        if best is None or r<best[0]:best=(r,f,decode(mid,g,c.quantizer))
    return best[1],best[2]

def main():
    root=Path('results/native_durations_20261219');out=Path('results/tail_corrected_frames_20261221');out.mkdir(exist_ok=False)
    jobs=json.loads((root/'manifest.json').read_text(encoding='utf-8'))['jobs'];rows=[]
    for i,j in enumerate(jobs,1):
        if j['attack']!='TSM' or j['profile']!='N_literal' or j['condition']['name']!='fft512_lock1' or j['bps']!=40:continue
        p=j['params'];c=Interpretation(**j['interpretation']);x=loadmat(root/f'case_{i:03d}.mat')['received'].ravel();bits=np.load(j['reference_npz'])['bits'];original=int(j['duration']*p['fs']);n=p['n_bits']
        base=extract_formula(x,p,c);vf,vb=variable_extract(x,p,c)
        inferred=round(n*p['fs']/j['bps']); embedded=(inferred//n)*n; keep=round(len(x)*embedded/inferred); cropped=x[:keep]
        tf,tb=variable_extract(cropped,p,c)
        target_tail=max(n,round(len(cropped)/n)*n); z_tail=resample(cropped,target_tail); pt=dict(p,fs=p['fs']*target_tail/len(cropped)); tail_blind=extract_formula(z_tail,pt,c)
        # Alternative: globally resample to the nearest multiple of bit count, using no original length.
        target=max(n,round(len(x)/n)*n);z=resample(x,target) if target!=len(x) else x;qp=dict(p,fs=p['fs']*target/len(x));blind=extract_formula(z,qp,c)
        y,q=align_sample_grid(x,p,original);oracle=extract_formula(y,q,c);err=lambda b:float(np.mean(b!=bits))
        rows.append(dict(case=i,source=j['source'],bps=j['bps'],duration=j['duration'],factor=j['factor'],received_samples=len(x),discarded=len(x)%n,baseline=err(base['bits']),rounded=err(vb),blind_resample=err(blind['bits']),original_length=err(oracle['bits']),inferred_tail=inferred-embedded,removed_tail=len(x)-keep,tail_rounded=err(tb),tail_resample=err(tail_blind['bits']),rounded_factor=vf,baseline_factor=base['factor']))
        if len(rows)%12==0:print('completed',len(rows),flush=True)
    with (out/'summary.csv').open('w',newline='',encoding='utf-8') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    for rate in (40,):
        for duration in (10,30,60,120):
            r=[v for v in rows if v['bps']==rate and v['duration']==duration];print(rate,duration,len(r),*[round(100*np.mean([v[k] for v in r]),3) for k in ('baseline','rounded','tail_rounded','tail_resample','original_length')])
if __name__=='__main__':main()
