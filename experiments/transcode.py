"""Controlled 64 kbps AAC encode/decode for 44.1 kHz mono."""
import subprocess
import tempfile
from pathlib import Path

import imageio_ffmpeg
import numpy as np

def aac_roundtrip(audio):
    """Use M4A timestamps to remove codec priming, trim only trailing padding."""
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    with tempfile.TemporaryDirectory() as folder:
        path = str(Path(folder) / "audio.m4a")
        subprocess.run([ffmpeg, "-v", "error", "-f", "f64le", "-ar", "44100",
                        "-ac", "1", "-i", "pipe:0", "-c:a", "aac", "-b:a", "64k", path],
                       input=np.asarray(audio, dtype="<f8").tobytes(), check=True, timeout=60)
        decoded = subprocess.run([ffmpeg, "-v", "error", "-i", path, "-f", "f64le",
                                  "-ar", "44100", "-ac", "1", "pipe:1"],
                                 stdout=subprocess.PIPE, check=True, timeout=60)
    samples = np.frombuffer(decoded.stdout, dtype="<f8")
    if not 0 <= len(samples) - len(audio) < 1024:
        raise ValueError("Unexpected AAC padding")
    return samples[:len(audio)]
