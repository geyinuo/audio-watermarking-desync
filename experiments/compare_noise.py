"""Paired blind extraction ablation. Both decoders receive identical waveforms."""
import argparse
import csv
from pathlib import Path

import numpy as np

from attacks import apply_attack
from config import PARAMS
from core.crypto import encrypt
from core.embed import embed
from core.extract import extract_diagnostics
from experiments.run_experiments import load_wav
from metrics import ber


def compare(source, rate, seed):
    host = load_wav(source, PARAMS["fs"])
    n = round(rate * len(host) / PARAMS["fs"])
    params = dict(PARAMS, n_bits=n, k=0.23)
    bits = encrypt(np.random.default_rng(seed).integers(0, 2, n))
    marked = embed(host, bits, params)
    for level in (None, 15, 20, 25):
        received = marked if level is None else apply_attack(marked, "AWGN", snr_db=level, seed=seed)
        row = dict(source=Path(source).name, bps=rate, seed=seed, noise_db=level or "NONE")
        for method, enabled in (("baseline", False), ("compensated", True)):
            result = extract_diagnostics(received, dict(params, noise_compensation=enabled))
            row[method] = ber(bits, result["bits"])
            row[method + "_factor"] = result["estimated_factor"]
        yield row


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
