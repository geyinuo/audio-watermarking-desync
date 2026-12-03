"""Evaluate paired exact arrays with an external McGill PQevalAudio installation."""
import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path
import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly


def quote(path):
    return str(Path(path).resolve()).replace("'", "''").replace("\\", "/")


def evaluate(arrays, tool, matlab, output, control=False):
    arrays, tool, output = Path(arrays).resolve(), Path(tool).resolve(), Path(output).resolve()
    if not (tool/"PQevalAudio.m").is_file():
        raise ValueError("tool directory must contain PQevalAudio.m")
    with np.load(arrays,allow_pickle=False) as data:
        host, marked = data["host"], data["watermarked"]
        if "fs" in data and (data["fs"].shape != () or int(data["fs"]) != 44100):
            raise ValueError("only 44100Hz exact arrays are supported")
    if host.ndim != 1 or host.shape != marked.shape or not host.size:
        raise ValueError("expected equal-length nonempty mono arrays")
    if not np.all(np.isfinite(host)) or not np.all(np.isfinite(marked)):
        raise ValueError("nonfinite audio")
    output.mkdir(parents=True,exist_ok=False)
    # Exact arrays exported by the 44.1kHz experiment runner; identical conversion for both.
    reference = resample_poly(host,160,147).astype(np.float32)
    test = resample_poly(marked,160,147).astype(np.float32)
    wavfile.write(output/"reference.wav",48000,reference)
    wavfile.write(output/"watermarked.wav",48000,test)
    cases=[("self",output/"reference.wav"),("watermarked",output/"watermarked.wav")]
    if control:
        rng=np.random.default_rng(42)
        noise=rng.normal(0,np.sqrt(np.mean(reference**2)),reference.size)
        wavfile.write(output/"awgn_0db.wav",48000,(reference+noise).astype(np.float32))
        cases.append(("awgn_0db",output/"awgn_0db.wav"))
    compat=Path(__file__).resolve().parent/"matlab_compat"
    commands=[f"addpath('{quote(compat)}');",f"cd('{quote(tool)}');"]
    for name,path in cases:
        commands += [f"disp('CASE_{name}');",f"PQevalAudio('{quote(output/'reference.wav')}','{quote(path)}');"]
    script=output/"run_quality.m"
    script.write_text("\n".join(commands),encoding="utf-8")
    with (output/"matlab.log").open("w",encoding="utf-8") as log:
        process=subprocess.run([matlab,"-batch",f"run('{quote(script)}')"],stdout=log,
                               stderr=subprocess.STDOUT,timeout=600)
    if process.returncode:
        raise RuntimeError(f"MATLAB failed; inspect {output/'matlab.log'}")
    text=(output/"matlab.log").read_text(encoding="utf-8",errors="replace")
    values=re.findall(r"Objective Difference Grade:\s*([-+0-9.eE]+)",text)
    if len(values)!=len(cases):
        raise RuntimeError("missing or ambiguous ODG output; inspect log")
    scores={case[0]:float(value) for case,value in zip(cases,values)}
    if not all(np.isfinite(v) for v in scores.values()):
        raise ValueError("nonfinite ODG")
    tool_files={str(p.relative_to(tool)): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in sorted(tool.rglob("*.m"))}
    result=dict(tool_files_sha256=tool_files,backend="McGill PQevalAudio-v1r0 external installation",input_fs=44100,
                evaluation_fs=48000,resampling="scipy resample_poly 160/147",scores=scores,
                input_sha256=hashlib.sha256(arrays.read_bytes()).hexdigest(),
                tool_sha256=hashlib.sha256((tool/"PQevalAudio.m").read_bytes()).hexdigest(),
                note="Raw outputs, not clamped. External tool requires documented compatibility fixes.")
    (output/"result.json").write_text(json.dumps(result,indent=2,allow_nan=False),encoding="utf-8")
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arrays",help="44.1kHz exact_arrays.npz exported by run_experiments")
    parser.add_argument("--tool-dir",required=True)
    parser.add_argument("--matlab",default="matlab")
    parser.add_argument("--output-dir",required=True)
    parser.add_argument("--control",action="store_true",help="also evaluate deterministic 0dB AWGN")
    args=parser.parse_args()
    print(json.dumps(evaluate(args.arrays,args.tool_dir,args.matlab,args.output_dir,args.control),indent=2))


if __name__ == "__main__":
    main()
