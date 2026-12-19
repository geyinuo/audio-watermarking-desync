"""Sensitivity study using Table IV SNR as an embedding target, not paper k."""
import argparse
import csv
from pathlib import Path

import numpy as np
from scipy.fft import dct

from attacks import apply_attack
from config import PARAMS
from core.common import band_indices, compute_gamma, frame_audio, round_half_up
from core.crypto import encrypt
from core.embed import embed
from core.extract import extract
from experiments.run_experiments import load_wav
from metrics import ber, snr


def select_strength(host, bits, params, target_db, *, max_k=0.6):
    """Choose k before attack. Orthonormal DCT preserves squared error."""
    if not np.isfinite(max_k) or max_k < 0.1 or not np.isfinite(target_db):
        raise ValueError("invalid strength ceiling or SNR target")
    frames, width = frame_audio(host, len(bits))
    spectrum = dct(frames, norm="ortho", axis=1)

    def norms(lo, hi):
        a, b = band_indices(width, params[lo], params[hi], params["fs"])
        return np.linalg.norm(spectrum[:, a:b], axis=1)

    low = norms("f1", "f2").mean()
    mid = norms("f3", "f4")
    if low <= np.finfo(float).eps or params.get("embedding_quantizer", "nearest") != "nearest":
        raise ValueError("requires nonzero low band and nearest quantizer")
    # Each mid-band vector changes length along its own direction.
    offset = np.where(bits == 1, 0.25, 0.75)
    energy = np.sum(host**2)

    def distance(k):
        gamma = k * low
        marks = gamma * (np.maximum(0, round_half_up(mid/gamma - offset)) + offset)
        error = np.sum((marks - mid)**2)
        return abs(10*np.log10(energy/error) - target_db) if error else np.inf

    for k in sorted((i/100 for i in range(10, int(np.floor(max_k*100))+1)), key=distance):
        marked = embed(host, bits, dict(params, k=k))
        if np.min(marked) >= -1 and np.max(marked) < 1:
            return k
    raise ValueError("no candidate fits the PCM range")


def embed_trial(host, bits, params, mode):
    """Only for the weak-band ablation. Keep the paper embedder unchanged."""
    marked = embed(host, bits, params)
    if mode == "soft_weak_band":
        frames, width = frame_audio(host, len(bits))
        spectrum = dct(frames, norm="ortho", axis=1)
        start, stop = band_indices(width, params["f3"], params["f4"], params["fs"])
        weak = np.linalg.norm(spectrum[:, start:stop], axis=1) < compute_gamma(spectrum, params)
        # IDCT is linear. Blend only complete frames, leaving the tail untouched.
        out = marked[:frames.size].reshape(frames.shape)
        out[weak] = frames[weak] + 0.75 * (out[weak] - frames[weak])
    return marked


def compare(source, rate, seed, alternative="snr_target"):
    target = {30: 25.67, 40: 25.39}[rate]
    host = load_wav(source, PARAMS["fs"])
    n = round(len(host)*rate/PARAMS["fs"])
    bits = encrypt(np.random.default_rng(seed).integers(0, 2, n))
    p = dict(PARAMS, k=0.23, n_bits=n)
    selected = select_strength(host, bits, p, target) if alternative == "snr_target" else p["k"]
    for mode, k in (("baseline", 0.23), (alternative, selected)):
        params = dict(p, k=k)
        marked = embed_trial(host, bits, params, mode)
        quality = snr(host, marked)
        peak = np.max(np.abs(marked))
        if not np.array_equal(extract(marked, params), bits):
            raise RuntimeError("clean round trip failed")
        for name in ("TSM", "PSM"):
            for factor in (0.8, 0.9, 1.1, 1.2):
                kw = {"fs": params["fs"]} if name == "PSM" else {}
                received = apply_attack(marked, name, factor=factor, **kw)
                yield dict(source=Path(source).name, bps=rate, seed=seed, mode=mode,
                           k=k, snr_db=quality, peak=peak, attack=name, factor=factor,
                           ber=ber(bits, extract(received, params)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wav", nargs="+")
    parser.add_argument("--output", required=True)
    parser.add_argument("--alternative", choices=["snr_target", "soft_weak_band"], default="snr_target")
    args = parser.parse_args()
    path = Path(args.output)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", newline="", encoding="utf-8") as stream:
        writer = None
        for source in args.wav:
            for rate in (30, 40):
                for seed in (42, 43, 44):
                    for row in compare(source, rate, seed, args.alternative):
                        if writer is None:
                            writer = csv.DictWriter(stream, fieldnames=list(row))
                            writer.writeheader()
                        writer.writerow(row)
                    stream.flush()


if __name__ == "__main__":
    main()
