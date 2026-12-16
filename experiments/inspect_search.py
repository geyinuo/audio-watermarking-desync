"""Plot the exact blind-search residual; attack truth is used only for diagnostics."""
import argparse
import csv
import json
from pathlib import Path
import numpy as np
from scipy.fft import dct
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from config import PARAMS
from core.common import frame_audio
from core.embed import embed
from core.search import scaling_residuals
from experiments.run_experiments import load_wav
from attacks import apply_attack


def run(source,output):
    output=Path(output);output.mkdir(parents=True,exist_ok=False)
    host=load_wav(source,44100)
    bits=np.random.default_rng(42).integers(0,2,300)
    fig,axes=plt.subplots(2,2,figsize=(10,7))
    details=[]
    for row,k in enumerate((0.15,0.23)):
        params=dict(PARAMS,k=k,n_bits=300)
        marked=embed(host,bits,params)
        for column,factor in enumerate((0.8,1.2)):
            attacked=apply_attack(marked,"PSM",factor=factor,fs=44100)
            frames,n=frame_audio(attacked,300)
            profile=scaling_residuals(dct(frames,type=2,norm="ortho",axis=1),n,params)
            best=min(profile,key=lambda item:item["residual"])
            truth=min(profile,key=lambda item:abs(item["factor"]-factor))
            rank=1+sum(item["residual"]<truth["residual"] for item in profile)
            name=f"k{k}_factor{factor}"
            with (output/f"{name}.csv").open("w",newline="",encoding="utf-8") as stream:
                writer=csv.DictWriter(stream,fieldnames=list(profile[0]));writer.writeheader();writer.writerows(profile)
            details.append(dict(k=k,attack_factor=factor,estimated_factor=best["factor"],
                                true_factor_rank=rank,true_residual=truth["residual"],minimum_residual=best["residual"]))
            ax=axes[row,column]
            ax.plot([p["factor"] for p in profile],[p["residual"] for p in profile])
            ax.axvline(factor,color="green",linestyle="--",label="Attack factor")
            ax.axvline(best["factor"],color="red",linestyle=":",label="Selected factor")
            ax.set(title=f"k={k}, PSM={factor}, true rank={rank}/51",xlabel="Candidate factor",ylabel="Normalized residual")
            ax.legend(fontsize=8);ax.grid(alpha=0.2)
    fig.suptitle("Search diagnosis: one music excerpt, seed 42")
    fig.tight_layout(rect=(0,0,1,0.95));fig.savefig(output/"residuals.png",dpi=160);plt.close(fig)
    (output/"diagnosis.json").write_text(json.dumps(details,indent=2),encoding="utf-8")
    print(json.dumps(details,indent=2))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source");parser.add_argument("--output-dir",required=True)
    args=parser.parse_args();run(args.source,args.output_dir)
