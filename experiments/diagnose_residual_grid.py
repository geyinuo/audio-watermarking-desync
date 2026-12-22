import csv,json
from pathlib import Path
import numpy as np
from scipy.io import loadmat
from scipy.fft import dct
from core.common import frame_audio
from experiments.paper_formula import Interpretation,features,decode,extract_formula
root=Path('results/native_conditions_holdout_20261219'); out=Path('results/residual_diagnosis_20261221'); out.mkdir(exist_ok=True)
jobs=json.loads((root/'manifest.json').read_text(encoding='utf-8'))['jobs']; summaries=[]; curves=[]; frames=[]
for i,j in enumerate(jobs,1):
 if j['profile']!='N_literal' or j['condition']['name'] not in ('fft512_lock0','fft512_lock1'): continue
 p=j['params']; c=Interpretation(**j['interpretation']); x=loadmat(root/f'case_{i:03d}.mat')['received'].ravel(); bits=np.load(j['reference_npz'])['bits']; spectrum=dct(frame_audio(x,p['n_bits'])[0],norm='ortho',axis=1)
 truth=j['factor'] if j['attack']=='PSM' else 1.; candidates=[]
 for f in np.round(np.arange(.5,1.501,.02),2):
  v,g,_=features(spectrum,p,c,f); err=decode(v,g,c.quantizer)!=bits; residual=float(abs(v%(g/2)-g/4).sum()/g); candidates.append((f,residual,err,v,g)); curves.append(dict(case=i,factor=f,residual=residual,ber=err.mean(),gamma=g))
 best=min(candidates,key=lambda q:q[1]); oracle=min(candidates,key=lambda q:abs(q[0]-truth)); minber=min(candidates,key=lambda q:q[2].mean()); base=extract_formula(x,p,c); assert abs(base['factor']-best[0])<1e-8 and np.array_equal(base['bits']!=bits,best[2])
 summaries.append(dict(case=i,source=j['source'],bps=j['bps'],condition=j['condition']['name'],attack=j['attack'],attack_factor=j['factor'],nominal_factor=truth,selected_factor=best[0],auto_ber=best[2].mean(),nominal_ber=oracle[2].mean(),auto_residual=best[1],nominal_residual=oracle[1],best_grid_ber=minber[2].mean(),best_grid_factor=minber[0],nominal_rank=1+sum(q[1]<oracle[1] for q in candidates)))
 for k,b in enumerate(bits): frames.append(dict(case=i,frame=k+1,bit=b,auto_error=int(best[2][k]),nominal_error=int(oracle[2][k]),auto_feature=best[3][k],nominal_feature=oracle[3][k]))
for name,rows in [('summary',summaries),('curves',curves),('frames',frames)]:
 with (out/f'{name}.csv').open('w',newline='',encoding='utf-8') as f: w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
print('cases',len(summaries),'candidates',len(curves),'frames',len(frames))
for a in ['TSM','PSM']:
 for c in ['fft512_lock0','fft512_lock1']:
  r=[s for s in summaries if s['attack']==a and s['condition']==c and s['bps']==40]; print(a,c,len(r),*[round(100*np.mean([s[k] for s in r]),3) for k in ['auto_ber','nominal_ber','best_grid_ber']])
