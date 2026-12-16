"""Paired controls for the 30 s Table II noise failure. No decoder changes."""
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


def controls(host, rate, seed):
    fs = PARAMS["fs"]
    if host.shape != (30 * fs,):
        raise ValueError("expected the 30-second Table II input")
    n = 10 * rate
    params = dict(PARAMS, k=0.23, n_bits=3*n)
    bits = encrypt(np.random.default_rng(seed).integers(0, 2, 3*n))
    marked = embed(host, bits, params)
    received = apply_attack(marked, "AWGN", snr_db=15, seed=seed)
    noise = received - marked
    full = extract_diagnostics(received, params)
    fixed = extract_diagnostics(received, params, False)
    clean = extract_diagnostics(marked, params, False)
    # Keep the same noise realization and scale it using each block's signal RMS.
    gains = np.linalg.norm(marked.reshape(3, -1), axis=1) * np.sqrt(3) / np.linalg.norm(marked)
    rescaled = (noise.reshape(3, -1) * gains[:, None]).ravel()
    adjusted = extract_diagnostics(marked + rescaled, params, False)
    # Compare ciphertext before undoing the permutation to keep errors in time order.
    for i in range(3):
        samples = slice(i*10*fs, (i+1)*10*fs)
        frames = slice(i*n, (i+1)*n)
        target = bits[frames]
        local = dict(params, n_bits=n)
        excerpt = embed(host[samples], target, local)
        local_noise = rescaled[samples]
        for scope, signal, reference, delta in (
            ("global", marked[samples], clean, noise[samples]),
            ("local_step", excerpt, None, noise[samples]),
            ("local_noise", marked[samples], clean, local_noise),
            ("local_both", excerpt, None, local_noise),
        ):
            # For global embedding the decoder must still use all 30 seconds.
            if reference is not None:
                out = fixed if scope == "global" else adjusted
                idx = frames
            else:
                reference = extract_diagnostics(signal, local, False)
                out = extract_diagnostics(signal + delta, local, False)
                idx = slice(None)
            shift = (out["features"][idx] / out["gamma"]
                     - reference["features"][idx] / reference["gamma"])
            search_stats = {}
            if scope == "global":
                # QIM marks are half a step apart. A half-step shift flips the
                # bit but leaves the search residual unchanged (Eq. 28).
                for label, result in (("fixed", fixed), ("auto", full)):
                    u = result["features"][frames] / result["gamma"]
                    diff = u - clean["features"][frames] / clean["gamma"]
                    search_stats[label + "_residual"] = np.mean(abs(u % 0.5 - 0.25))
                    search_stats[label + "_near_flip"] = np.mean(abs(diff % 1 - 0.5) < 0.125)
            yield dict(rate=rate, seed=seed, start_s=10*i, scope=scope,
                       step=reference["gamma"], noise_rms=np.sqrt(np.mean(delta**2)),
                       median_shift=np.median(shift), fixed_ber=np.mean(out["bits"][idx] != target),
                       auto_ber=np.mean(full["bits"][frames] != target) if scope == "global" else "",
                       factor=full["estimated_factor"] if scope == "global" else "", **search_stats)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wav")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    host = load_wav(args.wav, PARAMS["fs"])
    rows = [row for rate in (30, 40) for seed in (42, 43, 44)
            for row in controls(host, rate, seed)]
    path = Path(args.output)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
