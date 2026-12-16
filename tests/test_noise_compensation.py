import unittest

import numpy as np
from scipy.fft import idct

from config import PARAMS
from core.embed import embed
from core.extract import extract_diagnostics
from core.search import band_norms, estimate_noise_power


class NoiseCompensationTests(unittest.TestCase):
    def test_noise_power_and_nonnegative_energy(self):
        spectrum = np.random.default_rng(11).normal(0, 0.05, (200, 1000))
        self.assertAlmostEqual(estimate_noise_power(spectrum), 0.0025, delta=0.00015)
        np.testing.assert_allclose(band_norms(np.array([[3., 4.], [0., 0.]]), 4.5), [4., 0.])

    def test_blind_compensation_on_band_limited_music_surrogate(self):
        rng = np.random.default_rng(72)
        p = dict(PARAMS, n_bits=120)
        spectrum = np.zeros((120, 1470))
        spectrum[:, 5:30] = rng.normal(0, 1.6, (120, 25))
        spectrum[:, 34:166] = rng.normal(0, 0.22, (120, 132))
        spectrum[:, 200:400] = rng.normal(0, 0.045, (120, 200))
        host = idct(spectrum, norm="ortho", axis=1).ravel()
        bits = rng.integers(0, 2, 120)
        marked = embed(host, bits, p)
        enhanced = dict(p, noise_compensation=True)
        np.testing.assert_array_equal(extract_diagnostics(marked, enhanced)["bits"], bits)
        received = marked + rng.normal(0, 0.045, len(host))
        normal = extract_diagnostics(received, p)
        corrected = extract_diagnostics(received, enhanced)
        self.assertFalse(corrected["oracle_diagnostic"])
        self.assertLess(np.mean(corrected["bits"] != bits), np.mean(normal["bits"] != bits))
        np.testing.assert_array_equal(normal["bits"], extract_diagnostics(
            received, dict(p, noise_compensation=False))["bits"])
