import unittest
import numpy as np
from config import PARAMS
from core.common import embedding_mark,nearest_mark
from core.embed import embed
from core.extract import extract


class QuantizerAuditTests(unittest.TestCase):
    def test_modes_and_positive_lattices(self):
        for bit in (0,1):
            for value in (0.,0.1,0.49,0.51,1.4,2.2):
                self.assertEqual(embedding_mark(value,1,bit),nearest_mark(value,1,bit))
                mark=embedding_mark(value,1,bit,"rounded_positive")
                self.assertGreater(mark,0)
                self.assertAlmostEqual(mark%1,0.25 if bit else 0.75)
        self.assertEqual(embedding_mark(1.4,1,1,"rounded_positive"),1.25)
        self.assertEqual(embedding_mark(0.1,1,1,"rounded_positive"),1.25)
        with self.assertRaises(ValueError):embedding_mark(1,1,1,"unknown")

    def test_alternative_roundtrip(self):
        rng=np.random.default_rng(8)
        host=rng.normal(0,0.1,44100);bits=rng.integers(0,2,30)
        params=dict(PARAMS,n_bits=30,embedding_quantizer="rounded_positive")
        np.testing.assert_array_equal(bits,extract(embed(host,bits,params),params,False))
