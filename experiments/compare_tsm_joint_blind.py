"""Blind TSM tail correction and Gamma calibration on saved attacks."""
import csv,json
from pathlib import Path
import numpy as np
from scipy.fft import dct
from scipy.io import loadmat
from scipy.signal import resample
from core.common import frame_audio
from experiments.paper_formula import Interpretation,features,decode,extract_formula
from experiments.diagnose_receiver_distortion import calibrate

def receiver(x,p,c,rate):
    n=p['n_bits']; inferred=round(n*p['fs']/rate); used=(inferred//n)*n
    keep=round(len(x)*used/inferred); cropped=x[:keep];target=max(n,round(keep/n)*n)
    corrected=resample(cropped,target) if keep!=target else cropped
    q=dict(p,fs=p['fs']*target/keep);result=extract_formula(corrected,q,c)
    g=calibrate(result['features'],result['gamma']); calibrated=decode(result['features'],g,c.quantizer)
    # Use a TSM-specific factor prior, not the actual attack rate. Select by lattice residual.
    spec=dct(frame_audio(corrected,n)[0],norm='ortho',axis=1);best=None
    for f in np.round(np.arange(.90,1.101,.02),2):
        v,step,_=features(spec,q,c,f); cg=calibrate(v,step); score=np.mean(abs((v/cg)%.5-.25))+.08*abs(np.log(cg/step))+.05*abs(np.log(f))
        if best is None or score<best[0]:best=(score,f,cg,decode(v,cg,c.quantizer))
    return result['bits'],calibrated,best[3],result['factor'],g/result['gamma'],best[1]

def main():
    out=Path('results/tsm_joint_blind_20261221');out.mkdir(exist_ok=False);rows=[]
    roots=[('duration',Path('results/native_durations_20261219')),('holdout',Path('results/native_conditions_holdout_20261219'))]
    for group,root in roots:
        jobs=json.loads((root/'manifest.json').read_text(encoding='utf-8'))['jobs']
        for i,j in enumerate(jobs,1):
            if j['attack']!='TSM' or j['profile']!='N_literal' or j['condition']['name']!='fft512_lock1':continue
            p=j['params'];c=Interpretation(**j['interpretation']);x=loadmat(root/f'case_{i:03d}.mat')['received'].ravel();result=receiver(x,p,c,j['bps']);bits=np.load(j['reference_npz'])['bits'];err=lambda b:float(np.mean(b!=bits))
            rows.append(dict(group=group,case=i,source=j['source'],bps=j['bps'],duration=j.get('duration',10),attack_factor=j['factor'],framing=err(result[0]),gamma_calibration=err(result[1]),joint_prior=err(result[2]),search_factor=result[3],gamma_multiplier=result[4],prior_factor=result[5]))
            if len(rows)%12==0:print('completed',len(rows),flush=True)
    with (out/'summary.csv').open('w',newline='',encoding='utf-8') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    for group,_ in roots:
        for rate in (30,40):
            for dur in sorted({r['duration'] for r in rows if r['group']==group}):
                r=[v for v in rows if v['group']==group and v['bps']==rate and v['duration']==dur];print(group,rate,dur,len(r),*[round(100*np.mean([v[k] for v in r]),3) for k in ('framing','gamma_calibration','joint_prior')])
if __name__=='__main__':main()
