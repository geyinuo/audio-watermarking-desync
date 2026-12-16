"""Test timeline rounding separately from frequency search, with declared payload rate."""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import mean

import numpy as np

from attacks import apply_attack
from config import PARAMS
from core.crypto import encrypt
from core.embed import embed
from core.extract import extract_diagnostics
from experiments.compare_temporal import rubberband, temporal_variants
from experiments.run_experiments import load_wav
from metrics import ber


def align_frames(audio, n, fs, bps):
    """Use original whole-frame boundaries mapped to the received timeline."""
    original = round(n * fs / bps)
    if original < n or len(audio) < n:
        raise ValueError("not enough samples for the payload")
    # The encoder leaves original % n samples unmarked at the end.
    step = (original // n) * len(audio) / original
    width = int(step)
    if width == 0:
        raise ValueError("empty projected frame")
    starts = np.rint(np.arange(n) * step).astype(int)
    return np.lib.stride_tricks.sliding_window_view(audio, width)[starts].reshape(-1)


def compare(job):
    path, rate, seed, engine = job
    fs = PARAMS["fs"]
    host = load_wav(path, fs)
    if len(host) != 10 * fs:
        raise ValueError("expected 10 seconds")
    n = 10 * rate
    params = dict(PARAMS, n_bits=n, k=0.23)
    bits = encrypt(np.random.default_rng(seed).integers(0, 2, n))
    marked = embed(host, bits, params)
    rows = []
    for factor in (1., 0.8, 0.9, 1.1, 1.2):
        if factor == 1:
            audio = marked
        elif engine == "librosa":
            audio = apply_attack(marked, "TSM", factor=factor)
        else:
            audio = rubberband(marked, "TSM", factor, fs, smooth=engine.endswith("smooth"))
        aligned = align_frames(audio, n, fs, rate)
        row = dict(source=path.name, bps=rate, seed=seed, engine=engine,
                   factor=factor, samples=len(audio))
        for key, x in (("original", audio), ("aligned", aligned)):
            fixed = extract_diagnostics(x, params, diagnostic_factor=1.)
            blind = temporal_variants(x, params)["localized"]
            row[key + "_fixed"] = ber(bits, fixed["bits"])
            row[key + "_blind"] = ber(bits, blind["bits"])
            if factor == 1 and (row[key + "_fixed"] or row[key + "_blind"]):
                raise RuntimeError("clean round trip failed")
        rows.append(row)
    return rows


def summarize(rows):
    for group in ("six", "extra", "all"):
        for engine in ("librosa", "rubberband", "rubberband_smooth", "all"):
            for rate in (30, 40, "all"):
                selected = [r for r in rows if r["factor"] != 1
                            and (group == "all" or (group == "six") == (r["seed"] < 94))
                            and engine in ("all", r["engine"]) and rate in ("all", r["bps"])]
                result = dict(group=group, engine=engine, bps=rate, pairs=len(selected))
                for key in ("original_fixed", "aligned_fixed", "original_blind", "aligned_blind"):
                    result[key] = round(100 * mean(r[key] for r in selected), 4)
                delta = [r["aligned_blind"] - r["original_blind"] for r in selected]
                result.update(improved=sum(x < 0 for x in delta), worse=sum(x > 0 for x in delta))
                yield result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    jobs = [(path, rate, seed, engine)
            for folder, seeds in (("holdout", (91,92,93)), ("location_extra", (94,95,96)))
            for path in sorted(Path("data", folder).glob("*.wav"))
            for rate in (30,40) for seed in seeds
            for engine in ("librosa","rubberband","rubberband_smooth")]
    if len(jobs) != 144:
        parser.error("prepare the six holdout and two extra tracks first")
    apply_attack(np.zeros(4096), "TSM", factor=1.)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    summary = args.output.with_name(args.output.stem + "_summary.csv")
    if summary.exists():
        parser.error(f"{summary} already exists")
    trials = []
    with args.output.open("x", newline="", encoding="utf8") as stream, ThreadPoolExecutor(5) as pool:
        writer = None
        for rows in pool.map(compare, jobs):
            if writer is None:
                writer = csv.DictWriter(stream, fieldnames=rows[0])
                writer.writeheader()
            writer.writerows(rows)
            stream.flush()
            trials.extend(rows)
    totals = list(summarize(trials))
    with summary.open("x", newline="", encoding="utf8") as stream:
        writer = csv.DictWriter(stream, fieldnames=totals[0])
        writer.writeheader()
        writer.writerows(totals)


if __name__ == "__main__":
    main()
