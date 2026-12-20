"""Compare single-cut recovery with unmodified blind extraction on the same signal."""
import argparse
import csv
from pathlib import Path

import numpy as np

from attacks import apply_attack
from config import PARAMS
from core.crypto import encrypt
from core.crop_recovery import AmbiguousSplice, recover_crop
from core.embed import embed
from core.extract import extract
from experiments.run_experiments import load_wav


def compare(source, rate, seed):
    host = load_wav(source, PARAMS["fs"])
    n = round(rate * len(host) / PARAMS["fs"])
    p = dict(PARAMS, n_bits=n, k=0.23)
    bits = encrypt(np.random.default_rng(seed).integers(0, 2, n))
    marked = embed(host, bits, p)
    for fraction in (0.05, 0.10, 0.15):
        cropped = apply_attack(marked, "CRP", fraction=fraction, random_position=True, seed=seed)
        baseline = extract(cropped, p)
        # Infer nominal length from payload rate, never from the crop or source.
        try:
            result = recover_crop(cropped, p, round(n * p["fs"] / rate))
        except AmbiguousSplice:
            result = None
        valid = np.ones(n, dtype=bool) if result is None else result["valid"]
        recovered = baseline if result is None else np.where(valid, result["bits"], 0)
        yield dict(source=Path(source).name, bps=rate, seed=seed, fraction=fraction,
                   baseline=np.mean(bits != baseline), compensated=np.mean(bits != recovered),
                   erased=1-valid.mean(), retained_ber=np.mean(bits[valid] != recovered[valid]),
                   fallback=result is None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wav", nargs="+")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    rows = [row for source in args.wav for rate in (30, 40) for seed in (42, 43, 44)
            for row in compare(source, rate, seed)]
    path = Path(args.output)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
