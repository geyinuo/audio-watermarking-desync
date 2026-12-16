"""Create an original plucked melody and its actual API output for the catalog."""
import argparse
from pathlib import Path

import numpy as np
import soundfile as sf

from .processing import FS, process


def melody():
    rng = np.random.default_rng(109)
    audio = np.zeros(6 * FS)
    for i, note in enumerate([62, 69, 74, 76, 78, 74, 69, 66, 59, 66, 71, 74,
                              78, 76, 74, 71, 55, 62, 67, 71, 73, 69, 66, 62]):
        start = i * FS // 4
        t = np.arange(min(FS, len(audio)-start)) / FS
        freq = 440 * 2**((note-69)/12)
        tone = sum(np.sin(2*np.pi*freq*h*t) * np.exp(-(3+h*0.4)*t) / h
                   for h in range(1, 15))
        pluck = rng.normal(size=len(t)) * 0.25 * np.exp(-40*t)
        audio[start:start+len(t)] += (tone + pluck) * (1-np.exp(-500*t))
    audio[-FS//6:] *= np.linspace(1, 0, len(audio[-FS//6:]))
    return 0.75 * audio / np.max(np.abs(audio))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    folder = parser.parse_args().output
    folder.mkdir(parents=True, exist_ok=False)
    source = folder / "input.wav"
    sf.write(source, melody(), FS, subtype="PCM_16")
    with source.open("rb") as stream:
        message, files = process(stream, {})
    for name, (_, _, data) in files.items():
        (folder / name).write_bytes(data)
    print(message)


if __name__ == "__main__":
    main()
