"""Blind local frame phase and QIM feature fusion; previous blind factor is the only prior."""
import csv,json
from pathlib import Path
import numpy as np
from scipy.io import loadmat
from experiments.paper_formula import Interpretation,features,decode
from experiments.compare_psm_blind import spectrum,score
from experiments.diagnose_receiver_distortion import calibrate

def receive(x,p,c,f,offset):
    n=p['n_bits']; offsets=np.unique(np.clip(np.array([-32,-16,0,16,32])+offset,-48,48)); vs=[]; gs=[]
    for o in offsets:
        v,g,_=features(spectrum(x,n,int(o)),p,c,f);vs.append(v);gs.append(g)
    v=np.stack(vs);g=np.asarray(gs); normalized=v/g[:,None]; center=np.median(normalized,axis=0)
    # Robust multi-window feature mean; then recalibrate the common lattice.
    median_g=calibrate(center,1.); fused=decode(center,median_g,c.quantizer)
    # Weighted soft voting across window phases instead of averaging feature magnitudes.
    from experiments.paper_formula import quantize
    weights=[]; logits=[]
    for z in normalized:
        cg=calibrate(z,1.);d0=abs(z-quantize(z,0,cg,c.quantizer))/cg;d1=abs(z-quantize(z,1,cg,c.quantizer))/cg
        logits.append(np.clip(d0-d1,-.5,.5));weights.append(1./(.04+score(z,cg,1.)))
    vote=(np.average(logits,axis=0,weights=weights)>=0).astype(int)
    # Block-wise offset/gamma selection constrained by continuity and global prior.
    result=np.zeros(n,dtype=int);prev=int(offset)
    for start in range(0,n,160):
        stop=min(start+160,n);best=None
        for k,o in enumerate(offsets):
            z=normalized[k,start:stop]; cg=calibrate(z,median_g);sc=score(z,cg,median_g)+.00015*abs(o-prev)+.0001*abs(o-offset)
            if best is None or sc<best[0]:best=(sc,int(o),decode(z,cg,c.quantizer))
        result[start:stop]=best[2];prev=best[1]
    # Calibrate blocks on pooled feature, smooth scale to discourage spurious lattice minima.
    smooth=np.empty(n);prev=median_g
    for start in range(0,n,160):
        stop=min(start+160,n);z=center[start:stop];grid=median_g*np.linspace(.92,1.08,33);scores=np.mean(abs((z[None,:]/grid[:,None])%.5-.25),axis=1)+.12*abs(np.log(grid/median_g))+.08*abs(np.log(grid/prev));prev=grid[np.argmin(scores)];smooth[start:stop]=prev
    local=decode(center/smooth,1.,c.quantizer)
    return fused,vote,result,local

def main():
    base=list(csv.DictReader(open('results/psm_blind_20261221/summary.csv',encoding='utf-8')));dest=Path('results/psm_local_compensation_20261221');dest.mkdir(exist_ok=False);rows=[]
    for group,root in [('duration',Path('results/native_durations_20261219')),('holdout',Path('results/native_conditions_holdout_20261219'))]:
        jobs=json.loads((root/'manifest.json').read_text(encoding='utf-8'))['jobs']
        for row in base:
            if row['group']!=group or row['bps']!='40':continue
            i=int(row['case']);j=jobs[i-1];p=j['params'];c=Interpretation(**j['interpretation']);x=loadmat(root/f'case_{i:03d}.mat')['received'].ravel();r=receive(x,p,c,float(row['joint_factor']),int(row['offset_samples']));bits=np.load(j['reference_npz'])['bits'];err=lambda b:float(np.mean(b!=bits));rows.append(dict(**row,fused=err(r[0]),vote=err(r[1]),local_offset=err(r[2]),local_gamma=err(r[3])))
            if len(rows)%12==0:print('completed',len(rows),flush=True)
    with (dest/'summary.csv').open('w',newline='',encoding='utf-8') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    for group in ('duration','holdout'):
        for d in sorted(set(x['duration'] for x in rows if x['group']==group)):
            a=[x for x in rows if x['group']==group and x['duration']==d];print(group,d,len(a),*[round(100*np.mean([float(x[k]) for x in a]),3) for k in ['offset','fused','vote','local_offset','local_gamma']])
if __name__=='__main__':main()
