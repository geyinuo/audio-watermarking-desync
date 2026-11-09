"""汇总同一实验批次的 CSV；输入文件必须使用相同宿主与算法配置。"""
import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path
import numpy as np


def summarize(paths, output):
    groups = defaultdict(list)
    seen = set()
    for path in paths:
        with Path(path).open(newline="", encoding="utf-8") as stream:
            for row in csv.DictReader(stream):
                # Keep different sources/configurations apart; JSON formatting is irrelevant.
                params = json.dumps(json.loads(row["params"]), sort_keys=True)
                settings = json.loads(row["attack_params"])
                settings.pop("seed", None)  # trial seed is recorded separately
                attack_params = json.dumps(settings, sort_keys=True)
                key = (row["source"], row["source_type"], params, row["attack"],
                       attack_params, row["use_search"])
                identity = key + (row["seed"],)
                if identity in seen:
                    raise ValueError("duplicate trial: overlapping CSV inputs or repeated seeds")
                seen.add(identity)
                value = float(row["ber"])
                if not np.isfinite(value) or not 0 <= value <= 1:
                    raise ValueError("BER must be finite and in [0, 1]")
                groups[key].append(value)
    if not groups:
        raise ValueError("no experiment rows found")
    rows = []
    for key, values in sorted(groups.items()):
        source, kind, params, attack, settings, search = key
        rows.append(dict(source=source, source_type=kind, params=params, attack=attack,
                         attack_params=settings, use_search=search, trials=len(values),
                         ber_mean=float(np.mean(values)),
                         ber_std=float(np.std(values, ddof=1)) if len(values)>1 else "",
                         ber_min=min(values), ber_max=max(values)))
    target = Path(output)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", nargs="+")
    parser.add_argument("--output", default="results/summary.csv")
    args = parser.parse_args()
    rows = summarize(args.inputs, args.output)
    for row in rows:
        print(f"{row['attack']:5} search={row['use_search']:5} "
              f"n={row['trials']} mean BER={row['ber_mean']:.4%}")


if __name__ == "__main__":
    main()
