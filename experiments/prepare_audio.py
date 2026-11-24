"""Prepare an explicit music excerpt as mono 44.1kHz PCM16 WAV."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import numpy as np
from scipy.signal import resample_poly
from scipy.io import wavfile
import soundfile as sf


def prepare(source, output, start=0, seconds=10):
    source, output = Path(source).resolve(), Path(output).resolve()
    manifest = output.with_suffix(".source.json")
    if output.suffix.lower() != ".wav":
        raise ValueError("output must be a WAV file")
    if output.exists() or manifest.exists():
        raise FileExistsError("output or manifest already exists")
    if not math.isfinite(start) or start < 0 or not math.isfinite(seconds) or seconds <= 0:
        raise ValueError("invalid excerpt times")
    with sf.SoundFile(source) as audio:
        fs, channels = audio.samplerate, audio.channels
        begin, count = round(start*fs), round(seconds*fs)
        if count < 1 or begin+count > len(audio):
            raise ValueError("source is shorter than the requested excerpt")
        audio.seek(begin)
        samples = audio.read(count, dtype="float64", always_2d=True).mean(axis=1)
    if not np.all(np.isfinite(samples)):
        raise ValueError("audio contains nonfinite samples")
    if fs != 44100:
        divisor = math.gcd(fs, 44100)
        samples = resample_poly(samples, 44100//divisor, fs//divisor)
    samples = samples[:round(seconds*44100)]
    if np.max(np.abs(samples)) >= 1:
        raise ValueError("excerpt would clip PCM16; choose another source or normalize explicitly")
    pcm = np.clip(np.rint(samples*32768), -32768, 32767).astype("<i2")
    output.parent.mkdir(parents=True, exist_ok=True)
    wavfile.write(output, 44100, pcm)
    with source.open("rb") as stream:
        source_hash = hashlib.file_digest(stream, "sha256").hexdigest()
    details = dict(source=str(source), original_fs=fs, original_channels=channels,
                   start_sample=begin, input_samples=count, output_samples=len(pcm),
                   output_fs=44100, output_format="mono PCM16", normalization="none",
                   source_sha256=source_hash,
                   output_sha256=hashlib.sha256(output.read_bytes()).hexdigest())
    manifest.write_text(json.dumps(details, indent=2), encoding="utf-8")
    return details


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source")
    parser.add_argument("output")
    parser.add_argument("--start", type=float, default=0)
    parser.add_argument("--seconds", type=float, default=10)
    args = parser.parse_args()
    print(json.dumps(prepare(args.source, args.output, args.start, args.seconds), indent=2))


if __name__ == "__main__":
    main()
