import unittest
import numpy as np

from config import PARAMS
from experiments.compare_formula_noise import compensate
from experiments.paper_formula import embed_formula, extract_formula
from experiments.run_formula_native import PROFILES


class FormulaNoiseTests(unittest.TestCase):
    def test_preserve_clean_and_check_noisy_decision(self):
        rng = np.random.default_rng(711)
        p = dict(PARAMS, n_bits=30)
        host = rng.normal(size=p['fs'])
        bits = rng.integers(0, 2, p['n_bits'])
        for profile in ('N_literal', 'N_zero_bit0'):
            choice = PROFILES[profile]
            marked, _ = embed_formula(host, bits, p, choice)
            clean = extract_formula(marked, p, choice)
            np.testing.assert_array_equal(compensate(marked, p, choice, clean)['bits'], bits)
            noisy = marked + rng.normal(scale=.1, size=marked.size)
            raw = extract_formula(noisy, p, choice)
            result = compensate(noisy, p, choice, raw)
            self.assertLessEqual(result['residual'], raw['residual'])
            self.assertEqual(result['bits'].shape, bits.shape)
