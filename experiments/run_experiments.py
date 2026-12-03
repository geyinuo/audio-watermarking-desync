"""可重复的最小实验；合成信号仅用于流程验证，不代表论文复现结果。"""
import argparse
import hashlib
import importlib.metadata
import platform
import subprocess
import csv
import json
import time
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from attacks import apply_attack
from metrics import ber, snr
from config import PARAMS
from core.embed import embed
from core.extract import extract


def load_wav(path, fs):
    rate, raw = wavfile.read(path)
    if rate != fs:
        raise ValueError(f"expected {fs} Hz WAV, got {rate}; resample explicitly first")
    if raw.dtype.kind == "u":
        midpoint = (np.iinfo(raw.dtype).max + 1) / 2
        audio = (raw.astype(np.float64) - midpoint) / midpoint
    elif raw.dtype.kind == "i":
        audio = raw.astype(np.float64) / (-float(np.iinfo(raw.dtype).min))
    elif raw.dtype.kind == "f":
        audio = raw.astype(np.float64)
    else:
        raise ValueError("unsupported WAV sample format")
    if audio.ndim == 2:
        audio = audio.mean(axis=1)
    if audio.ndim != 1 or not audio.size or not np.all(np.isfinite(audio)):
        raise ValueError("invalid audio")
    return audio


