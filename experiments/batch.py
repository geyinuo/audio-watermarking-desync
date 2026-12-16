"""Run an explicit WAV/strength/bit-rate/seed experiment matrix."""
import argparse
import itertools
import json
import math
import subprocess
import sys
from pathlib import Path


def build_jobs(plan, base, output):
    sources = plan["sources"]
    strengths, rates, seeds = plan["strengths"], plan["bps"], plan["seeds"]
    if not sources or not strengths or not rates or not seeds:
        raise ValueError("all experiment axes must be nonempty")
    if any(not math.isfinite(v) or v <= 0 for v in strengths+rates):
        raise ValueError("strengths and bps must be positive finite numbers")
    if any(type(v) is not int or v < 0 for v in seeds):
        raise ValueError("seeds must be nonnegative integers")
    flags = plan.get("attacks", [])
    if any(flag not in ("mp3", "desync", "scaling", "extended", "table2", "table3", "encrypt") for flag in flags):
        raise ValueError("unknown attack suite")
    paths = [(base/entry).resolve() for entry in sources]
    for path in paths:
        if not path.is_file() or path.suffix.lower() != ".wav":
            raise ValueError(f"missing WAV: {path}")
    combinations = list(itertools.product(paths, strengths, rates, seeds))
    if len(set(combinations)) != len(combinations):
        raise ValueError("duplicate experiment combinations")
    jobs = []
    for index, (path, strength, rate, seed) in enumerate(combinations):
        target = output/f"trial_{index:04d}.csv"
        command = [sys.executable, "-m", "experiments.run_experiments", "--wav", str(path),
                   "--k", str(strength), "--bps", str(rate), "--seed", str(seed),
                   "--output", str(target)] + ["--"+flag for flag in flags]
        jobs.append(dict(command=command, output=str(target), source=str(path),
                         k=strength, bps=rate, seed=seed))
    return jobs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan")
    parser.add_argument("--output-dir", required=True, help="new directory; existing paths are rejected")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    plan_path = Path(args.plan).resolve()
    output = Path(args.output_dir).resolve()
    jobs = build_jobs(json.loads(plan_path.read_text(encoding="utf-8")), plan_path.parent, output)
    print(f"Prepared {len(jobs)} trials")
    if args.dry_run:
        for job in jobs:
            print(subprocess.list2cmdline(job["command"]))
        return
    output.mkdir(parents=True, exist_ok=False)
    ledger = output/"batch.json"
    root = Path(__file__).resolve().parents[1]
    for job in jobs:
        job["status"] = "pending"
    ledger.write_text(json.dumps(jobs, indent=2), encoding="utf-8")
    for job in jobs:
        job["status"] = "running"
        ledger.write_text(json.dumps(jobs, indent=2), encoding="utf-8")
        with Path(job["output"]).with_suffix(".log").open("w", encoding="utf-8") as log:
            process = subprocess.run(job["command"], cwd=root, stdout=log, stderr=subprocess.STDOUT)
        job["status"] = "passed" if process.returncode == 0 else "failed"
        job["returncode"] = process.returncode
        ledger.write_text(json.dumps(jobs, indent=2), encoding="utf-8")
    failed = sum(job["status"] == "failed" for job in jobs)
    print(f"Completed {len(jobs)} trials, failed={failed}; see {ledger}")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
