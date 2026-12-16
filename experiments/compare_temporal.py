"""Paired, same-waveform test of optional temporal compensation."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from pathlib import Path
import subprocess

import numpy as np
from scipy.fft import dct

from attacks import apply_attack
from config import PARAMS
from core.crypto import encrypt
from core.embed import embed
from core.common import frame_audio, band_indices
from core.extract import extract_diagnostics, decode_qim
from core.search import scaling_residuals
from experiments.run_experiments import load_wav
from metrics import ber


def temporal_features(values, gamma):
    """Optional adjacent-frame compensation, selected only by Eq. 28.

    A time stretcher may mix neighboring frames. Compare the original profile
    with a mild local contrast increase. Keep the endpoints and prefer raw
    values on ties. The choice is made once per band, never from target bits.
    """
    adjusted = values.copy()
    neighbors = (values[:-2] + values[2:]) / 2
    adjusted[1:-1] = np.maximum(0, values[1:-1] + 0.2 * (values[1:-1] - neighbors))

    def loss(x):
        return np.abs(np.mod(x, gamma / 2) - gamma / 4)

    # Conservative heuristic, not a statistical test: adjacent frames can
    # correlate. Ignore small reductions compared to frame-to-frame scatter.
    gain = loss(values) - loss(adjusted)
    threshold = 2 * gain.std() / np.sqrt(len(gain))
    return adjusted if gain.mean() > threshold else values


def location_cost(factor, n):
    """Soft preference for modest pitch shifts, independent of target bits.

    A uniform normalized distance in [0, 1/4] has variance 1/192.
    Charge one reference standard deviation of the sum per half-octave
    squared. This is a scale heuristic, not a statistical confidence bound.
    """
    return np.sqrt(n / 192) * (2 * np.log2(factor)) ** 2


def extract_temporal(received, params):
    return temporal_variants(received, params)["adjusted"]


def temporal_variants(received, params):
    """Experimental decoder for the unmodified paper reproduction encoder."""
    frames, width = frame_audio(received, params["n_bits"])
    spectrum = dct(frames, norm="ortho", axis=1)
    best = {}
    for row in scaling_residuals(spectrum, width, params):
        factor, gamma = row["factor"], row["gamma"]
        start, stop = band_indices(width, factor * params["f3"], factor * params["f4"], params["fs"])
        raw = np.linalg.norm(spectrum[:, start:stop], axis=1)
        values = temporal_features(raw, gamma)
        score = np.abs(np.mod(values, gamma / 2) - gamma / 4).sum() / gamma
        for key, cost in (("adjusted", score),
                          ("localized", score + location_cost(factor, len(values)))):
            if key not in best or cost < best[key][0]:
                best[key] = cost, values, factor, gamma
    return {key: dict(bits=np.array([decode_qim(v, gamma) for v in values]),
                      estimated_factor=factor)
            for key, (_, values, factor, gamma) in best.items()}


def rubberband(audio, name, factor, fs, *, smooth=False):
    """Independent pitch/tempo implementation. Keep its actual output length."""
    from imageio_ffmpeg import get_ffmpeg_exe
    option = {"TSM": "tempo", "PSM": "pitch"}[name]
    settings = f"rubberband={option}={factor}" + (":transients=smooth" if smooth else "")
    cmd = [get_ffmpeg_exe(), "-nostdin", "-v", "error", "-f", "f64le",
           "-ar", str(fs), "-ac", "1", "-i", "pipe:0", "-af",
           settings, "-f", "f64le", "pipe:1"]
    result = subprocess.run(cmd, input=np.asarray(audio, dtype="<f8").tobytes(),
                            capture_output=True, timeout=60)
    if result.returncode:
        raise RuntimeError(result.stderr.decode(errors="replace"))
    return np.frombuffer(result.stdout, dtype="<f8")


def compare(job, *, wide_pitch=False):
    path, rate, seed, engine = job
    fs = PARAMS["fs"]
    host = load_wav(path, fs)
    n = round(rate * len(host) / fs)
    params = dict(PARAMS, k=0.23, n_bits=n)
    bits = encrypt(np.random.default_rng(seed).integers(0, 2, n))
    marked = embed(host, bits, params)
    rows = []
    for name in ("NONE", "PSM", "TSM"):
        factors = (1.,) if name == "NONE" else (0.8, 0.9, 1.1, 1.2)
        if wide_pitch and name == "PSM":
            factors += (0.6, 1.4)
        for factor in factors:
            if name == "NONE":
                received = marked
            elif engine in ("rubberband", "rubberband_smooth"):
                received = rubberband(marked, name, factor, fs, smooth=engine == "rubberband_smooth")
            else:
                kw = {"fs": fs} if name == "PSM" else {}
                received = apply_attack(marked, name, factor=factor, **kw)
            row = dict(source=path.name, bps=rate, seed=seed, engine=engine,
                       attack=name, factor=factor, samples=len(received))
            variants = temporal_variants(received, params)
            variants["baseline"] = extract_diagnostics(received, params)
            for key, result in variants.items():
                row[key] = ber(bits, result["bits"])
                row[key + "_factor"] = result["estimated_factor"]
                if name == "NONE" and row[key]:
                    raise RuntimeError("clean round trip failed")
            # Diagnostic only. Tempo changes duration while preserving pitch.
            expected = factor if name == "PSM" else 1.0
            known = extract_diagnostics(received, params, diagnostic_factor=expected)
            row["known_frequency_ber"] = ber(bits, known["bits"])
            rows.append(row)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("wav", type=Path, nargs="+")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seeds", type=int, nargs="+", default=[71, 72, 73])
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--wide-pitch", action="store_true",
                        help="Also test 0.6 and 1.4 pitch ratios")
    args = parser.parse_args()
    if args.workers < 1 or any(seed < 0 for seed in args.seeds):
        parser.error("workers must be positive and seeds nonnegative")
    if len(set(args.seeds)) != len(args.seeds) or len({p.name for p in args.wav}) != len(args.wav):
        parser.error("duplicate seeds or input filenames")
    jobs = [(path, rate, seed, engine) for path in args.wav for rate in (30, 40)
            for seed in args.seeds for engine in ("librosa", "rubberband", "rubberband_smooth")]
    # Initialize librosa's lazy imports before running jobs in worker threads.
    apply_attack(np.zeros(4096), "TSM", factor=1.0)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", newline="", encoding="utf-8") as stream:
        with ThreadPoolExecutor(args.workers) as pool:
            writer = None
            for rows in pool.map(lambda job: compare(job, wide_pitch=args.wide_pitch), jobs):
                if writer is None:
                    writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
                    writer.writeheader()
                writer.writerows(rows)
                stream.flush()


if __name__ == "__main__":
    main()
