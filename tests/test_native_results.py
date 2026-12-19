import csv
import json
from pathlib import Path
import tempfile
import unittest
from experiments.run_native_reproduction import collect


class NativeResultTests(unittest.TestCase):
    def test_quality_only_keeps_source_parameters_and_backend_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            quality=[dict(source='sample.wav',index=1,error='',odg=-.81,self_odg=.2)]
            (root/'quality.json').write_text(json.dumps(quality),encoding='utf-8')
            spec=dict(quality_only=True,jobs=[dict(source='sample.wav',bps=40,seed=401,
                      mapping='N',quantizer='nearest',params={'k':.12},snr_db=35.)])
            rows=collect(root,spec)
            self.assertEqual(rows[0]['source'],'sample.wav')
            self.assertEqual(rows[0]['odg'],-.81)
            self.assertEqual(rows[0]['k'],.12)
            with (root/'trials.csv').open(newline='',encoding='utf-8') as stream:
                written=list(csv.DictReader(stream))
            self.assertEqual(len(written),1)
            self.assertEqual(written[0]['mapping'],'N')
            self.assertEqual(written[0]['error'],'')


if __name__=='__main__':unittest.main()
