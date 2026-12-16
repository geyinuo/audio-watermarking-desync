import unittest
import numpy as np
from config import PARAMS
from core.crop_recovery import AmbiguousSplice, recover_crop
from core.crypto import encrypt
from core.embed import embed
from experiments.extract_crop import format_payload


class SingleCutTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(97)
        self.params = dict(PARAMS, n_bits=120)
        self.bits = rng.integers(0, 2, 120)
        self.audio = embed(rng.normal(0, 0.08, 120*1102+60), encrypt(self.bits), self.params)

    def recover(self, start, size):
        cut = np.r_[self.audio[:start], self.audio[start+size:]]
        return recover_crop(cut, self.params, len(self.audio))

    def test_noninteger_and_integer_gaps(self):
        for size in (12*1102, 12*1102+350):
            result = self.recover(40*1102+501, size)
            text = format_payload(result, True)
            self.assertEqual(text.count("?"), 13)
            self.assertTrue(all(c == "?" or int(c) == bit for c, bit in zip(text, self.bits)))

    def test_exact_frame_boundary_is_ambiguous(self):
        with self.assertRaises(AmbiguousSplice):
            self.recover(20*1102, 12*1102)

    def test_invalid_length(self):
        with self.assertRaises(ValueError):
            recover_crop(self.audio, self.params, len(self.audio))
