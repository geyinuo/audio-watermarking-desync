import unittest
from unittest.mock import patch

import numpy as np

from experiments.compare_delivery import routes, summarize


class DeliveryTests(unittest.TestCase):
    def test_paired_summary(self):
        rows = [dict(route="8000", bps=30, source="a.wav", seed=i, mode=m, ber=e)
                for i, pair in enumerate([(0.5, 0), (0, 0.1), (0, 0)])
                for m, e in zip(("default", "narrow"), pair)]
        result, = summarize(rows)
        self.assertEqual((result["pairs"], result["improved"], result["worse"]), (3, 1, 1))
        self.assertAlmostEqual(result["default_pct"], 50 / 3)
        self.assertAlmostEqual(result["narrow_pct"], 10 / 3)
        for invalid in (rows[:-1], rows + rows[:1]):
            with self.assertRaises(ValueError):
                summarize(invalid)

    @patch("experiments.compare_delivery.apply_attack", side_effect=lambda x, *a, **kw: x / 2)
    def test_bandwidth_and_shared_first_encode(self, encode):
        x = np.sin(2 * np.pi * 5000 * np.arange(44100) / 44100)
        audio = dict(routes(x))
        self.assertEqual(encode.call_count, 2)
        np.testing.assert_allclose(audio["mp3_twice"], x / 4)
        self.assertGreater(np.std(audio["16000"]), 0.65)
        self.assertLess(np.std(audio["8000"]), 0.01)
        np.testing.assert_allclose(audio["mp3_16000"], audio["16000"] / 2)
