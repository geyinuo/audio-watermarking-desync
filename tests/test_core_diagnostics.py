import unittest
import numpy as np
from core.embed import embed
from core.extract import extract, extract_diagnostics
from config import PARAMS


class CoreDiagnosticTests(unittest.TestCase):
    def test_shared_decoding_and_roundtrip(self):
        rng=np.random.default_rng(42)
        host=rng.normal(0,0.1,44100)
        params=dict(PARAMS,n_bits=30)
        bits=rng.integers(0,2,30)
        marked=embed(host,bits,params)
        for search in (False,True):
            result=extract_diagnostics(marked,params,search)
            np.testing.assert_array_equal(result["bits"],extract(marked,params,search))
            np.testing.assert_array_equal(bits,result["bits"])
            self.assertEqual(result["features"].shape,(30,))
            self.assertGreater(result["gamma"],0)

    def test_forced_factor_is_explicit_diagnostic(self):
        host=np.random.default_rng(2).normal(0,0.1,44100)
        params=dict(PARAMS,n_bits=30)
        direct=extract_diagnostics(host,params,False)
        forced=extract_diagnostics(host,params,True,diagnostic_factor=1.0)
        np.testing.assert_array_equal(direct["bits"],forced["bits"])
        self.assertTrue(forced["oracle_diagnostic"])
        self.assertFalse(direct["oracle_diagnostic"])
        with self.assertRaises(ValueError):
            extract_diagnostics(host,params,diagnostic_factor=float("nan"))
