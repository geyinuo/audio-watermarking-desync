"""Exercise the deployed site via HTTP using its own samples. Standard library only."""
import argparse
import json
from urllib.request import Request, urlopen
from uuid import uuid4


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def verify(base):
    def fetch(path, data=None, headers=None):
        request = Request(base + '/' + path.lstrip('/'), data, headers or {})
        with urlopen(request, timeout=90) as response:
            return response.read()

    def run(params, audio):
        boundary = uuid4().hex
        body = b''
        for name, value in [('method_id', 'qim_desync'), ('parameters', json.dumps(params))]:
            body += (f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"'
                     f'\r\n\r\n{value}\r\n').encode()
        body += (f'--{boundary}\r\nContent-Disposition: form-data; name="audio"; '
                 'filename="sample.wav"\r\nContent-Type: audio/wav\r\n\r\n').encode()
        body += audio + f'\r\n--{boundary}--\r\n'.encode()
        result = json.loads(fetch('process', body, {
            'Content-Type': f'multipart/form-data; boundary={boundary}'}))
        files = {item['filename']: item['url'] for item in result['artifacts']}
        check(fetch(files['bits.png']).startswith(b'\x89PNG'), 'Invalid result image')
        return json.loads(fetch(files['report.json'])), files

    check(json.loads(fetch('health'))['status'] == 'ok', 'Service unavailable')
    check(b'<script' in fetch(''), 'Missing frontend')
    method = json.loads(fetch('methods/qim_desync.json'))
    print('Frontend API:', method['adapter']['endpoint'])
    tested = set()
    for sample in method['examples']:
        params = sample['parameters']
        attack = params['attack']
        tested.add(attack)
        check(fetch(sample['output']['src']).startswith(b'RIFF'), 'Missing preview')
        report, files = run(params, fetch(sample['input']['src']))
        clean = report['ber'] if attack == 'none' else report['clean_ber']
        check(report['n_bits'] == 180 and clean == 0, 'Clean extraction failed')
        if attack == 'none':
            audio = fetch(files['watermarked.wav'])
            recovered, _ = run(dict(params, mode='extract', bit_count=180), audio)
            check(recovered['extracted'] == report['reference'], 'Re-upload mismatch')
            print('Clean and re-upload: 180/180 correct')
        else:
            check(fetch(files['processed.wav']).startswith(b'RIFF'), 'Invalid processed WAV')
            alt = report['comparison']
            print(attack, 'errors:', report['errors'], '->', alt['errors'],
                  'missing:', alt.get('erased', 0))
            if attack == 'crop':
                check(alt['erased'] == alt['extracted'].count('?') > 0, 'Missing crop marks')
            if attack == 'noise':
                check(alt['errors'] < report['errors'], 'No improvement on noise demo')
    expected = next(p for p in method['parameters'] if p['name'] == 'attack')
    check({item['value'] for item in expected['options']} == tested, 'Missing demo presets')
    print('PASS')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8765)
    verify(f'http://127.0.0.1:{parser.parse_args().port}')
