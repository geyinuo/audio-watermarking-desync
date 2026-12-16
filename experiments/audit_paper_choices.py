"""Paired tests for band indexing and quantization, without altering defaults."""
import argparse
import csv
from itertools import product
from pathlib import Path

import numpy as np

from attacks import apply_attack
from config import PARAMS
from core.crypto import encrypt
from core.embed import embed
from core.extract import extract_diagnostics
from experiments.run_experiments import load_wav
from metrics import ber, snr


def cases(marked, seed, seconds):
    yield "NONE", 1, marked
    yield "AWGN15", 1, apply_attack(marked, "AWGN", snr_db=15, seed=seed)
    if seconds == 10:
        for name, factor in product(("PSM", "TSM"), (0.8, 0.9, 1.1, 1.2)):
            kwargs = {"fs": PARAMS["fs"]} if name == "PSM" else {}
            yield name, factor, apply_attack(marked, name, factor=factor, **kwargs)
        yield "JIT", 1, apply_attack(marked, "JIT", interval=100, seed=seed)
        yield "CRP", 1, apply_attack(marked, "CRP", fraction=0.1, random_position=True, seed=seed)


def evaluate(host, seconds, rate, seed):
    bits = encrypt(np.random.default_rng(seed).integers(0, 2, rate * seconds))
    for index, mode in product(("2N", "N"), ("nearest", "rounded_positive")):
        p = dict(PARAMS, k=0.23, n_bits=len(bits), embedding_quantizer=mode)
        if index == "N":
            for key in ("f1", "f2", "f3", "f4"):
                p[key] /= 2
        marked = embed(host, bits, p)
        quality = snr(host, marked)
        for name, factor, received in cases(marked, seed, seconds):
            result = extract_diagnostics(received, p)
            error = ber(bits, result["bits"])
            if name == "NONE" and error:
                raise RuntimeError("clean extraction failed")
            yield dict(seconds=seconds, rate=rate, seed=seed, mapping=index, mode=mode,
                       attack=name, factor=factor, estimated=result["estimated_factor"],
                       snr_db=quality, ber=error)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wav", nargs=2, help="10 s and 30 s WAVs, in order")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", newline="", encoding="utf-8") as stream:
        writer = None
        for source, seconds in zip(args.wav, (10, 30)):
            host = load_wav(source, PARAMS["fs"])
            if len(host) != seconds * PARAMS["fs"]:
                raise ValueError(f"expected {seconds} seconds")
            for rate, seed in product((30, 40), (42, 43, 44)):
                for row in evaluate(host, seconds, rate, seed):
                    if writer is None:
                        writer = csv.DictWriter(stream, fieldnames=list(row))
                        writer.writeheader()
                    writer.writerow(row)
                stream.flush()


if __name__ == "__main__":
    main()
