"""Compare documented DCT-band interpretations without changing production defaults."""
import argparse
import csv
import json
from pathlib import Path
import numpy as np
from config import PARAMS
from core.embed import embed
from core.extract import extract_diagnostics
from experiments.run_experiments import load_wav
from attacks import apply_attack
from metrics import ber,snr


def run(source, output):
    output=Path(output);output.mkdir(parents=True,exist_ok=False)
    host=load_wav(source,44100)
    rows=[]
    for mapping in ("physical_hz","literal_half_hz"):
        for k in (0.15,0.23):
            params=dict(PARAMS,k=k,n_bits=300)
            if mapping=="literal_half_hz":
                for key in ("f1","f2","f3","f4"):params[key]/=2
            for seed in (42,43,44):
                bits=np.random.default_rng(seed).integers(0,2,300)
                marked=embed(host,bits,params)
                cases=[("NONE",1.,marked)]
                cases += [("PSM",factor,apply_attack(marked,"PSM",factor=factor,fs=44100))
                          for factor in (0.8,0.9,1.1,1.2)]
                cases += [("CRP",1.,apply_attack(marked,"CRP",fraction=0.1,random_position=True,seed=seed))]
                for attack,factor,audio in cases:
                    result=extract_diagnostics(audio,params,True)
                    error=ber(bits,result["bits"])
                    if attack=="NONE" and error!=0:raise RuntimeError("roundtrip failed")
                    rows.append(dict(mapping=mapping,k=k,seed=seed,attack=attack,factor=factor,
                                     estimated_factor=result["estimated_factor"],ber=error,
                                     snr_db=snr(host,marked),params=json.dumps(params,sort_keys=True)))
    with (output/"conditions.csv").open("w",newline="",encoding="utf-8") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    summary=[]
    for mapping in ("physical_hz","literal_half_hz"):
        for k in (0.15,0.23):
            group=[r for r in rows if r["mapping"]==mapping and r["k"]==k]
            summary.append(dict(mapping=mapping,k=k,
                                snr_db=float(np.mean([r["snr_db"] for r in group if r["attack"]=="NONE"])),
                                psm_ber=float(np.mean([r["ber"] for r in group if r["attack"]=="PSM"])),
                                crop_ber=float(np.mean([r["ber"] for r in group if r["attack"]=="CRP"]))))
    (output/"summary.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
    print(json.dumps(summary,indent=2))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source");parser.add_argument("--output-dir",required=True)
    args=parser.parse_args();run(args.source,args.output_dir)
