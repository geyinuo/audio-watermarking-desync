import unittest
import numpy as np
from config import PARAMS
from core.embed import embed
from core.extract import extract_diagnostics
from experiments.paper_formula import Interpretation,quantize,decode,embed_formula,extract_formula,indices


class PaperFormulaTests(unittest.TestCase):
    def test_printed_zero_branch_and_signed_reconstruction_decode(self):
        values=np.array([.1,.1,.6,.6]);bits=np.array([0,1,0,1])
        marks=quantize(values,bits,1.,'literal')
        np.testing.assert_allclose(marks,[-.25,1.25,.75,1.25])
        np.testing.assert_array_equal(decode(abs(marks),1.,'literal'),bits)
        np.testing.assert_allclose(quantize(values,bits,1.,'zero_bit0'),[.75,.25,.75,1.25])

    def test_default_interpretation_matches_existing_pipeline(self):
        rng=np.random.default_rng(702);p=dict(PARAMS,n_bits=40)
        x=rng.normal(0,.1,44100);bits=rng.integers(0,2,40)
        y,_=embed_formula(x,bits,p,Interpretation())
        np.testing.assert_allclose(y,embed(x,bits,p),atol=1e-12)
        result=extract_formula(y,p,Interpretation())
        np.testing.assert_array_equal(result['bits'],extract_diagnostics(y,p)['bits'])
        np.testing.assert_array_equal(result['bits'],bits)

    def test_sum_step_and_matlab_inclusive_indices_are_explicit(self):
        rng=np.random.default_rng(703);p=dict(PARAMS,n_bits=40)
        x=rng.normal(0,.1,44100);bits=rng.integers(0,2,40)
        _,a=embed_formula(x,bits,p,Interpretation())
        _,b=embed_formula(x,bits,p,Interpretation(step='sum'))
        self.assertAlmostEqual(b['gamma']/a['gamma'],40.)
        band=indices(1102,500,2500,44100,Interpretation(mapping='N',endpoints='matlab'))
        self.assertEqual((band.start,band.stop),(11,62))


if __name__=='__main__':unittest.main()
