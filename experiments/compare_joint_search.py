"""Compare a fixed experimental blind estimator against the unchanged paper baseline."""
import argparse
import csv
import json
from pathlib import Path
import numpy as np
from config import PARAMS
from attacks import apply_attack
from core.embed import embed
from core.extract import extract_diagnostics
from core.experimental_search import extract_joint
from experiments.run_experiments import load_wav
from metrics import ber


def run(source,output):
    output=Path(output);output.mkdir(parents=True,exist_ok=False)
    host=load_wav(source,44100)
    rows=[]
    for k in (0.15,0.23):
        params=dict(PARAMS,k=k,n_bits=300)
        for seed in (42,43,44):
            bits=np.random.default_rng(seed).integers(0,2,300)
            marked=embed(host,bits,params)
            cases=[("NONE",{},marked)]
            cases += [("PSM",dict(factor=f,fs=44100),apply_attack(marked,"PSM",factor=f,fs=44100)) for f in (0.8,0.9,1.1,1.2)]
            cases += [("AM",dict(gain=g),apply_attack(marked,"AM",gain=g)) for g in (0.8,1.2)]
            cases += [("AWGN",dict(snr_db=15,seed=seed),apply_attack(marked,"AWGN",snr_db=15,seed=seed)),
                      ("CRP",dict(fraction=0.1,seed=seed),apply_attack(marked,"CRP",fraction=0.1,random_position=True,seed=seed))]
            for attack,settings,audio in cases:
                baseline=extract_diagnostics(audio,params)
                trial=extract_joint(audio,params)
                rows.append(dict(k=k,seed=seed,attack=attack,settings=json.dumps(settings),
                                 baseline_ber=ber(bits,baseline["bits"]),trial_ber=ber(bits,trial["bits"]),
                                 baseline_factor=baseline["estimated_factor"],trial_factor=trial["factor"],correction=trial["correction"]))
    with (output/"comparison.csv").open("w",newline="",encoding="utf-8") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    lines=["# Joint-search candidate evaluation", "", "Experimental improvement, not a paper reproduction. Fixed gamma correction grid 0.8 to 1.2, 41 points; no original audio, attack truth or bits are used by the estimator.", "", "|k|attack|baseline BER|candidate BER|", "|---:|---|---:|---:|"]
    for k in (0.15,0.23):
        for attack in ("NONE","PSM","AM","AWGN","CRP"):
            group=[r for r in rows if r["k"]==k and r["attack"]==attack]
            a=np.mean([r["baseline_ber"] for r in group]);b=np.mean([r["trial_ber"] for r in group])
            line=f"|{k}|{attack}|{100*a:.2f}%|{100*b:.2f}%|";lines.append(line);print(line)
    lines += ["", "One excerpt only; no held-out evaluation. A lower residual need not preserve the correct bits. Do not promote to default without acceptance tests and independent data."]
    (output/"report.md").write_text("\n".join(lines),encoding="utf-8")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source");parser.add_argument("--output-dir",required=True)
    args=parser.parse_args();run(args.source,args.output_dir)
