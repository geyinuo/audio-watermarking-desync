"""Plot one source/configuration from a summary CSV, without mixing experiments."""
import argparse
import csv
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def plot_summary(source, output):
    with Path(source).open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    if not rows:
        raise ValueError("empty summary")
    configurations = {(r["source"], r["source_type"], r["params"]) for r in rows}
    if len(configurations) != 1:
        raise ValueError("plot one source and algorithm configuration at a time")
    groups = {}
    for row in rows:
        key = (row["attack"], row["attack_params"])
        mode = row["use_search"]
        if mode not in ("True", "False") or mode in groups.setdefault(key, {}):
            raise ValueError("invalid or duplicate extraction mode")
        mean = float(row["ber_mean"])
        if not np.isfinite(mean) or not 0 <= mean <= 1:
            raise ValueError("invalid mean BER")
        groups[key][mode] = row
    if any(set(modes) != {"False", "True"} for modes in groups.values()):
        raise ValueError("each attack must include both extraction modes")
    keys = sorted(groups)
    labels = [name + ("\n" + ", ".join(f"{k}={v}" for k,v in json.loads(settings).items())
                      if json.loads(settings) else "") for name, settings in keys]
    fig, ax = plt.subplots(figsize=(max(9, len(keys)*1.1), 5.5))
    positions = np.arange(len(keys))
    for mode, offset, label in (("False", -0.2, "Fixed band"), ("True", 0.2, "Residual search")):
        entries = [groups[key][mode] for key in keys]
        means = np.array([float(r["ber_mean"])*100 for r in entries])
        ax.bar(positions+offset, means, width=0.38, label=label)
        for index, row in enumerate(entries):
            if row["ber_std"] != "":
                std = float(row["ber_std"])*100
                ax.errorbar(index+offset, means[index], yerr=std, color="black", capsize=3)
    kind = rows[0]["source_type"]
    title = "Synthetic smoke test (not a paper reproduction)" if kind == "smoke_test_only" else "Audio watermark experiment"
    ax.set(title=title, ylabel="Mean BER (%)", ylim=(0, 105))
    ax.set_xticks(positions, labels, rotation=35, ha="right", fontsize=8)
    ax.grid(axis="y", alpha=0.2)
    ax.set_axisbelow(True)
    ax.legend()
    trials = sorted({int(r["trials"]) for r in rows})
    fig.text(0.01, 0.01, f"Trials per condition: {trials}. Error bars: sample SD; absent for single trials.", fontsize=8)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    target = Path(output)
    target.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(target, dpi=160)
    plt.close(fig)
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("summary")
    parser.add_argument("--output", default="results/ber_comparison.png")
    args = parser.parse_args()
    print(plot_summary(args.summary, args.output))


if __name__ == "__main__":
    main()
