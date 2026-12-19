"""Recover a WAV with the experimental receiver, without reference watermark.

Missing cropped bits are output as '?'. Original length and k are encoder
metadata, not inferred from the test attack. The baseline API is unchanged.
"""
import argparse
import json
from pathlib import Path
import numpy as np
from config import PARAMS
from core.robust_extract import recover_watermark
from experiments.extract_crop import format_payload
from experiments.run_experiments import load_wav


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('wav')
    parser.add_argument('--n-bits',type=int,required=True)
    duration=parser.add_mutually_exclusive_group()
    duration.add_argument('--original-samples',type=int)
    duration.add_argument('--bps',type=float)
    parser.add_argument('--k',type=float,default=PARAMS['k'])
    parser.add_argument('--mode',choices=['auto','uniform','crop'],default='auto')
    parser.add_argument('--encrypted',action='store_true')
    parser.add_argument('--phase-search',action='store_true',help='also refine small global timing offsets')
    parser.add_argument('--calibrate',action='store_true',help='require agreement across frame blocks before adjusting the lattice scale')
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    if args.n_bits<1 or not np.isfinite(args.k) or args.k<=0:
        parser.error('n-bits and k must be positive')
    if args.bps is not None and (not np.isfinite(args.bps) or args.bps<=0):
        parser.error('bps must be finite and positive')
    original=args.original_samples
    if args.bps is not None:
        original=round(args.n_bits*PARAMS['fs']/args.bps)
    params=dict(PARAMS,n_bits=args.n_bits,k=args.k)
    try:
        result=recover_watermark(load_wav(args.wav,params['fs']),params,
                                 original_samples=original,mode=args.mode,phase_search=args.phase_search,
                                 calibrate=args.calibrate)
    except ValueError as exc:
        parser.error(str(exc))
    text=format_payload(result,args.encrypted)
    output=dict(bits=text,recovered_bits=text.count('0')+text.count('1'),
                erased_bits=text.count('?'),method=result['method'],
                residual=result['residual'],original_samples=original,
                experimental_extension=True)
    for key in ('estimated_factor','gamma','model','gap_start','gap_end','phase_offset',
                'calibration_gain','calibration_offset'):
        if key in result:output[key]=result[key]
    serialized=json.dumps(output,ensure_ascii=False,indent=2)
    if args.output:
        with args.output.open('x',encoding='utf-8') as stream:stream.write(serialized+'\n')
    else:
        print(serialized)


if __name__=='__main__':
    main()
