import unittest

import numpy as np

from config import PARAMS
from core.crop_recovery import recover_crop
from core.embed import embed
from experiments.crop_equal import recover_equal
from experiments.crop_warning import pcm16


class EqualCutTests(unittest.TestCase):
    def test_clean_single_result_is_preserved(self):
        base = dict(residual=.0001)
        self.assertIs(recover_equal(np.zeros(100), PARAMS, 110, base), base)

    def test_aligned_cuts_are_not_identifiable(self):
        base = dict(residual=.02)
        p = dict(PARAMS, n_bits=300)
        self.assertIs(recover_equal(np.zeros(396900), p, 441000, base), base)

    def test_two_equal_deletions(self):
        rng = np.random.default_rng(77)
        p = dict(PARAMS, n_bits=300)
        bits = rng.integers(0, 2, 300)
        host = rng.normal(0, .05, 441000)
        marked = pcm16(embed(host, bits, p))
        x = np.r_[marked[:90123], marked[90123+22057:300321], marked[300321+22057:]]
        raw = recover_crop(x, p, len(host))
        result = recover_equal(x, p, len(host), raw)
        valid = result['valid']
        self.assertGreater(valid.mean(), .85)
        self.assertLess(valid.mean(), .91)
        self.assertLess(np.mean(result['bits'][valid] != bits[valid]), .01)
