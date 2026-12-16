"""Controlled simulation of music re-encoding and narrowband delivery."""
import argparse
import csv
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import imageio_ffmpeg
import numpy as np
from scipy.signal import resample_poly

from attacks import apply_attack
from config import PARAMS
from core.crypto import encrypt
from core.embed import embed
from core.extract import extract_diagnostics
from experiments.run_experiments import load_wav
from metrics import ber, snr


def routes(marked):
    # Reuse the exact same first encode for every downstream branch.
    def mp3(x):
        return apply_attack(x, "MP3", bitrate=64, fs=44100,
                            ffmpeg=imageio_ffmpeg.get_ffmpeg_exe())

    yield "clean", marked
    once = mp3(marked)
    yield "mp3", once
    yield "mp3_twice", mp3(once)
    for rate in (16000, 8000):
        for prefix, signal in (("", marked), ("mp3_", once)):
            low = resample_poly(signal, rate, 44100)
            restored = resample_poly(low, 44100, rate)
            yield f"{prefix}{rate}", restored[:len(signal)]


def compare(job):
    source, rate, seed, narrow_k = job
    host = load_wav(source, 44100)
    if len(host) != 441000:
        raise ValueError("Use 10-second clips for exact sample count matching")
    n = rate * 10
    bits = encrypt(np.random.default_rng(seed).integers(0, 2, n))
    rows = []
    for mode, scale in (("default", 1), ("narrow", 0.5)):
        params = dict(PARAMS, k=0.23 if mode == "default" else narrow_k, n_bits=n)
        for key in ("f1", "f2", "f3", "f4"):
            params[key] *= scale
        marked = embed(host, bits, params)
        quality = snr(host, marked)
        for route, audio in routes(marked):
            if len(audio) != len(host):
                raise ValueError("Codec changed the timeline")
            result = extract_diagnostics(audio, params)
            error = ber(bits, result["bits"])
            if route == "clean" and error:
                raise ValueError("Unprocessed watermark failed")
            rows.append(dict(source=source.name, bps=rate, seed=seed, mode=mode,
                             route=route, ber=error, snr_db=quality,
                             peak=float(np.max(np.abs(marked))),
                             factor=result["estimated_factor"]))
    return rows


def summarize(rows):
    groups = {}
    for row in rows:
        key = row["route"], row["bps"]
        trial = row["source"], row["seed"]
        pair = groups.setdefault(key, {}).setdefault(trial, {})
        if row["mode"] in pair:
            raise ValueError("duplicate trial")
        pair[row["mode"]] = row["ber"]
    output = []
    for (route, rate), trials in groups.items():
        if any(set(pair) != {"default", "narrow"} for pair in trials.values()):
            raise ValueError("unpaired trial")
        a, b = np.array([(p["default"], p["narrow"]) for p in trials.values()]).T
        output.append(dict(route=route, bps=rate, pairs=len(a),
                           default_pct=100*a.mean(), narrow_pct=100*b.mean(),
                           improved=int((b < a).sum()), worse=int((b > a).sum())))
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--narrow-k", type=float, default=0.23, help="Strength for lower bands only")
    parser.add_argument("wav", nargs="+", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if len({p.name for p in args.wav}) != len(args.wav):
        parser.error("duplicate source name")
    args.output.mkdir(parents=True, exist_ok=False)
    manifest = dict(default_k=0.23, narrow_k=args.narrow_k, ffmpeg=imageio_ffmpeg.get_ffmpeg_version(), mp3_kbps=64,
                    inputs={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in args.wav})
    (args.output / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    jobs = [(p, rate, seed, args.narrow_k) for p in args.wav for rate in (30, 40) for seed in (42, 43, 44)]
    with ThreadPoolExecutor(4) as pool:
        rows = [row for group in pool.map(compare, jobs) for row in group]
    for filename, data in [("trials.csv", rows), ("summary.csv", summarize(rows))]:
        with (args.output / filename).open("x", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(data[0]))
            writer.writeheader()
            writer.writerows(data)


if __name__ == "__main__":
    main()
