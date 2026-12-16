"""Paired comparison of blind location costs on the two fixed music sets."""
import csv
from itertools import product
from pathlib import Path
from statistics import mean

from experiments.summarize_holdout import read, TRACKS


def stats(rows):
    changes = [float(r["localized"]) - float(r["adjusted"]) for r in rows]
    result = dict(pairs=len(rows), improved=sum(x < 0 for x in changes),
                  worse=sum(x > 0 for x in changes))
    for key in ("baseline", "adjusted", "localized"):
        result[key + "_pct"] = round(100 * mean(float(r[key]) for r in rows), 4)
        # Nominal target is used only for evaluation, never for candidate selection.
        errors = [abs(float(r[key + "_factor"]) -
                      (float(r["factor"]) if r["attack"] == "PSM" else 1)) for r in rows]
        result[key + "_mae"] = round(mean(errors), 5)
    return result


def summarize(folder):
    engines = ["librosa", "rubberband", "rubberband_smooth"]
    for label, tracks, seeds in [("six", TRACKS, ["91","92","93"]),
                                 ("extra", ("sweetwaltz","drese"), ["94","95","96"])]:
        cases = [("NONE","1.0")] + list(product(["PSM","TSM"],["0.8","0.9","1.1","1.2"]))
        if label == "extra":
            cases += [("PSM","0.6"), ("PSM","1.4")]
        rows = read(folder / f"location_{label}.csv",
                    ["source","bps","seed","engine",("attack","factor")],
                    [[t+".wav" for t in tracks],["30","40"],seeds,engines,cases])
        for attack, factor in cases:
            selected = [r for r in rows if r["attack"] == attack and r["factor"] == factor]
            for engine in engines + ["all"]:
                group = [r for r in selected if engine == "all" or engine == r["engine"]]
                yield dict(dataset=label, engine=engine, attack=attack, factor=factor, **stats(group))


if __name__ == "__main__":
    rows = list(summarize(Path("results")))
    with Path("results/location_summary.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
