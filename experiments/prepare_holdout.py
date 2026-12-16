"""Prepare fixed, previously unused excerpts from librosa's example library."""
import hashlib
import json
from pathlib import Path

import librosa
import numpy as np
import soundfile as sf
from scipy.io import wavfile
from scipy.signal import resample_poly

TRACKS = ("brahms", "choice", "fishin", "nutcracker", "pistachio", "vibeace")


def excerpt(path):
    with sf.SoundFile(path) as stream:
        fs = stream.samplerate
        stream.seek(5 * fs)
        x = stream.read(10 * fs, always_2d=True).mean(axis=1)
    if len(x) != 10 * fs or not np.isfinite(x).all():
        raise ValueError("Need a finite excerpt from 5 to 15 seconds")
    x = resample_poly(x, 44100, fs)
    peak = float(np.max(np.abs(x)))
    if not peak:
        raise ValueError("Silent excerpt")
    gain = 0.8 / peak
    return np.rint(x * gain * 32768).astype("<i2"), gain, fs


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extra", action="store_true", help="Prepare the separate pitch stress test")
    args = parser.parse_args()
    folder = Path("data/location_extra" if args.extra else "data/holdout")
    tracks = ("sweetwaltz", "drese") if args.extra else TRACKS
    folder.mkdir(parents=True, exist_ok=True)
    meta = {}
    for name in tracks:
        src = Path(librosa.ex(name, hq=True))
        pcm, gain, fs = excerpt(src)
        dest = folder / (name + ".wav")
        if dest.exists():
            rate, old = wavfile.read(dest)
            if rate != 44100 or old.dtype != pcm.dtype or not np.array_equal(old, pcm):
                raise FileExistsError(dest)
        else:
            wavfile.write(dest, 44100, pcm)
        meta[name] = dict(source=src.name, fs=fs, gain=gain,
                          sha256=hashlib.sha256(dest.read_bytes()).hexdigest())
        print(name, fs, gain, flush=True)
    (folder / "inputs.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
