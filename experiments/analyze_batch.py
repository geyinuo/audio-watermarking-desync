"""Summarize and plot completed batch jobs, grouping algorithm settings separately."""
import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path
import numpy as np
from experiments.summarize import summarize
from experiments.plot_results import plot_summary


def analyze(directory):
    directory = Path(directory).resolve()
    jobs = json.loads((directory/"batch.json").read_text(encoding="utf-8"))
    if not jobs or any(j.get("status") != "passed" for j in jobs):
        raise ValueError("batch must contain only completed successful trials")
    groups = defaultdict(list)
    for job in jobs:
        groups[(job["source"],job["k"],job["bps"])].append(Path(job["output"]))
    target = directory/"analysis"
    target.mkdir(exist_ok=False)
    overview = []
    for index, ((source,k,bps),paths) in enumerate(sorted(groups.items())):
        stem = f"group_{index:03d}"
        rows = summarize(paths,target/f"{stem}.csv")
        plot_summary(target/f"{stem}.csv",target/f"{stem}.png")
        snrs=[]
        for path in paths:
            with path.open(newline="",encoding="utf-8") as stream:
                raw=list(csv.DictReader(stream))
            if any(float(r["ber"]) != 0 for r in raw if r["attack"] == "NONE"):
                raise ValueError("no-attack round trip failed")
            snrs.append(float(raw[0]["embedding_snr_db"]))
        for row in rows:
            overview.append(dict(source=source,k=k,bps=bps,trials=row["trials"],
                                 embedding_snr_mean_db=float(np.mean(snrs)),
                                 attack=row["attack"],attack_params=row["attack_params"],
                                 use_search=row["use_search"],ber_mean=row["ber_mean"],
                                 ber_std=row["ber_std"]))
    with (target/"overview.csv").open("w",newline="",encoding="utf-8") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(overview[0]))
        writer.writeheader(); writer.writerows(overview)
    print(f"Analyzed {len(jobs)} trials in {len(groups)} groups: {target}")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory",help="batch directory containing batch.json")
    analyze(parser.parse_args().directory)


if __name__ == "__main__":
    main()
