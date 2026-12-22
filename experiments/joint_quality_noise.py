"""Fixed-config BER/SNR/PEAQ screening. Results never overwrite old batches.

prepare creates native attack and quality manifests; run MATLAB functions
native_duration_batch and native_duration_quality, then collect. Each row
joins metrics of exactly the same embedding; all candidates are retained.
"""
import argparse
import csv
import hashlib
import json
from dataclasses import asdict
from pathlib import Path
import numpy as np
from scipy.io import savemat, loadmat, wavfile
from scipy.signal import resample_poly
from scipy.fft import dct,idct
from scipy.ndimage import gaussian_filter1d
from attacks import apply_attack
from config import PARAMS
from core.crypto import encrypt
from core.aligned_extract import align_sample_grid
from experiments.paper_formula import Interpretation, embed_formula, extract_formula,features,quantize
from experiments.run_experiments import load_wav
from metrics import snr

CONFIGS=[('literal',.23),('zero_bit0',.23),('zero_bit0',.12),('zero_bit0',.07),('zero_bit0',.03)]


def write_csv(path,rows):
    with Path(path).open('x',newline='',encoding='utf-8') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)


def local_embed(host,bits,p,choice,group):
    width=len(host)//len(bits);marked=host.copy()
    for start in range(0,len(bits),group):
        stop=min(start+group,len(bits));a,b=start*width,stop*width
        marked[a:b],_=embed_formula(host[a:b],bits[start:stop],dict(p,n_bits=stop-start),choice)
    return marked,{}


def weighted_embed(host,bits,p,choice):
    width=len(host)//len(bits);s=dct(host[:width*len(bits)].reshape(len(bits),width),norm='ortho',axis=1)
    norms,gamma,mid=features(s,p,choice);target=quantize(norms,bits,gamma,choice.quantizer)
    v=s[:,mid].copy();w=gaussian_filter1d(v*v,2,axis=1,mode='nearest')
    w+=np.maximum(w.mean(axis=1,keepdims=True)*.01,1e-20);w/=w.max(axis=1,keepdims=True)
    lower=np.where(target>=norms,-1+1e-12,0.);upper=np.where(target>=norms,0.,1.)
    for _ in range(60):
        more=np.linalg.norm(v/(1+upper[:,None]*w),axis=1)>target
        if not more.any():break
        upper[more]*=2
    for _ in range(65):
        m=(lower+upper)/2;more=np.linalg.norm(v/(1+m[:,None]*w),axis=1)>target
        lower=np.where(more,m,lower);upper=np.where(more,upper,m)
    adjusted=v/(1+((lower+upper)/2)[:,None]*w)
    tiny=(norms>0)&(norms<target*1e-8);adjusted[tiny]=v[tiny]*(target[tiny]/norms[tiny])[:,None]
    zero=norms==0;adjusted[zero]=0;adjusted[zero,0]=target[zero]
    if not np.allclose(np.linalg.norm(adjusted,axis=1),target,rtol=1e-9,atol=1e-12):raise ValueError('norm constraint failed')
    s[:,mid]=adjusted;y=host.copy();y[:width*len(bits)]=idct(s,norm='ortho',axis=1).ravel()
    return y,{}


def local_extract(audio,p,choice,group,compensated):
    width=len(audio)//p['n_bits'];parts=[]
    for start in range(0,p['n_bits'],group):
        stop=min(start+group,p['n_bits'])
        parts.append(extract_formula(audio[start*width:stop*width],dict(p,n_bits=stop-start),
                                    choice,noise_compensation=compensated)['bits'])
    return dict(bits=np.concatenate(parts))


