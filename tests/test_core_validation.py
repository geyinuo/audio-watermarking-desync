import unittest
import numpy as np
from scipy.fft import idct
from config import PARAMS
from core.common import band_indices
from core.embed import embed
from core.extract import extract


class CoreValidationTests(unittest.TestCase):
    def test_silence_and_invalid_requests_fail_clearly(self):
        params=dict(PARAMS,n_bits=10)
        for host,bits in [(np.zeros(44100),np.ones(10)),(np.ones(2),np.ones(10)),
                          (np.ones(44100),np.full(10,2)),(np.ones(44100),np.ones(9))]:
            with self.assertRaises(ValueError):embed(host,bits,params)
        with self.assertRaises(ValueError):extract(np.zeros(44100),params)
        with self.assertRaises(ValueError):extract(np.ones(44100),dict(params,search_step=0))
        with self.assertRaises(ValueError):extract(np.ones(44100),dict(params,f4=30000),False)

    def test_exact_zero_midband_has_finite_reconstruction(self):
        params=dict(PARAMS,n_bits=10)
        frame_len=4410
        low,_=band_indices(frame_len,params["f1"],params["f2"],params["fs"])
        coefficients=np.zeros((10,frame_len));coefficients[:,low]=1
        host=idct(coefficients,type=2,norm="ortho",axis=1).reshape(-1)
        bits=np.arange(10)%2
        # Also verify frame tails and source arrays are preserved.
        source=np.concatenate((host,[0.123]))
        original=source.copy()
        marked=embed(source,bits,params)
        self.assertTrue(np.all(np.isfinite(marked)))
        np.testing.assert_array_equal(source,original)
        self.assertEqual(marked[-1],source[-1])
        np.testing.assert_array_equal(extract(marked,params,False),bits)
