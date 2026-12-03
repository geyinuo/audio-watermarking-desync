"""Evaluate exported per-frame features without reimplementing the core algorithm."""
import argparse
import json
from pathlib import Path
import numpy as np
from metrics import correlation, scaling_error


def evaluate(source, output):
    source, output = Path(source), Path(output)
    if output.exists():
        raise FileExistsError(output)
    with np.load(source, allow_pickle=False) as data:
        required = {"reference_features", "fixed_features", "searched_features",
                    "true_factor", "estimated_factor"}
        if not required.issubset(data.files):
            raise ValueError(f"missing fields: {sorted(required-set(data.files))}")
        truth, estimate = data["true_factor"], data["estimated_factor"]
        if truth.shape != () or estimate.shape != ():
            raise ValueError("scaling factors must be scalar arrays")
        result = dict(input=str(source.resolve()),
                      metric="Pearson correlation (paper convention pending confirmation)",
                      fixed_correlation=correlation(data["reference_features"], data["fixed_features"]),
                      searched_correlation=correlation(data["reference_features"], data["searched_features"]),
                      true_factor=float(truth), estimated_factor=float(estimate),
                      scaling_absolute_error=scaling_error(float(truth),float(estimate)))
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(result,indent=2,allow_nan=False),encoding="utf-8")
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input",help="NPZ exported by the core owner")
    parser.add_argument("--output",required=True)
    args=parser.parse_args()
    print(json.dumps(evaluate(args.input,args.output),indent=2))


if __name__ == "__main__":
    main()
