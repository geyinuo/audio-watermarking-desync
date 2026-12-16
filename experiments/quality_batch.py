"""Evaluate one seed per parameter setting from an existing music batch."""
import argparse
import csv
import json
from pathlib import Path
import numpy as np
from core.embed import embed
from core.crypto import encrypt
from experiments.run_experiments import load_wav
from experiments.evaluate_quality import evaluate
from metrics import snr


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch",help="existing batch.json")
    parser.add_argument("--seed",type=int,default=42)
    parser.add_argument("--tool-dir",required=True)
    parser.add_argument("--matlab",default="matlab")
    parser.add_argument("--output-dir",required=True)
    args=parser.parse_args()
    jobs=json.loads(Path(args.batch).read_text(encoding="utf-8"))
    jobs=[j for j in jobs if j["seed"]==args.seed]
    if not jobs or any(j.get("status")!="passed" for j in jobs):
        raise ValueError("selected seed must have completed jobs")
    output=Path(args.output_dir).resolve()
    output.mkdir(parents=True,exist_ok=False)
    rows=[]
    for index,job in enumerate(jobs):
        # Use exactly the recorded algorithm configuration, not current defaults.
        with Path(job["output"]).open(newline="",encoding="utf-8") as stream:
            original=list(csv.DictReader(stream))
        params=json.loads(original[0]["params"])
        host=load_wav(job["source"],params["fs"])
        if params["fs"]!=44100:
            raise ValueError("quality backend input requires 44100Hz")
        rng=np.random.default_rng(args.seed)
        bits=rng.integers(0,2,params["n_bits"])
        embedded_bits=encrypt(bits) if params.get("watermark_encryption") else bits
        marked=embed(host,embedded_bits,params)
        measured_snr=snr(host,marked)
        if not np.isclose(measured_snr,float(original[0]["embedding_snr_db"]),rtol=0,atol=1e-8):
            raise ValueError("recreated input differs from original trial; check source/core changes")
        arrays=output/f"arrays_{index:03d}.npz"
        np.savez(arrays,host=host,watermarked=marked,bits=bits,fs=params["fs"])
        result=evaluate(arrays,args.tool_dir,args.matlab,output/f"quality_{index:03d}")
        rows.append(dict(source=job["source"],seed=args.seed,k=job["k"],bps=job["bps"],
                         snr_db=measured_snr,odg=result["scores"]["watermarked"],
                         self_odg=result["scores"]["self"],params=json.dumps(params,sort_keys=True)))
        with (output/"quality_summary.csv").open("w",newline="",encoding="utf-8") as stream:
            writer=csv.DictWriter(stream,fieldnames=list(rows[0]))
            writer.writeheader();writer.writerows(rows)
        print(f"Completed {index+1}/{len(jobs)}",flush=True)


if __name__=="__main__":
    main()
