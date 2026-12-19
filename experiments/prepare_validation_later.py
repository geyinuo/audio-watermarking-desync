"""Fixed, non-overlapping 15-25 s excerpts from the six existing recordings.

These are held-out excerpts, not six new independent source recordings.
"""
import hashlib
import json
from pathlib import Path
from scipy.io import wavfile
from experiments.prepare_holdout import excerpt


def main():
    original=json.loads(Path('data/holdout/inputs.json').read_text(encoding='utf-8'))
    output=Path('data/validation_later')
    output.mkdir(exist_ok=False)
    records={}
    for name,info in sorted(original.items()):
        source=Path('data/librosa')/info['source']
        pcm,gain,fs=excerpt(source,start_seconds=15)
        target=output/(name+'_later.wav')
        wavfile.write(target,44100,pcm)
        records[name]=dict(source=source.name,source_fs=fs,start_seconds=15,duration_seconds=10,
                           gain=gain,source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                           wav_sha256=hashlib.sha256(target.read_bytes()).hexdigest())
    (output/'inputs.json').write_text(json.dumps(records,indent=2),encoding='utf-8')


if __name__=='__main__':
    main()
