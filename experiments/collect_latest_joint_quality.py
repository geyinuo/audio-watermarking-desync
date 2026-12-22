"""Compare fixed weighted strength candidates using the latest receiver per attack."""
import argparse,csv,json,statistics,time
from pathlib import Path
from scipy.io import loadmat
import numpy as np
from experiments.paper_formula import Interpretation
from experiments.compare_tsm_joint_blind import receiver as tsm_receiver
from experiments.compare_psm_blind import receive as psm_receiver
from experiments.compare_psm_local_compensation import receive as psm_local

def read(path):return json.loads(path.read_text(encoding='utf-8'))
def save(path,rows):
    with path.open('w',newline='',encoding='utf-8') as f:w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--existing-only',action='store_true');args=ap.parse_args()
    out=Path('results/joint_latest_receiver_20261221'); attacks=[]; metrics=[]
    roots=(Path('results/joint_quality_weighted_20261220'),) if args.existing_only else (Path('results/joint_quality_weighted_20261220'),out)
    prefix='existing_' if args.existing_only else 'latest_'
    for root in roots:
        if root==out:
            deadline=time.monotonic()+1800
            while not ((root/'complete.json').exists() and (root/'quality_complete.json').exists()):
                if time.monotonic()>deadline:raise TimeoutError('MATLAB attack or quality batch incomplete')
                time.sleep(5)
        embeds=read(root/'embeds.json');quality=read(root/'quality.json');noise=list(csv.DictReader((root/'noise.csv').open(encoding='utf-8'))); jobs=read(root/'manifest.json')['jobs'];expected={e['index']:e for e in embeds if e['profile'].startswith('N_weighted')}
        assert all(not q['error'] and q['odg'] is not None for q in quality)
        for i,j in enumerate(jobs,1):
            if j['index'] not in expected:continue
            p=j['params'];c=Interpretation(**j['interpretation']);x=loadmat(root/f'case_{i:03d}.mat')['received'].ravel()
            if j['attack']=='TSM':bits_hat=tsm_receiver(x,p,c,j['bps'])[2]
            else:
                result=psm_receiver(x,p,c);bits_hat=result['offset']
                if j['bps']==40:bits_hat=psm_local(x,p,c,result['joint_factor'],result['offset_samples'])[2]
            bits=np.load(j['reference_npz'])['bits'];attacks.append(dict(batch=root.name,index=j['index'],profile=j['profile'],source=j['source'],bps=j['bps'],attack=j['attack'],factor=j['factor'],ber=float(np.mean(bits_hat!=bits))))
            if len(attacks)%24==0:print('DECODE',len(attacks),flush=True)
        for e in expected.values():
            q=quality[e['index']-1];assert q['source']==e['source'];a=[x for x in attacks if x['batch']==root.name and x['index']==e['index']];n=[x for x in noise if int(x['index'])==e['index'] and x['compensated']=='True'];row=dict(source=e['source'],bps=e['bps'],k=e['k'],snr=e['snr_db'],odg=q['odg'],self_odg=q['self_odg'])
            for v in n:row[v['attack']]=float(v['ber'])
            for attack in ('TSM','PSM'):row[attack]=statistics.mean(x['ber'] for x in a if x['attack']==attack)
            metrics.append(row)
    save(out/f'{prefix}attack_ber.csv',attacks);save(out/f'{prefix}joint_metrics.csv',metrics);summary=[]
    for b in (30,40):
        for k in sorted({r['k'] for r in metrics},reverse=True):
            a=[r for r in metrics if r['bps']==b and r['k']==k];row=dict(bps=b,k=k,count=len(a),**{c:statistics.mean(r[c] for r in a) for c in ['snr','odg','NONE','AWGN25','AWGN20','AWGN15','TSM','PSM']});summary.append(row);print(row,flush=True)
    save(out/f'{prefix}summary.csv',summary)
if __name__=='__main__':main()
