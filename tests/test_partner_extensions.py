import unittest

import numpy as np

from config import PARAMS
from core.crop_recovery import recover_crop
from core.embed import embed
from experiments.codec_pair import calibrate
from experiments.crop_ratios import recover_ratios
from experiments.crop_warning import pcm16
from experiments.run_formula_native import PROFILES


class ExtensionTests(unittest.TestCase):
    def test_two_unequal_cuts(self):
        rng = np.random.default_rng(77)
        p = dict(PARAMS, n_bits=300)
        bits = rng.integers(0, 2, 300)
        host = rng.normal(0, .05, 441000)
        marked = pcm16(embed(host, bits, p))
        first = 14709
        x = np.r_[marked[:90123], marked[90123+first:300321], marked[300321+2*first:]]
        raw = recover_crop(x, p, len(host))
        result = recover_ratios(x, p, len(host), raw)
        valid = result['valid']
        self.assertGreater(valid.mean(), .85)
        self.assertLess(valid.mean(), .91)
        self.assertLess(np.mean(result['bits'][valid] != bits[valid]), .01)

    def test_preserve_exact_marks(self):
        bits = np.tile([0,1],50)
        raw = dict(features=np.tile([.75,1.25],50), gamma=1., bits=bits)
        decoded, scale = calibrate(raw, PROFILES['N_zero_bit0'])
        self.assertEqual(scale, 1.)
        np.testing.assert_array_equal(bits, decoded)

    def test_consistent_gain(self):
        values = np.tile([.75,1.25,1.75,2.25],50)
        raw = dict(features=values*1.03, gamma=1., bits=np.zeros(len(values)))
        decoded, scale = calibrate(raw, PROFILES['N_zero_bit0'])
        self.assertAlmostEqual(scale,1.03)
        np.testing.assert_array_equal(decoded,np.tile([0,1],100))
