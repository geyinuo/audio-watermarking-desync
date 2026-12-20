import csv
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
from scipy.io import savemat

from config import PARAMS
from experiments.fixed_search import cases, compare, summarize
from experiments.paper_formula import Interpretation, extract_formula


class FixedSearchTests(unittest.TestCase):
    def test_portable_batches(self):
        with tempfile.TemporaryDirectory() as tmp:
            audio = np.random.default_rng(0).normal(size=44100)
            bits = extract_formula(audio, PARAMS, Interpretation(), search=False)['bits']
            base = dict(source='demo', bps=30, profile='existing', params=PARAMS,
                        interpretation={}, seed=42)
            for name in ('formula', 'conditions_holdout', 'durations'):
                root = Path(tmp) / f'native_{name}_20261219'
                root.mkdir()
                job = base.copy()
                if name != 'formula':
                    job.update(condition=dict(name='lock'), attack='TSM', factor=.9,
                               reference_npz=r'C:\other\reference_01.npz')
                if name == 'durations':
                    job.update(duration=30)
                (root / 'manifest.json').write_text(json.dumps(dict(jobs=[job])))
                if name != 'conditions_holdout':
                    np.savez(root / 'reference_01.npz', bits=bits)
                rows = []
                for case, path, ref in cases(root, [job]):
                    savemat(path, dict(received=audio))
                    row = dict(source='demo', bps=30, profile='existing', seed=42,
                               attack=case['attack'], factor=case['factor'], ber=.25,
                               estimated_factor=1 if case['attack']=='TSM' else case['factor'])
                    if name == 'formula':
                        rows.append(dict(row, normalized=False, ber=.9))
                        row.update(normalized=True)
                    else:
                        row.update(condition='lock', duration=job.get('duration', 10))
                    rows.append(row)
                with (root / 'trials.csv').open('w', newline='') as stream:
                    writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
                    writer.writeheader()
                    writer.writerows(reversed(rows))
                paired = compare(root)
                self.assertEqual(len(paired), 8 if name == 'formula' else 1)
                for result in summarize(paired):
                    self.assertEqual(result['fixed_pct'], 0)
                    self.assertEqual(result['gain_pp'], -25)
                    self.assertEqual(result['exact_pct'], 100)
                with (root / 'trials.csv').open('a', newline='') as stream:
                    csv.DictWriter(stream, fieldnames=list(rows[-1])).writerow(rows[-1])
                with self.assertRaisesRegex(ValueError, 'duplicate'):
                    compare(root)
