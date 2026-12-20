import unittest
from unittest.mock import patch
import numpy as np
from config import PARAMS
from experiments.paper_formula import Interpretation, embed_formula, extract_formula


class FormulaNoiseExtensionTests(unittest.TestCase):
    def test_disabled_and_zero_estimate_preserve_each_interpretation(self):
        rng = np.random.default_rng(902)
        host = rng.normal(0, .05, 44100)
        bits = rng.integers(0, 2, 40)
        params = dict(PARAMS, n_bits=40)
        original = dict(params)
        for mode in ('nearest', 'literal', 'zero_bit0'):
            choice = Interpretation(mapping='N', endpoints='matlab', quantizer=mode)
            marked, _ = embed_formula(host, bits, params, choice)
            with patch('experiments.paper_formula.estimate_noise_power', return_value=0.) as estimate:
                base = extract_formula(marked, params, choice)
                estimate.assert_not_called()
                compensated = extract_formula(marked, params, choice, noise_compensation=True)
                estimate.assert_called_once()
            np.testing.assert_array_equal(base['bits'], compensated['bits'])
            np.testing.assert_array_equal(base['features'], compensated['features'])
            self.assertEqual(base['gamma'], compensated['gamma'])
            self.assertEqual(base['factor'], compensated['factor'])
            self.assertEqual(params, original)

    def test_existing_noise_receiver_parity(self):
        from core.extract import extract_diagnostics
        rng = np.random.default_rng(903)
        params = dict(PARAMS, n_bits=40)
        host = rng.normal(0, .1, 44100)
        marked, _ = embed_formula(host, rng.integers(0, 2, 40), params, Interpretation())
        received = marked + rng.normal(0, .01, len(marked))
        old = extract_diagnostics(received, dict(params, noise_compensation=True))
        new = extract_formula(received, params, Interpretation(), noise_compensation=True)
        np.testing.assert_array_equal(old['bits'], new['bits'])
        self.assertEqual(old['estimated_factor'], new['factor'])
