import unittest
import numpy as np
from core.crypto import key_stream,encrypt,decrypt
from core.embed import embed
from core.extract import extract
from config import PARAMS


class CryptoTests(unittest.TestCase):
    def test_known_small_key_and_inverse(self):
        # p=[.72,.669312,.73482758688768], ascending order=[1,0,2].
        order,mask=key_stream(3)
        np.testing.assert_array_equal(order,[1,0,2])
        np.testing.assert_array_equal(mask,[1,1,1])
        np.testing.assert_array_equal(encrypt([0,1,0]),[0,1,1])
        for length in (1,30,300):
            bits=np.random.default_rng(length).integers(0,2,length)
            np.testing.assert_array_equal(decrypt(encrypt(bits)),bits)

    def test_errors_preserve_count_and_roundtrip(self):
        bits=np.random.default_rng(2).integers(0,2,30)
        cipher=encrypt(bits);damaged=cipher.copy();damaged[[1,4,9]]^=1
        self.assertEqual(np.count_nonzero(decrypt(damaged)!=bits),3)
        host=np.random.default_rng(3).normal(0,0.1,44100)
        params=dict(PARAMS,n_bits=30)
        marked=embed(host,cipher,params)
        np.testing.assert_array_equal(decrypt(extract(marked,params)),bits)

    def test_validation(self):
        for bits in ([],[0,2],[[0,1]]):
            with self.assertRaises(ValueError):encrypt(bits)
        with self.assertRaises(ValueError):key_stream(3,a=float("nan"))
