import unittest
import numpy as np
from scipy.fft import idct
from config import PARAMS
from core.embed import embed
from experiments.compare_strength import embed_trial
from core.extract import extract


class WeakBandTests(unittest.TestCase):
    def test_weak_band_moves_less_and_decodes_without_flag(self):
        p = dict(PARAMS, n_bits=60)
        spectrum = np.zeros((60, 1470))
        spectrum[:, 50] = 1
        spectrum[30:, 250] = 1
        host = idct(spectrum, norm="ortho").ravel()
        bits = np.arange(60) % 2
        default = embed(host, bits, p)
        soft = embed_trial(host, bits, p, "soft_weak_band")
        split = 30 * 1470
        np.testing.assert_allclose((soft-host)[:split], 0.75*(default-host)[:split], atol=1e-12)
        np.testing.assert_array_equal(soft[split:], default[split:])
        np.testing.assert_array_equal(extract(soft, p, use_search=False), bits)
        np.testing.assert_array_equal(embed_trial(host, bits, p, "baseline"), default)
