"""Paired post-localization calibration; candidate fits never receive bits."""
import argparse
from concurrent.futures import ThreadPoolExecutor, ProcessPoolExecutor
import csv
import json
from pathlib import Path
import numpy as np
from attacks import apply_attack
from config import PARAMS
from core.crypto import encrypt
from core.embed import embed
from core.robust_extract import extract_robust, calibrate_features
from core.lattice_equalizer import equalize_lattice
from experiments.compare_strength import select_strength
from experiments.compare_temporal import rubberband
from experiments.run_experiments import load_wav
from metrics import ber


def score_result(result,bits,row):
    gain=calibrate_features(result,allow_offset=False)
    affine=calibrate_features(result,allow_offset=True)
    joint=equalize_lattice(result)
    row.update(baseline=ber(bits,result['bits']),gain_only=ber(bits,gain['bits']),affine=ber(bits,affine['bits']),
               joint=ber(bits,joint['bits']),coupling=joint['equalizer_coupling'],
               gain=affine['calibration_gain'],offset=affine['calibration_offset'])
    if row['attack']=='NONE' and any(row[k] for k in ('baseline','gain_only','affine','joint')):
        raise RuntimeError('clean extraction failed')
    return row


def score_cache(path):
    with np.load(path,allow_pickle=False) as saved:
        result={k:saved[k].copy() for k in ('features','raw_features','bits')}
        result.update({k:float(saved[k]) for k in ('gamma','noise_power','residual')})
        return [score_result(result,saved['reference_bits'],json.loads(str(saved['metadata'])))]


def evaluate(job):
    path,seed,cache=job
    host=load_wav(path,44100)
    n=round(len(host)*40/44100)
    p=dict(PARAMS,n_bits=n)
    bits=encrypt(np.random.default_rng(seed).integers(0,2,n))
    p['k']=select_strength(host,bits,p,25.39,max_k=1.5)
    marked=embed(host,bits,p)
    def cases():
        yield 'NONE','none',1.,marked
        for level in (10,15,20):
            yield 'AWGN','numpy',level,apply_attack(marked,'AWGN',snr_db=level,seed=seed)
        for engine in ('librosa','rubberband_smooth'):
            for attack in ('TSM','PSM'):
                for factor in (.8,.9,1.1,1.2):
                    if engine=='librosa':
                        kw={'fs':44100} if attack=='PSM' else {}
                        received=apply_attack(marked,attack,factor=factor,**kw)
                    else:
                        received=rubberband(marked,attack,factor,44100,smooth=True)
                    yield attack,engine,factor,received
    rows=[]
    for attack,engine,factor,received in cases():
        result=extract_robust(received,p,original_samples=len(host),phase_search=True)
        row=dict(source=path.name,seed=seed,bps=40,k=p['k'],attack=attack,engine=engine,factor=factor)
        if cache is not None:
            target=cache/f'{path.stem}_{seed}_{attack}_{engine}_{factor}.npz'
            if target.exists():raise FileExistsError(target)
            np.savez_compressed(target,metadata=json.dumps(row),reference_bits=bits,
                                **{k:result[k] for k in ('features','raw_features','bits','gamma','noise_power','residual')})
        rows.append(score_result(result,bits,row))
    return rows


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('wav',type=Path,nargs='*')
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--seeds',type=int,nargs='+',default=[101])
    p.add_argument('--cache',type=Path)
    p.add_argument('--from-cache',action='store_true')
    a=p.parse_args()
    if a.from_cache:
        if a.cache is None:p.error('--from-cache requires --cache')
        jobs=sorted(a.cache.glob('*.npz'))
        function=score_cache
    else:
        if not a.wav:p.error('provide WAV inputs')
        if a.cache is not None:a.cache.mkdir(parents=True,exist_ok=False)
        jobs=[(f,s,a.cache) for f in a.wav for s in a.seeds]
        function=evaluate
        apply_attack(np.zeros(4096),'TSM',factor=1.)
    if not jobs:p.error('no trials')
    executor=ThreadPoolExecutor if a.from_cache else ProcessPoolExecutor
    with a.output.open('x',newline='',encoding='utf-8') as stream,executor(min(3,len(jobs))) as pool:
        writer=None
        for i,rows in enumerate(pool.map(function,jobs)):
            if writer is None:
                writer=csv.DictWriter(stream,fieldnames=rows[0]);writer.writeheader()
            writer.writerows(rows);stream.flush()
            print(f'{i+1}/{len(jobs)}',flush=True)


if __name__=='__main__':
    main()
