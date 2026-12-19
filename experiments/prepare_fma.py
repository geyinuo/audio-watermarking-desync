"""Fetch a reproducible genre-balanced subset from the original FMA archive.

HTTP range requests read only the ZIP directory and selected members. ZIP CRCs
are checked by zipfile; the manifest records source IDs, licenses and hashes.
This is a new FMA sample, not the closed-source paper's undisclosed track list.
"""
import argparse
import csv
import hashlib
import io
import json
import time
import urllib.request
import zipfile
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy.io import wavfile
from scipy.signal import resample_poly

BASE='https://os.unil.cloud.switch.ch/fma/'
GENRES=('Blues','Classical','Hip-Hop','Jazz','Pop','Rock')


class RemoteZipReader(io.RawIOBase):
    def __init__(self,url):
        self.url=url
        self.position=0
        self.cache_start=0
        self.cache=b''
        request=urllib.request.Request(url,headers={'Range':'bytes=0-0'})
        with urllib.request.urlopen(request,timeout=45) as response:
            if response.status!=206:raise IOError('server does not support byte ranges')
            self.length=int(response.headers['Content-Range'].split('/')[-1])
            self.etag=response.headers.get('ETag')
        self.downloaded=0

    def seekable(self):return True
    def readable(self):return True
    def tell(self):return self.position

    def seek(self,offset,whence=0):
        if whence==0:self.position=offset
        elif whence==1:self.position+=offset
        elif whence==2:self.position=self.length+offset
        else:raise ValueError('invalid whence')
        if self.position<0:raise ValueError('negative position')
        return self.position

    def read(self,size=-1):
        if size<0:size=self.length-self.position
        size=min(size,self.length-self.position)
        if size<=0:return b''
        if size>64*1024**2:raise IOError('refusing unexpectedly large range')
        offset=self.position-self.cache_start
        if not(0<=offset and offset+size<=len(self.cache)):
            end=min(self.length-1,self.position+max(size,65536)-1)
            headers={'Range':f'bytes={self.position}-{end}'}
            if self.etag:headers['If-Match']=self.etag
            for attempt in range(3):
                try:
                    with urllib.request.urlopen(urllib.request.Request(self.url,headers=headers),timeout=60) as r:
                        expected=f'bytes {self.position}-{end}/{self.length}'
                        if r.status!=206 or r.headers.get('Content-Range')!=expected:
                            raise IOError('unexpected range response')
                        payload=r.read(end-self.position+2)
                    if len(payload)!=end-self.position+1:raise IOError('truncated range')
                    break
                except (OSError,TimeoutError):
                    if attempt==2:raise
                    time.sleep(1)
            self.cache_start=self.position
            self.cache=payload
            self.downloaded+=len(payload)
            offset=0
        self.position+=size
        return self.cache[offset:offset+size]


def metadata(folder):
    target=folder/'tracks.csv'
    if not target.exists():
        reader=RemoteZipReader(BASE+'fma_metadata.zip')
        with zipfile.ZipFile(reader) as archive:
            data=archive.read('fma_metadata/tracks.csv')
        target.write_bytes(data)
        print('metadata bytes',reader.downloaded,flush=True)
    with target.open(encoding='utf-8',newline='') as stream:
        rows=csv.reader(stream)
        major,minor=next(rows),next(rows)
        next(rows)
        keys=list(zip(major,minor))
        return [dict(zip(keys,row)) for row in rows]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,default=Path('data/fma_matched'))
    p.add_argument('--per-genre',type=int,default=2)
    p.add_argument('--seed',type=int,default=602)
    a=p.parse_args()
    a.output.mkdir(parents=True,exist_ok=True)
    rows=metadata(a.output)
    rng=np.random.default_rng(a.seed)
    chosen=[]
    for genre in GENRES:
        candidates=[r for r in rows if r.get(('set','subset')) in ('small','medium')
                    and r.get(('track','genre_top'))==genre]
        seen=set();selected=[]
        for index in rng.permutation(len(candidates)):
            row=candidates[index];artist=row[('artist','id')]
            if artist in seen:continue
            seen.add(artist);selected.append(row)
            if len(selected)==a.per_genre:break
        if len(selected)!=a.per_genre:raise ValueError(f'insufficient artists: {genre}')
        chosen.extend(selected)
    plan=[dict(track_id=int(r[('','')]),genre=r[('track','genre_top')],
               artist=r[('artist','name')],title=r[('track','title')],
               license=r[('track','license')],track_url=r.get(('track','url'))) for r in chosen]
    plan_path=a.output/'selection.json'
    if plan_path.exists() and json.loads(plan_path.read_text(encoding='utf-8'))!=plan:
        raise ValueError('existing selection differs')
    plan_path.write_text(json.dumps(plan,indent=2,ensure_ascii=False),encoding='utf-8')
    reader=RemoteZipReader(BASE+'fma_medium.zip')
    records=[]
    with zipfile.ZipFile(reader) as archive:
        for item in plan:
            number=f'{item["track_id"]:06d}'
            member=f'fma_medium/{number[:3]}/{number}.mp3'
            mp3=a.output/(number+'.mp3')
            if not mp3.exists():mp3.write_bytes(archive.read(member))
            audio,fs=sf.read(mp3,always_2d=True)
            if not np.isfinite(audio).all() or len(audio)<29*fs:
                raise ValueError(f'invalid audio {member}')
            mono=audio.mean(axis=1)
            # Retain original level. PCM clipping is counted explicitly.
            mono=resample_poly(mono,44100,fs)
            pcm=np.rint(np.clip(mono,-1,32767/32768)*32768).astype('<i2')
            target=a.output/f'{item["genre"].lower()}_{number}.wav'
            if target.exists():
                old_fs,old=wavfile.read(target)
                if old_fs!=44100 or not np.array_equal(old,pcm):raise FileExistsError(target)
            else:wavfile.write(target,44100,pcm)
            records.append(dict(**item,member=member,wav=target.name,original_fs=fs,
                                original_channels=audio.shape[1],samples=len(pcm),
                                clipped_samples=int(np.count_nonzero(abs(mono)>=1)),
                                mp3_sha256=hashlib.sha256(mp3.read_bytes()).hexdigest(),
                                wav_sha256=hashlib.sha256(target.read_bytes()).hexdigest()))
            print(item['genre'],number,len(pcm)/44100,flush=True)
    manifest=dict(source=reader.url,archive_etag=reader.etag,seed=a.seed,
                  conversion='mean channels; resample_poly to 44100; PCM16; no gain normalization',
                  note='Independent seeded FMA selection; paper track IDs unavailable.',
                  tracks_csv_sha256=hashlib.sha256((a.output/'tracks.csv').read_bytes()).hexdigest(),
                  tracks=records)
    (a.output/'inputs.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False),encoding='utf-8')
    print('audio archive bytes transferred',reader.downloaded,flush=True)


if __name__=='__main__':main()