def prepare(args):
    root=args.output.resolve();root.mkdir(parents=True,exist_ok=False)
    embeds=[];noise=[];jobs=[]
    for path in args.wav:
        host=load_wav(path,44100);genre=path.stem.split('_')[0]
        rate=30 if genre in ('blues','classical','hip-hop') else 40
        bits=encrypt(np.random.default_rng(args.seed).integers(0,2,round(len(host)*rate/44100)))
        strengths=getattr(args,'strengths',None)
        configs=([('weighted',k) for k in strengths] if strengths else [('nearest',.23),('nearest',.18),('weighted',.23),('weighted',.18)]) if args.weighted else ([('literal',.23),('zero_bit0',.23),('zero_bit0',.12)] if args.local else CONFIGS)
        for mode,k in configs:
            p=dict(PARAMS,n_bits=len(bits),k=k);choice=Interpretation(mapping='N',endpoints='matlab',quantizer='nearest' if mode=='weighted' else mode)
            marked,meta=local_embed(host,bits,p,choice,rate) if args.local else embed_formula(host,bits,p,choice)
            if mode=='weighted':marked,meta=weighted_embed(host,bits,p,choice)
            i=len(embeds)+1
            ref=root/f'reference_{i:02d}.wav';test=root/f'marked_{i:02d}.wav';mat=root/f'input_{i:02d}.mat'
            wavfile.write(ref,48000,resample_poly(host,160,147).astype(np.float32))
            wavfile.write(test,48000,resample_poly(marked,160,147).astype(np.float32))
            savemat(mat,dict(marked=marked[:,None]),do_compression=True)
            np.savez_compressed(root/f'reference_{i:02d}.npz',bits=bits)
            e=dict(index=i,source=path.name,genre=genre,bps=rate,profile=f'N_{mode}_k{k}'+('_local1s' if args.local else ''),k=k,local_group=rate if args.local else 0,
                   duration=len(host)/44100,original_samples=len(host),seed=args.seed,params=p,
                   interpretation=asdict(choice),snr_db=snr(host,marked),peak=float(abs(marked).max()),
                   source_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                   input_mat=str(mat),reference_wav=str(ref),marked_wav=str(test),
                   reference_npz=str(root/f'reference_{i:02d}.npz'))
            embeds.append(e)
            for name,level in [('NONE',None),('AWGN25',25),('AWGN20',20),('AWGN15',15)]:
                audio=marked if level is None else apply_attack(marked,'AWGN',snr_db=level,seed=args.seed)
                for compensated in (False,True):
                    try:
                        result=local_extract(audio,p,choice,rate,compensated) if args.local else extract_formula(audio,p,choice,noise_compensation=compensated)
                        error=float(np.mean(bits!=result['bits']));failure=''
                    except ValueError as exc:error=None;failure=str(exc)
                    noise.append(dict(index=i,source=path.name,profile=e['profile'],bps=rate,attack=name,
                                      compensated=compensated,ber=error,error=failure))
            for attack in ('TSM','PSM'):
                for factor in (.8,.9,1.1,1.2):
                    jobs.append(dict(**e,attack=attack,factor=factor,
                                     condition=dict(name='fft512_lock1',n_fft=512,lock_phase=True)))
            print(f'EMBED {i} {path.name} {e["profile"]}',flush=True)
    write_csv(root/'noise.csv',noise)
    (root/'embeds.json').write_text(json.dumps(embeds,indent=2))
    (root/'manifest.json').write_text(json.dumps(dict(jobs=jobs,configs=configs,seed=args.seed,
        note='Fixed global configs, full payload retained, float attack chain; optional noise receiver and original-length alignment are extensions.'),indent=2))
    (root/'quality_manifest.json').write_text(json.dumps(dict(jobs=embeds,
        peaq_dir=str(Path('results/peaq_dependency/compatible').resolve()),
        compat_dir=str(Path('experiments/matlab_compat').resolve())),indent=2))


def collect(args):
    root=args.output;embeds=json.loads((root/'embeds.json').read_text())
    quality=json.loads((root/'quality.json').read_text())
    if len(quality)!=len(embeds) or any(q['error'] or q['odg'] is None for q in quality):
        raise ValueError('PEAQ incomplete or failed')
    noise=list(csv.DictReader((root/'noise.csv').open()))
    jobs=json.loads((root/'manifest.json').read_text())['jobs'];native=[]
    for i,j in enumerate(jobs,1):
        audio=loadmat(root/f'case_{i:03d}.mat')['received'].ravel()
        with np.load(j['reference_npz']) as ref:bits=ref['bits']
        for aligned in (False,True):
            x,p=align_sample_grid(audio,j['params'],j['original_samples']) if aligned else (audio,j['params'])
            choice=Interpretation(**j['interpretation'])
            out=local_extract(x,p,choice,j['local_group'],True) if j.get('local_group') else extract_formula(x,p,choice,noise_compensation=True)
            native.append(dict(index=j['index'],source=j['source'],profile=j['profile'],bps=j['bps'],
                attack=j['attack'],factor=j['factor'],aligned=aligned,ber=float(np.mean(out['bits']!=bits))))
        if i%40==0:print('DECODE',i,len(jobs),flush=True)
    write_csv(root/'native_ber.csv',native)
    rows=[]
    for e,q in zip(embeds,quality):
        assert e['source']==q['source'] and e['index']==q['index']
        r={k:e[k] for k in ('index','source','profile','bps','duration','snr_db','peak')}
        r.update(odg=q['odg'],self_odg=q['self_odg'])
        for n in noise:
            if int(n['index'])==e['index']:
                r[n['attack']+('_comp' if n['compensated']=='True' else '_base')]=float(n['ber']) if n['ber'] else None
        for attack in ('TSM','PSM'):
            for aligned in (False,True):
                vals=[n['ber'] for n in native if n['index']==e['index'] and n['attack']==attack and n['aligned']==aligned]
                r[attack+('_aligned' if aligned else '_plain')]=float(np.mean(vals))
        rows.append(r)
    write_csv(root/'joint_metrics.csv',rows)


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('mode',choices=['prepare','collect'])
    ap.add_argument('--output',type=Path,required=True);ap.add_argument('--seed',type=int,default=721)
    ap.add_argument('--local',action='store_true',help='Extension: Gamma independently computed per nominal second')
    ap.add_argument('--weighted',action='store_true',help='Nearest vs weighted norm-preserving reconstruction')
    ap.add_argument('--strengths',type=float,nargs='+',help='Explicit weighted embedding strength sweep')
    ap.add_argument('--wav',type=Path,nargs='*');args=ap.parse_args()
    (prepare if args.mode=='prepare' else collect)(args)
