"""Recreate the encrypted strength sweep and measure paired ODG in one MATLAB run."""
import argparse
import csv
import re
import subprocess
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly

from config import PARAMS
from core.crypto import encrypt
from experiments.compare_strength import embed_trial
from experiments.evaluate_quality import quote
from experiments.run_experiments import load_wav
from metrics import snr


def trials(path, alternative="snr_target"):
    unique = {}
    with Path(path).open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            key = tuple(row[k] for k in ("source", "bps", "seed", "mode"))
            values = {k: row[k] for k in ("source", "bps", "seed", "mode", "k", "snr_db")}
            if row["mode"] not in ("baseline", alternative):
                raise ValueError("unexpected trial mode")
            if unique.setdefault(key, values) != values:
                raise ValueError("inconsistent strength trial")
    if not unique or any((s, b, seed, m) not in unique for s,b,seed,_ in unique
                         for m in ("baseline", alternative)):
        raise ValueError("expected paired baseline and alternative trials")
    return list(unique.values())


def prepare(path, data, tool, out, alternative="snr_target"):
    rows = trials(path, alternative)
    out.mkdir(parents=True, exist_ok=False)
    compat = Path(__file__).parent / "matlab_compat"
    commands = [f"addpath('{quote(compat)}');", f"cd('{quote(tool)}');"]
    refs = {}
    for i, row in enumerate(rows):
        src = row["source"]
        host = load_wav(data / src, PARAMS["fs"])
        n = round(len(host) * int(row["bps"]) / PARAMS["fs"])
        bits = encrypt(np.random.default_rng(int(row["seed"])).integers(0, 2, n))
        marked = embed_trial(host, bits, dict(PARAMS, n_bits=n, k=float(row["k"])), row["mode"])
        if not np.isclose(snr(host, marked), float(row["snr_db"]), atol=1e-7, rtol=0):
            raise ValueError(f"signal mismatch at trial {i}")
        if src not in refs:
            ref = out / f"ref_{len(refs)}.wav"
            refs[src] = ref
            wavfile.write(ref, 48000, resample_poly(host, 160, 147).astype(np.float32))
            commands.append(f"disp('SELF_{i}'); PQevalAudio('{quote(ref)}','{quote(ref)}');")
        test = out / f"marked_{i}.wav"
        wavfile.write(test, 48000, resample_poly(marked, 160, 147).astype(np.float32))
        commands.append(f"disp('TEST_{i}'); PQevalAudio('{quote(refs[src])}','{quote(test)}');")
    (out / "evaluate.m").write_text("\n".join(commands), encoding="utf-8")
    return rows


def collect(rows, out):
    log = (out / "matlab.log").read_text(encoding="utf-8", errors="replace")
    scores = {}
    for section in re.split(r"(?=^(?:SELF|TEST)_\d+\s*$)", log, flags=re.M)[1:]:
        key = section.splitlines()[0].strip()
        values = re.findall(r"Objective Difference Grade:\s*([-+0-9.eE]+)", section)
        if key in scores or len(values) != 1 or not np.isfinite(float(values[0])):
            raise ValueError(f"invalid score {key}")
        scores[key] = float(values[0])
    refs = {}
    for i, row in enumerate(rows):
        if row["source"] not in refs:
            refs[row["source"]] = scores[f"SELF_{i}"]
        row.update(odg=scores[f"TEST_{i}"], self_odg=refs[row["source"]])
    with (out / "quality.csv").open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv")
    parser.add_argument("--data", type=Path, default=Path("data"))
    parser.add_argument("--tool-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--matlab", default="matlab")
    parser.add_argument("--alternative", choices=["snr_target", "soft_weak_band"], default="snr_target")
    args = parser.parse_args()
    out = args.output
    rows = prepare(args.csv, args.data, args.tool_dir, out, args.alternative)
    with (out / "matlab.log").open("w") as stream:
        subprocess.run([args.matlab, "-batch", f"run('{quote(out/'evaluate.m')}')"],
                       stdout=stream, stderr=subprocess.STDOUT, check=True, timeout=1800)
    collect(rows, out)


if __name__ == "__main__":
    main()
