"""Obtain six full FMA recordings and fixed 10/30/60/120-second excerpts.

Uses the first already-selected recording per genre, before seeing outcomes.
Excerpts are nested within each recording, not 24 independent source tracks.
"""
import argparse,hashlib,json,zipfile
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy.io import wavfile
from scipy.signal import resample_poly
from experiments.prepare_fma import RemoteZipReader,BASE,GENRES


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=Path('data/fma_durations'))
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    selection=json.loads(Path('data/fma_matched/selection.json').read_text(encoding='utf-8'))
    chosen=[next(row for row in selection if row['genre']==genre) for genre in GENRES]
    reader=RemoteZipReader(BASE+'fma_full.zip');records=[]
    with zipfile.ZipFile(reader) as archive:
        for item in chosen:
            number=f'{item["track_id"]:06d}'
            member=f'fma_full/{number[:3]}/{number}.mp3'
            source=args.output/(number+'.mp3')
            if not source.exists():source.write_bytes(archive.read(member))
            audio,fs=sf.read(source,always_2d=True)
            if len(audio)<120*fs or not np.isfinite(audio).all():raise ValueError(f'invalid full recording {number}')
            mono=resample_poly(audio.mean(axis=1),44100,fs)
            for seconds in (10,30,60,120):
                segment=mono[:seconds*44100]
                pcm=np.rint(np.clip(segment,-1,32767/32768)*32768).astype('<i2')
                target=args.output/f'{item["genre"].lower()}_{number}_{seconds}s.wav'
                if target.exists():
                    old_fs,old=wavfile.read(target)
                    if old_fs!=44100 or not np.array_equal(old,pcm):raise FileExistsError(target)
                else:wavfile.write(target,44100,pcm)
                records.append(dict(**item,source_member=member,seconds=seconds,wav=target.name,
                                    original_fs=fs,original_channels=audio.shape[1],
                                    clipped_samples=int(np.count_nonzero(abs(segment)>=1)),
                                    original_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                                    wav_sha256=hashlib.sha256(target.read_bytes()).hexdigest()))
            print(item['genre'],number,'all four durations prepared',flush=True)
    manifest=dict(source=reader.url,etag=reader.etag,
                  selection='first recording per genre from fixed seed-602 selection; no outcome-based selection',
                  conversion='mean channels, resample_poly to 44100, PCM16, no normalization',
                  note='Nested excerpts from six recordings; author Table I track identities unavailable.',tracks=records)
    (args.output/'inputs.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False),encoding='utf-8')
    print('archive bytes transferred',reader.downloaded,flush=True)
