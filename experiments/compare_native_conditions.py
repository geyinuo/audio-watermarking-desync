"""Explicit attack-condition sensitivity; none is asserted to be the authors' setup."""
import argparse,csv,json,os,subprocess
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from scipy.io import loadmat
from experiments.paper_formula import Interpretation,extract_formula
from experiments.evaluate_quality import quote
from metrics import ber

CONDITIONS=[dict(name=f'fft{n}_lock{int(lock)}',n_fft=n,lock_phase=lock)
            for n,lock in [(512,False),(256,False),(1024,True),(512,True)]]


def decode(task):
    root,i,job=task
    audio=loadmat(root/f'case_{i:03d}.mat')['received'].ravel()
    with np.load(job['reference_npz']) as data:bits=data['bits']
    choice=Interpretation(**job['interpretation'])
    result=extract_formula(audio,job['params'],choice)
    return dict(source=job['source'],bps=job['bps'],profile=job['profile'],condition=job['condition']['name'],
                attack=job['attack'],factor=job['factor'],ber=ber(bits,result['bits']),
                estimated_factor=result['factor'],odg=job['odg'],snr_db=job['snr_db'])


def prepare(args):
    root=args.output.resolve();root.mkdir(parents=True,exist_ok=False)
    source=args.source.resolve()
    original=json.loads((source/'manifest.json').read_text(encoding='utf-8'))
    quality=json.loads((source/'quality.json').read_text(encoding='utf-8'))
    selection=json.loads(Path('data/fma_matched/selection.json').read_text(encoding='utf-8'))
    chosen={}
    for row in selection:chosen.setdefault(row['genre'],row['track_id'])
    ids=set(chosen.values());jobs=[]
    for i,job in enumerate(original['jobs'],1):
        track=int(Path(job['source']).stem.split('_')[-1])
        if (track in ids)!= (not args.holdout) or job['profile'] not in ('N_literal','N_zero_bit0'):continue
        for condition in CONDITIONS:
            if condition['name'] not in args.conditions:continue
            for attack in ('TSM','PSM'):
                for factor in (.8,.9,1.1,1.2):
                    jobs.append(dict(**job,condition=condition,attack=attack,factor=factor,
                                     odg=quality[i-1]['odg'],reference_npz=str(source/f'reference_{i:02d}.npz')))
    spec=dict(jobs=jobs,conditions=[c for c in CONDITIONS if c['name'] in args.conditions],holdout=args.holdout,
              note='Window and phase-lock sensitivity; parameters declared before testing; author backend unknown.')
    (root/'manifest.json').write_text(json.dumps(spec,indent=2),encoding='utf-8');return spec


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path,default=Path('results/native_formula_20261219'))
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--holdout',action='store_true');parser.add_argument('--resume',action='store_true')
    parser.add_argument('--conditions',nargs='+',choices=[c['name'] for c in CONDITIONS],default=[c['name'] for c in CONDITIONS])
    parser.add_argument('--collect-only',action='store_true');args=parser.parse_args();root=args.output.resolve()
    spec=json.loads((root/'manifest.json').read_text(encoding='utf-8')) if args.resume or args.collect_only else prepare(args)
    if not args.collect_only:
        env=os.environ.copy();env['MATLAB_PREFDIR']=str(Path('results/matlab-pref').resolve())
        command=f"addpath('{quote(Path('experiments'))}');native_attack_conditions('{quote(root/'manifest.json')}');"
        with (root/'matlab.log').open('a' if args.resume else 'w',encoding='utf-8') as log:
            result=subprocess.run(['D:/Apps/MATLAB/bin/matlab.exe','-wait','-nosplash','-batch',command],env=env,
                                  stdout=log,stderr=subprocess.STDOUT,timeout=1800)
        if result.returncode:raise RuntimeError('MATLAB failed; inspect matlab.log')
    if not(root/'complete.json').exists():raise RuntimeError('attack batch incomplete')
    with (root/'trials.csv').open('x',newline='',encoding='utf-8') as stream,ProcessPoolExecutor(3) as pool:
        writer=None
        for i,row in enumerate(pool.map(decode,[(root,i,job) for i,job in enumerate(spec['jobs'],1)]),1):
            if writer is None:writer=csv.DictWriter(stream,fieldnames=row);writer.writeheader()
            writer.writerow(row);stream.flush()
            if i%32==0:print(f'DECODED {i}/{len(spec["jobs"])}',flush=True)
