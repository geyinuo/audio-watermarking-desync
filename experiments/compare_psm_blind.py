"""PSM diagnosis and blind receiver compensation on saved multi-duration waveforms."""
import csv,json
from pathlib import Path
import numpy as np
from scipy.fft import dct
from scipy.io import loadmat
from core.common import frame_audio
from experiments.paper_formula import Interpretation,features,decode,extract_formula
from experiments.diagnose_receiver_distortion import calibrate

GRID=np.linspace(.85,1.15,61)
def score(v,g,prior):
    return float(np.mean(abs((v/g)%.5-.25))+.08*abs(np.log(g/prior)))
def spectrum(x,n,offset=0,subset=None):
    width=len(x)//n; ids=np.arange(n) if subset is None else subset
    padded=np.pad(x,(64,64)); return dct(padded[64+offset+ids[:,None]*width+np.arange(width)],norm='ortho',axis=1)
def receive(x,p,c):
    n=p['n_bits'];s=spectrum(x,n);base=extract_formula(x,p,c);v,g,_=features(s,p,c,base['factor']);cal=calibrate(v,g)
    # Joint factor/Gamma search. Coarse screen using evenly sampled frames, then full data on shortlisted factors.
    ids=np.unique(np.linspace(0,n-1,min(n,240)).astype(int)); screened=[]
    for f in np.round(np.arange(.5,1.501,.02),2):
        vv,gg,_=features(s[ids],p,c,f);cg=calibrate(vv,gg);screened.append((score(vv,cg,gg),f))
    candidates=set([base['factor']]);
    for _,f in sorted(screened)[:5]:
        candidates.update(np.round(np.arange(max(.5,f-.02),min(1.5,f+.02)+.001,.01),2))
    best=None
    for f in sorted(candidates):
        vv,gg,_=features(s,p,c,f);cg=calibrate(vv,gg);sc=score(vv,cg,gg)
        if best is None or sc<best[0]:best=(sc,f,vv,cg,gg)
    _,f,vv,cg,gg=best
    # Global offset estimated blindly in samples. Local gamma correction in contiguous 200-frame blocks.
    offsets=[]
    for o in range(-48,49,8):
        ss=spectrum(x,n,o,ids);sv,sg,_=features(ss,p,c,f);gfit=calibrate(sv,sg);offsets.append((score(sv,gfit,sg)+.0003*abs(o),o))
    o=min(offsets)[1];ss=spectrum(x,n,o);ov,og,_=features(ss,p,c,f);oc=calibrate(ov,og)
    block=np.empty(n,dtype=int)
    for start in range(0,n,200):
        z=ov[start:start+200];local=calibrate(z,oc); block[start:start+len(z)]=decode(z,local,c.quantizer)
    return dict(base=base['bits'],cal=decode(v,cal,c.quantizer),joint=decode(vv,cg,c.quantizer),offset=decode(ov,oc,c.quantizer),block=block,est=base['factor'],joint_factor=f,offset_samples=o,gamma_ratio=cg/gg,spectrum=s)

def main():
    dest=Path('results/psm_blind_20261221');dest.mkdir(exist_ok=False);rows=[]
    for group,root in [('duration',Path('results/native_durations_20261219')),('holdout',Path('results/native_conditions_holdout_20261219'))]:
        jobs=json.loads((root/'manifest.json').read_text(encoding='utf-8'))['jobs']
        for i,j in enumerate(jobs,1):
            if j['attack']!='PSM' or j['profile']!='N_literal' or j['condition']['name']!='fft512_lock1':continue
            p=j['params'];c=Interpretation(**j['interpretation']);x=loadmat(root/f'case_{i:03d}.mat')['received'].ravel();r=receive(x,p,c);bits=np.load(j['reference_npz'])['bits'];err=lambda b:float(np.mean(b!=bits));nv,ng,_=features(r['spectrum'],p,c,j['factor']);nc=calibrate(nv,ng)
            rows.append(dict(group=group,case=i,source=j['source'],bps=j['bps'],duration=j.get('duration',10),attack_factor=j['factor'],received_samples=len(x),inferred_samples=round(p['n_bits']*p['fs']/j['bps']),baseline=err(r['base']),gamma=err(r['cal']),joint=err(r['joint']),offset=err(r['offset']),block=err(r['block']),nominal=err(decode(nv,ng,c.quantizer)),nominal_cal=err(decode(nv,nc,c.quantizer)),estimated_factor=r['est'],joint_factor=r['joint_factor'],offset_samples=r['offset_samples'],gamma_ratio=r['gamma_ratio']))
            if len(rows)%12==0:print('completed',len(rows),flush=True)
    with (dest/'summary.csv').open('w',newline='',encoding='utf-8') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    cols=['baseline','gamma','joint','offset','block','nominal','nominal_cal'];print(cols)
    for group in ('duration','holdout'):
        for rate in (30,40):
            for dur in sorted({r['duration'] for r in rows if r['group']==group}):
                sub=[r for r in rows if r['group']==group and r['bps']==rate and r['duration']==dur];print(group,rate,dur,len(sub),*[round(100*np.mean([r[k] for r in sub]),3) for k in cols])
if __name__=='__main__':main()
