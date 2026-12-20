"""R4 paired PEAQ inputs on the six 10-second clips."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly

from config import PARAMS
from core.crypto import encrypt
from experiments.run_experiments import load_wav
from experiments.run_formula_native import PROFILES
from experiments.paper_formula import embed_formula


def prepare(folder, output, tool):
    output.mkdir(parents=True, exist_ok=False)  # MATLAB caches logs by job number
    jobs = []
    for path in sorted(folder.glob('*_10s.wav')):
        rate = 30 if path.stem.split('_')[0] in ('blues','classical','hip-hop') else 40
        host = load_wav(path, 44100)
        bits = encrypt(np.random.default_rng(711).integers(0, 2, rate*10))
        ref = output/path.name
        wavfile.write(ref, 48000, resample_poly(host,160,147).astype(np.float32))
        for k in (.23, .18):
            marked, _ = embed_formula(host, bits, dict(PARAMS,n_bits=len(bits),k=k),
                                      PROFILES['N_zero_bit0'])
            dest = output/f'{k}_{path.name}'
            wavfile.write(dest, 48000, resample_poly(marked,160,147).astype(np.float32))
            jobs.append(dict(source=path.name,k=k,bps=rate,reference_wav=str(ref.resolve()),
                             marked_wav=str(dest.resolve())))
    if len(jobs)!=12:
        raise ValueError('Expected six 10s clips')
    spec = dict(jobs=jobs, peaq_dir=str(tool.resolve()),
                compat_dir=str(Path('experiments/matlab_compat').resolve()))
    (output/'manifest.json').write_text(json.dumps(spec),encoding='utf8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('folder','output','tool'):
        parser.add_argument(name, type=Path)
    a = parser.parse_args()
    prepare(a.folder, a.output, a.tool)
