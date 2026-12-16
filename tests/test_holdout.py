import tempfile
import unittest
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from experiments.prepare_holdout import excerpt
from experiments.summarize_holdout import read


class HoldoutTests(unittest.TestCase):
    def test_fixed_window_and_peak(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "fixture.wav"
            x = np.zeros(44100 * 15, dtype=np.int16)
            x[44100 * 5:] = 8192
            wavfile.write(path, 44100, x)
            pcm, gain, rate = excerpt(path)
            self.assertEqual((len(pcm), gain, rate), (441000, 3.2, 44100))
            self.assertTrue(np.all(pcm == 26214))
            wavfile.write(path, 44100, x[:-1])
            with self.assertRaises(ValueError):
                excerpt(path)

    def test_reject_missing_duplicate_and_invalid_ber(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "data.csv"
            for rows in ("", "a,0\na,0\n", "a,nan\n", "a,1.1\n"):
                path.write_text("source,ber\n" + rows, encoding="utf-8")
                with self.assertRaises(ValueError):
                    read(path, ["source"], [["a"]])
