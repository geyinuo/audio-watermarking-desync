import unittest
import numpy as np
from scipy.signal import resample
from config import PARAMS
from core.embed import embed
from core.extract import extract_diagnostics
from core.aligned_extract import align_sample_grid, extract_aligned


class ResampledAlignmentTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(184)
        self.host = rng.normal(0, .08, 44116)
        self.bits = rng.integers(0, 2, 30)
        self.params = dict(PARAMS, n_bits=30)
        self.marked = embed(self.host, self.bits, self.params)

    def test_clean_preserves_tail_and_params(self):
        original = self.params.copy()
        audio, params = align_sample_grid(self.marked, self.params, len(self.marked))
        np.testing.assert_array_equal(audio, self.marked)
        np.testing.assert_array_equal(extract_aligned(audio, params, len(audio))['bits'], self.bits)
        self.assertEqual(self.params, original)
        self.assertIsNot(params, self.params)

    def test_uniform_scaling_preserves_physical_frequency_search(self):
        # Ideal resampling is only an algebraic check, not a real TSM benchmark.
        received = resample(self.marked, len(self.marked)*5//4)
        result = extract_aligned(received, self.params, len(self.marked))
        np.testing.assert_array_equal(result['bits'], self.bits)
        self.assertAlmostEqual(result['estimated_factor'], .8)
        self.assertAlmostEqual(result['effective_fs'], 44100*.8)

    def test_identity_matches_baseline_features(self):
        expected = extract_diagnostics(self.marked, self.params)
        actual = extract_aligned(self.marked, self.params, len(self.marked))
        np.testing.assert_array_equal(actual['features'], expected['features'])

    def test_reject_invalid_side_information(self):
        for count in (True, 0, 29, 44116.5):
            with self.assertRaises(ValueError):
                extract_aligned(self.marked, self.params, count)
        with self.assertRaises(ValueError):
            extract_aligned(np.array([np.nan]), self.params, 44116)


if __name__ == '__main__':
    unittest.main()
