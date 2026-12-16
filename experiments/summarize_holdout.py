"""Validate the fixed six-track study and report per-track error rates."""
import csv
from itertools import product
from pathlib import Path
from statistics import mean

from experiments.prepare_holdout import TRACKS


def read(path, fields, axes):
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    actual = {tuple(r[k] if isinstance(k, str) else tuple(r[x] for x in k) for k in fields) for r in rows}
    if len(actual) != len(rows) or actual != set(product(*axes)):
        raise ValueError(f"Missing, unexpected or duplicate trials in {path}")
    for r in rows:
        for key in ("ber", "baseline", "adjusted", "localized", "known_frequency_ber"):
            if key in r and not 0 <= float(r[key]) <= 1:
                raise ValueError(f"Invalid {key}")
    return rows


def avg(rows, key):
    return round(100 * mean(float(r[key]) for r in rows), 4)


def summarize(root):
    sources = [t + ".wav" for t in TRACKS]
    rates = ["30", "40"]
    engines = ["librosa", "rubberband", "rubberband_smooth"]
    routes = ["clean", "mp3", "mp3_twice", "8000", "16000", "mp3_8000", "mp3_16000"]
    delivery = []
    baseline = {}
    for run, k in [("lower", 0.19), ("same", 0.23)]:
        rows = read(root / f"holdout_{run}/trials.csv",
                    ["source", "bps", "seed", "route", "mode"],
                    [sources, rates, ["42","43","44"], routes, ["default","narrow"]])
        for r in rows:
            if r["mode"] == "default":
                key = tuple(r[x] for x in ("source","bps","seed","route"))
                if baseline.setdefault(key, r) != r:
                    raise ValueError("Inconsistent default comparisons")
        for source, rate, route in product(sources, rates, routes):
            group = [r for r in rows if (r["source"],r["bps"],r["route"]) == (source,rate,route)]
            a,b = [[r for r in group if r["mode"] == m] for m in ("default","narrow")]
            delivery.append(dict(source=source,bps=rate,route=route,narrow_k=k,
                                 default_pct=avg(a,"ber"),narrow_pct=avg(b,"ber"),
                                 default_snr_db=round(mean(float(r["snr_db"]) for r in a),4),
                                 narrow_snr_db=round(mean(float(r["snr_db"]) for r in b),4)))
    raw = root / "holdout_known.csv"
    attacks = [("NONE","1.0")] + list(product(["PSM","TSM"],["0.8","0.9","1.1","1.2"]))
    data = read(raw, ["source","bps","seed","engine",("attack","factor")],
                [sources,rates,["91","92","93"],engines,attacks])
    temporal = []
    for source,rate,engine,attack in product(sources,rates,engines,["NONE","PSM","TSM"]):
        group = [r for r in data if (r["source"],r["bps"],r["engine"],r["attack"]) == (source,rate,engine,attack)]
        temporal.append(dict(source=source,bps=rate,engine=engine,attack=attack,
                             default_pct=avg(group,"baseline"),adjusted_pct=avg(group,"adjusted"),
                             known_pct=avg(group,"known_frequency_ber")))
    return delivery, temporal


if __name__ == "__main__":
    for name, rows in zip(("delivery","temporal"), summarize(Path("results"))):
        with Path(f"results/holdout_{name}.csv").open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=rows[0])
            writer.writeheader()
            writer.writerows(rows)
