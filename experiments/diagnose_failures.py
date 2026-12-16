"""Oracle controls for error attribution; never report as blind extraction scores."""
import argparse
import csv
import json
from pathlib import Path
import numpy as np
from attacks import apply_attack
from config import PARAMS
from core.embed import embed
from core.extract import extract_diagnostics, decode_qim
from experiments.run_experiments import load_wav
from metrics import ber, correlation


def run(wav,output):
    output=Path(output);output.mkdir(parents=True,exist_ok=False)
    host=load_wav(wav,44100)
    rows=[]
    for k in (0.15,0.23):
        params=dict(PARAMS,k=k,n_bits=300)
        for seed in (42,43,44):
            bits=np.random.default_rng(seed).integers(0,2,300)
            marked=embed(host,bits,params)
            reference=extract_diagnostics(marked,params,False)
            cases=[("NONE",1.,marked),
                   ("AWGN15",1.,apply_attack(marked,"AWGN",snr_db=15,seed=seed))]
            cases += [("PSM",factor,apply_attack(marked,"PSM",factor=factor,fs=44100))
                      for factor in (0.8,0.9,1.1,1.2)]
            count=round(len(marked)*0.1)
            start=int(np.random.default_rng(seed).integers(0,len(marked)-count+1))
            cropped=np.concatenate((marked[:start],marked[start+count:]))
            # Restore known original timeline using zeros, not the removed source samples.
            restored=np.concatenate((cropped[:start],np.zeros(count),cropped[start:]))
            cases += [("CRP",1.,cropped),("CRP_KNOWN_GAP_ZERO_FILL",1.,restored)]
            for attack,factor,audio in cases:
                auto=extract_diagnostics(audio,params,True)
                oracle=extract_diagnostics(audio,params,False,diagnostic_factor=factor)
                rows.append(dict(k=k,seed=seed,attack=attack,factor=factor,
                                 estimated_factor=auto["estimated_factor"],
                                 auto_ber=ber(bits,auto["bits"]),
                                 known_factor_ber=ber(bits,oracle["bits"]),
                                 original_gamma_oracle_ber=ber(bits,np.array([
                                     decode_qim(value,reference["gamma"]) for value in oracle["features"]])),
                                 gamma_ratio=oracle["gamma"]/reference["gamma"],
                                 known_factor_feature_correlation=correlation(reference["features"],oracle["features"]),
                                 crop_start=start if attack.startswith("CRP") else "",
                                 diagnostic_only=attack=="CRP_KNOWN_GAP_ZERO_FILL"))
    with (output/"controls.csv").open("w",newline="",encoding="utf-8") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    summary=[]
    for k in (0.15,0.23):
        for attack in ("NONE","AWGN15","PSM","CRP","CRP_KNOWN_GAP_ZERO_FILL"):
            selected=[r for r in rows if r["k"]==k and r["attack"]==attack]
            summary.append(dict(k=k,attack=attack,conditions=len(selected),
                                auto_ber_mean=float(np.mean([r["auto_ber"] for r in selected])),
                                known_factor_ber_mean=float(np.mean([r["known_factor_ber"] for r in selected]))))
    (output/"summary.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
    print(json.dumps(summary,indent=2))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wav");parser.add_argument("--output-dir",required=True)
    args=parser.parse_args();run(args.wav,args.output_dir)
