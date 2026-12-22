import csv,json
from pathlib import Path
import numpy as np
from scipy.io import loadmat
from experiments.compare_psm_blind import spectrum
from experiments.paper_formula import Interpretation,features,decode,indices
from experiments.diagnose_receiver_distortion import calibrate
root=Path('results/native_durations_20261219');jobs=json.loads((root/'manifest.json').read_text(encoding='utf-8'))['jobs']; rows=[]
for r in csv.DictReader(open('results/psm_blind_20261221/summary.csv',encoding='utf-8')):
 if r['group']!='duration' or r['bps']!='40':continue
 i=int(r['case']);j=jobs[i-1];p=j['params'];c=Interpretation(**j['interpretation']);n=p['n_bits'];x=loadmat(root/f'case_{i:03d}.mat')['received'].ravel();clean=loadmat(j['input_mat'])['marked'].ravel();bits=np.load(j['reference_npz'])['bits'];s0=spectrum(clean,n);s1=spectrum(x,n,int(r['offset_samples']));f=float(r['joint_factor']);m0,g0,_=features(s0,p,c);m1,g1,_=features(s1,p,c,f);gfit=calibrate(m1,g1);pred=decode(m1,gfit,c.quantizer);lo0=np.linalg.norm(s0[:,indices(s0.shape[1],p['f1'],p['f2'],p['fs'],c)],axis=1);lo1=np.linalg.norm(s1[:,indices(s1.shape[1],p['f1']*f,p['f2']*f,p['fs'],c)],axis=1)
 for k in range(0,n,400):
  q=slice(k,min(n,k+400)); a=lo1[q].sum()/lo0[q].sum();b=m1[q].sum()/m0[q].sum();zero=m0[q]/g0<.5; e=pred[q]!=bits[q];rows.append(dict(case=i,source=r['source'],duration=r['duration'],factor=r['attack_factor'],block=k//400+1,ber=e.mean(),low_ratio=a,mid_ratio=b,relative=b/a,clean_gamma=g0,received_gamma=g1,normalized_mae=np.mean(abs(m1[q]/gfit-m0[q]/g0)),zero_fraction=zero.mean(),zero_ber=e[zero].mean() if zero.any() else '',nonzero_ber=e[~zero].mean() if (~zero).any() else ''))
out=Path('results/psm_local_diagnostic_20261221');out.mkdir(exist_ok=True)
with (out/'blocks.csv').open('w',newline='',encoding='utf-8') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
for genre in ['jazz','pop','rock']:
 for d in ['30','60','120']:
  a=[x for x in rows if x['source'].startswith(genre) and x['duration']==d];print(genre,d,len(a),*[round(np.mean([x[k] for x in a]),3) for k in ['ber','relative','normalized_mae','zero_fraction']],round(np.std([x['relative'] for x in a]),3))
