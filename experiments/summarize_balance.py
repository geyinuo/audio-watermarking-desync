from pathlib import Path
import csv
from statistics import mean

def read(path):
    with path.open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def summarize(folder):
    samples = []
    for name, count in (("six", 972), ("extra", 396)):
        previous = folder / f"location_{name}.csv"
        new = read(folder / f"balanced_{name}.csv")
        old = read(previous) if previous.exists() else new
        if len(new) != count or len(old) != count:
            raise ValueError("Incomplete run")
        for a, b in zip(old, new):
            if any(a[k] != b[k] for k in a):
                raise ValueError(f"Prior run differs on {a['source']}")
            b["group"] = name
            samples.append(b)
    check = read(folder / "balance_check.csv")
    if len(check) != 432:
        raise ValueError("Incomplete check run")
    for row in check:
        row["group"] = "check"
    samples.extend(check)
    for attack in ("NONE", "TSM", "PSM", "wide"):
        for group in ("six", "extra", "all", "check"):
            rows = [r for r in samples if (r["group"] == group or (group == "all" and r["group"] != "check"))
                    and (r["attack"] if .8 <= float(r["factor"]) <= 1.2 else "wide") == attack]
            if not rows:
                continue
            for rate in ("30", "40", "all"):
                subset = [r for r in rows if rate in ("all", r["bps"])]
                result = dict(attack=attack, group=group, bps=rate, pairs=len(subset))
                for method in ("baseline", "localized", "balanced"):
                    result[method] = round(100 * mean(float(r[method]) for r in subset), 4)
                delta = [float(r["balanced"]) - float(r["localized"]) for r in subset]
                result.update(improved=sum(d < 0 for d in delta), worse=sum(d > 0 for d in delta))
                yield result


if __name__ == "__main__":
    rows = list(summarize(Path("results")))
    with Path("results/balance_summary.csv").open("w", encoding="utf8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