def run(args):
    params = dict(PARAMS, n_bits=args.n_bits)
    rng = np.random.default_rng(args.seed)
    if args.wav:
        host = load_wav(args.wav, params["fs"])
        source, source_type = str(Path(args.wav).resolve()), "wav"
    else:
        host = rng.standard_normal(round(args.seconds * params["fs"]))
        host = 0.8 * host / np.max(np.abs(host))
        source, source_type = "synthetic_white_noise", "smoke_test_only"
    if args.k is not None:
        params["k"] = args.k
    if args.bps is not None:
        params["n_bits"] = max(1, round(len(host)/params["fs"]*args.bps))
    bits = rng.integers(0, 2, params["n_bits"])
    marked = embed(host, bits, params)
    embedding_snr = snr(host, marked)
    if args.export_audio:
        export = Path(args.output).with_suffix("")
        export.mkdir(parents=True, exist_ok=False)
        # Float WAV preserves the actual waveform; no hidden clipping or normalization.
        wavfile.write(export/"host.wav", params["fs"], host.astype(np.float32))
        wavfile.write(export/"watermarked.wav", params["fs"], marked.astype(np.float32))
        np.savez(export/"exact_arrays.npz", host=host, watermarked=marked, bits=bits, fs=params["fs"])
        peaks = dict(host_peak=float(np.max(np.abs(host))),
                     watermarked_peak=float(np.max(np.abs(marked))),
                     samples_outside_pcm_range=int(np.count_nonzero((marked < -1) | (marked >= 1))),
                     note="Float WAV; no normalization. PEAQ backend must validate its format requirements.")
        (export/"quality_input.json").write_text(json.dumps(peaks, indent=2), encoding="utf-8")
    cases = [("NONE", {}), ("AM", {"gain": 0.8}), ("AM", {"gain": 1.2}),
             ("AWGN", {"snr_db": 15, "seed": args.seed}),
             ("AWGN", {"snr_db": 20, "seed": args.seed}),
             ("LPF", {"fs": params["fs"], "cutoff": 8000})]
    if args.table3:
        cases += [("JIT", {"interval": 100, "seed": args.seed}),
                  ("CRP", {"fraction": 0.1, "random_position": True, "seed": args.seed})]
    if args.desync:
        cases += [(name, dict(factor=factor, **({"fs": params["fs"]} if name == "PSM" else {})))
                  for name in ("PSM", "TSM") for factor in (0.8, 0.9, 1.1, 1.2)]
    if args.scaling:
        cases += [("SCALE_RESAMPLE", {"factor": factor})
                  for factor in (0.8, 0.9, 1.0, 1.1, 1.2)]
    if args.extended:
        cases += [("MF", {"window": 3}), ("RS", {"fs": params["fs"], "target_fs": 22050}),
                  ("RQ", {"bits": 8}), ("CRP", {"fraction": 0.01, "position": 0.5})]
    if args.mp3:
        cases += [("MP3", {"fs": params["fs"], "bitrate": b}) for b in (64, 128)]
    rows = []
    for name, settings in cases:
        attacked = marked.copy() if name == "NONE" else apply_attack(marked, name, **settings)
        for search in (False, True):
            start = time.perf_counter()
            recovered = extract(attacked, params, use_search=search)
            error = ber(bits, recovered)
            rows.append(dict(source=source, source_type=source_type, seed=args.seed,
                             params=json.dumps(params, sort_keys=True), attack=name,
                             attack_params=json.dumps(settings, sort_keys=True), use_search=search,
                             input_samples=len(host), output_samples=len(attacked),
                             embedding_snr_db=embedding_snr, ber=error,
                             extraction_seconds=time.perf_counter()-start))
            print(f"{name:5} {settings!s:40} search={search} BER={error:.6f}")
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    try:
        revision = subprocess.run(
            ["git", "-c", f"safe.directory={Path(__file__).resolve().parents[1].as_posix()}",
             "rev-parse", "HEAD"], cwd=Path(__file__).resolve().parents[1],
            capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        revision = "unknown"
    versions = {}
    for package in ("numpy", "scipy", "imageio-ffmpeg", "librosa"):
        try:
            versions[package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            versions[package] = None
    manifest = dict(source=source, source_type=source_type, seed=args.seed, params=params,
                    host_sha256=hashlib.sha256(host.astype("<f8").tobytes()).hexdigest(),
                    bits_sha256=hashlib.sha256(bits.astype("u1").tobytes()).hexdigest(),
                    git_revision=revision, python=platform.python_version(), dependencies=versions,
                    note="Revision identifies HEAD; uncommitted changes may exist.",
                    cases=cases)
    output.with_suffix(".manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Embedding SNR: {embedding_snr:.3f} dB; CSV: {output}")
    if any(r["ber"] != 0 for r in rows if r["attack"] == "NONE"):
        raise RuntimeError("no-attack round trip failed; CSV retained for diagnosis")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wav", help="44.1 kHz WAV; stereo is averaged to mono")
    parser.add_argument("--seconds", type=float, default=2)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--repeats", type=int, default=1)
    capacity = parser.add_mutually_exclusive_group()
    capacity.add_argument("--n-bits", type=int, default=PARAMS["n_bits"])
    capacity.add_argument("--bps", type=float, help="bits per second of actual input duration")
    parser.add_argument("--k", type=float, help="per-run strength override; config.py is unchanged")
    parser.add_argument("--export-audio", action="store_true", help="export original/marked audio for listening and external quality evaluation")
    parser.add_argument("--mp3", action="store_true")
    parser.add_argument("--table3", action="store_true", help="JIT 1/100 and random contiguous 10% crop")
    parser.add_argument("--desync", action="store_true", help="librosa PSM and TSM sweeps")
    parser.add_argument("--scaling", action="store_true", help="ideal resampling sweep; not real PSM")
    parser.add_argument("--extended", action="store_true", help="also test MF, RS, RQ, CRP")
    parser.add_argument("--output", default="results/smoke.csv")
    args = parser.parse_args()
    if not np.isfinite(args.seconds) or args.seconds <= 0 or args.n_bits <= 0:
        parser.error("seconds and n-bits must be positive")
    if any(v is not None and (not np.isfinite(v) or v <= 0) for v in (args.k, args.bps)):
        parser.error("k and bps must be positive finite values")
    if args.repeats < 1:
        parser.error("repeats must be positive")
    initial_seed, output = args.seed, Path(args.output)
    for trial in range(args.repeats):
        args.seed = initial_seed + trial
        args.output = str(output if args.repeats == 1 else
                          output.with_name(f"{output.stem}_seed{args.seed}{output.suffix}"))
        run(args)


if __name__ == "__main__":
    main()
