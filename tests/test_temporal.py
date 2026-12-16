import unittest

import numpy as np
from config import PARAMS
from core.embed import embed
from experiments.compare_temporal import extract_temporal, temporal_features, rubberband


class TemporalTests(unittest.TestCase):
    def test_ties_keep_clean_features_and_endpoints(self):
        marks = np.tile([0.25, 0.75], 100)
        np.testing.assert_array_equal(temporal_features(marks, 1), marks)
        mixed = np.tile([0.33, 0.67], 100)
        adjusted = temporal_features(mixed, 1)
        np.testing.assert_array_equal(adjusted[[0, -1]], mixed[[0, -1]])
        self.assertLess(np.abs(adjusted-marks).mean(), np.abs(mixed-marks).mean())

    def test_clean_extraction(self):
        rng = np.random.default_rng(8)
        host = rng.normal(0, 0.1, 44100)
        bits = rng.integers(0, 2, 40)
        params = dict(PARAMS, n_bits=len(bits))
        result = extract_temporal(embed(host, bits, params), params)
        np.testing.assert_array_equal(result["bits"], bits)
        self.assertEqual(result["estimated_factor"], 1)

    def test_location_cost_and_clean_roundtrip(self):
        from experiments.compare_temporal import location_cost, temporal_variants

        self.assertEqual(location_cost(1, 400), 0)
        self.assertAlmostEqual(location_cost(0.8, 400), location_cost(1.25, 400))
        self.assertGreater(location_cost(1.4, 400), location_cost(1.1, 400))
        rng = np.random.default_rng(29)
        bits = rng.integers(0, 2, 30)
        params = dict(PARAMS, n_bits=len(bits))
        marked = embed(rng.normal(0, 0.1, 44100), bits, params)
        result = temporal_variants(marked, params)["localized"]
        np.testing.assert_array_equal(result["bits"], bits)
        self.assertEqual(result["estimated_factor"], 1)

    def test_location_stats(self):
        from experiments.summarize_location import stats

        row = dict(attack="TSM", factor="1.2", baseline="0.4", adjusted="0.3",
                   localized="0.1", baseline_factor="0.6", adjusted_factor="0.7",
                   localized_factor="1")
        summary = stats([row, dict(row, localized="0.4")])
        self.assertEqual((summary["improved"], summary["worse"]), (1, 1))
        self.assertEqual(summary["localized_pct"], 25)
        self.assertEqual(summary["localized_mae"], 0)

    def test_rubberband_duration_and_pitch(self):
        fs = 44100
        x = 0.4*np.sin(2*np.pi*440*np.arange(2*fs)/fs)
        for name in ("PSM", "TSM"):
            for factor in (0.8, 0.9, 1.1, 1.2):
                y = rubberband(x, name, factor, fs, smooth=True)
                expected_length = len(x) / (factor if name == "TSM" else 1)
                self.assertLess(abs(len(y)/expected_length-1), 0.01)
                spectrum = np.abs(np.fft.rfft(y*np.hanning(len(y))))
                peak = spectrum.argmax()*fs/len(y)
                self.assertAlmostEqual(peak, 440*(factor if name == "PSM" else 1), delta=3)
