"""Package a built course site and the web runtime, excluding local experiment data."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parent


def package(frontend, output, release_notes=None):
    site = frontend.resolve() / 'dist'
    config = Path('methods/qim_desync.json')
    if (frontend/'public'/config).read_bytes() != (site/config).read_bytes():
        raise ValueError('Stale method config. Rebuild the frontend.')
    manifest = json.loads((site/config).read_text(encoding='utf-8-sig'))
    for example in manifest['examples']:
        for key in ('input', 'output'):
            item = site / example[key]['src']
            if not item.resolve().is_relative_to(site) or not item.is_file():
                raise ValueError('Missing or invalid QIM sample')
    files = {}
    if release_notes:
        files['VERSION.md'] = release_notes.read_bytes()
    for name in ('config.py','verify_demo.py','requirements-web.txt','requirements-tooling.txt',
                 'experiments/__init__.py','experiments/temporal_decoder.py',
                 'experiments/transcode.py','experiments/extract_crop.py','docs/cloud.md'):
        files['README.md' if name=='docs/cloud.md' else name] = (ROOT/name).read_bytes()
    for folder in ('core','metrics','attacks','webapp'):
        for path in (ROOT/folder).glob('*.py'):
            files[path.relative_to(ROOT).as_posix()] = path.read_bytes()
    for path in site.rglob('*'):
        if not path.is_file():
            continue
        rel = path.relative_to(site)
        if (not path.resolve().is_relative_to(site) or any(x.startswith('.') for x in rel.parts)
                or rel.parts[0] not in {'index.html','favicon.svg','assets','methods','templates','samples'}
                or path.suffix.lower() not in {'.html','.js','.css','.svg','.wav','.png','.json'}):
            raise ValueError(f'Unexpected site file: {rel}')
        files['site/'+rel.as_posix()] = path.read_bytes()
    if 'site/index.html' not in files or not any(k.endswith('.js') for k in files):
        raise ValueError('Missing frontend bundle')
    docker = (ROOT/'Dockerfile').read_text(encoding='utf8')
    source = 'COPY --from=frontend / /app/site/'
    if docker.count(source)!=1:
        raise ValueError('Review Dockerfile before packaging')
    files['Dockerfile'] = docker.replace(source,'COPY site/ /app/site/\nCOPY verify_demo.py ./').encode()
    files['SHA256SUMS'] = ''.join(f'{hashlib.sha256(data).hexdigest()}  {name}\n'
                                  for name,data in sorted(files.items())).encode()
    with ZipFile(output, 'x', ZIP_DEFLATED) as archive:
        for name,data in sorted(files.items()):
            archive.writestr(name,data)
    print(output, len(files), hashlib.sha256(output.read_bytes()).hexdigest())


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('frontend', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--release-notes', type=Path, help='Include version and scope as VERSION.md')
    args=parser.parse_args()
    package(args.frontend,args.output,args.release_notes)
