"""Join measured quality with BER for the same source and algorithm parameters."""
import argparse
import csv
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def report(robustness, quality, output):
    def read(path):
        with Path(path).open(newline="",encoding="utf-8") as stream:
            return list(csv.DictReader(stream))
    errors, qualities=read(robustness),read(quality)
    rows=[]
    for q in qualities:
        matching=[r for r in errors if Path(r["source"]).resolve()==Path(q["source"]).resolve()
                  and float(r["k"])==float(q["k"]) and float(r["bps"])==float(q["bps"])
                  and r["use_search"]=="True"]
        if not matching:
            raise ValueError("quality setting has no matching robustness results")
        row=dict(q)
        for attack in ("PSM","TSM"):
            selected=[r for r in matching if r["attack"]==attack]
            factors={float(json.loads(r["attack_params"])["factor"]) for r in selected}
            if factors!={0.8,0.9,1.1,1.2} or len(selected)!=4:
                raise ValueError("expected four distinct attack factors")
            row[attack+"_mean_ber_percent"]=100*float(np.mean([float(r["ber_mean"]) for r in selected]))
        rows.append(row)
    if not rows:
        raise ValueError("empty quality results")
    target=Path(output); target.mkdir(parents=True,exist_ok=False)
    with (target/"tradeoff.csv").open("w",newline="",encoding="utf-8") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    fig,axes=plt.subplots(1,2,figsize=(11,4.5))
    for ax,attack in zip(axes,("PSM","TSM")):
        for index,row in enumerate(rows):
            x,y=float(row["odg"]),row[attack+"_mean_ber_percent"]
            ax.scatter(x,y,label=f"{index+1}: k={row['k']}, {row['bps']}bps")
            ax.annotate(str(index+1),(x,y),xytext=(4,4),textcoords="offset points",fontsize=8)
        ax.set(xlabel="Raw ODG (one seed)",ylabel="Mean BER (%)",title=attack,ylim=(0,100))
        ax.set_xlim(-0.5,0.05)
        ax.grid(alpha=0.2)
    axes[1].legend(loc="upper left",fontsize=7)
    fig.suptitle("One music excerpt: quality vs robustness")
    fig.text(0.02,0.01,"BER: 4 attack factors, 3 seeds. ODG: seed 42 only. Not a full paper reproduction.",fontsize=8)
    fig.tight_layout(rect=(0,0.05,1,0.94));fig.savefig(target/"tradeoff.png",dpi=160);plt.close(fig)
    return target


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("robustness");parser.add_argument("quality");parser.add_argument("--output-dir",required=True)
    args=parser.parse_args();print(report(args.robustness,args.quality,args.output_dir))


if __name__=="__main__":
    main()
