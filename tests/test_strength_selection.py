import unittest
import numpy as np

from config import PARAMS
from core.embed import embed
from experiments.compare_strength import select_strength
from metrics import snr


class StrengthSelectionTests(unittest.TestCase):
    def test_selection_agrees_with_actual_waveforms_including_tail(self):
        rng = np.random.default_rng(19)
        host = rng.normal(0, 0.08, 44107)
        bits = rng.integers(0, 2, 30)
        params = dict(PARAMS, n_bits=len(bits))
        target = 25.67
        chosen = select_strength(host, bits, params, target)

        def deviation(k):
            return abs(snr(host, embed(host, bits, dict(params, k=k))) - target)

        self.assertEqual(chosen, min((i/100 for i in range(10, 61)), key=deviation))

    def test_silence_rejected(self):
        with self.assertRaises(ValueError):
            select_strength(np.zeros(44100), np.zeros(30), PARAMS, 25.67)
