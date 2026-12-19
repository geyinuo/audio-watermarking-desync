import unittest
import numpy as np
from scipy.fft import dct,idct
from config import PARAMS
from core.common import frame_audio,band_indices
from core.embed import embed
from core.extract import extract_diagnostics
from experiments.perceptual_embed import embed_weighted


class WeightedEmbeddingTests(unittest.TestCase):
    def test_preserves_baseline_marks_low_band_and_tail(self):
        rng=np.random.default_rng(908)
        p=dict(PARAMS,n_bits=40)
        host=rng.normal(0,.03,40*1102+17)
        before=host.copy();bits=rng.integers(0,2,40)
        ordinary=embed(host,bits,p);weighted=embed_weighted(host,bits,p)
        spectra=[dct(frame_audio(x,40)[0],norm='ortho',axis=1)
                 for x in (host,ordinary,weighted)]
        start,stop=band_indices(1102,3000,6000,44100)
        np.testing.assert_allclose(np.linalg.norm(spectra[1][:,start:stop],axis=1),
                                   np.linalg.norm(spectra[2][:,start:stop],axis=1),rtol=1e-9)
        np.testing.assert_allclose(spectra[0][:,:start],spectra[2][:,:start],atol=1e-12)
        np.testing.assert_array_equal(weighted[-17:],host[-17:])
        np.testing.assert_array_equal(host,before)
        np.testing.assert_array_equal(extract_diagnostics(weighted,p)['bits'],bits)

    def test_zero_mid_band_has_finite_decodable_embedding(self):
        rng=np.random.default_rng(909)
        p=dict(PARAMS,n_bits=40)
        spectrum=np.zeros((40,1102))
        spectrum[:,30:100]=rng.normal(0,.1,(40,70))
        host=idct(spectrum,norm='ortho',axis=1).ravel()
        bits=rng.integers(0,2,40)
        marked=embed_weighted(host,bits,p)
        self.assertTrue(np.isfinite(marked).all())
        np.testing.assert_array_equal(extract_diagnostics(marked,p)['bits'],bits)


if __name__=='__main__':unittest.main()
