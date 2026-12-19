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


def excerpt(path, *, start_seconds=5):
    if not np.isfinite(start_seconds) or start_seconds<0:
        raise ValueError('start_seconds must be finite and nonnegative')
    with sf.SoundFile(path) as stream:
        fs = stream.samplerate
        stream.seek(round(start_seconds * fs))
        x = stream.read(10 * fs, always_2d=True).mean(axis=1)
    if len(x) != 10 * fs or not np.isfinite(x).all():
        raise ValueError("Need a finite 10-second excerpt at the requested position")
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
    # librosa 0.11 has no "drese" example. The second extra is explicitly
    # speech, useful as a stress test but not part of the paper's music set.
    tracks = ("sweetwaltz", "libri2") if args.extra else TRACKS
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
