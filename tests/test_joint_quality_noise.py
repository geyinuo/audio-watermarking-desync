import unittest
import numpy as np
from scipy.fft import dct
from config import PARAMS
from experiments.paper_formula import Interpretation,features,quantize,extract_formula
from experiments.joint_quality_noise import weighted_embed,local_embed


class JointQualityTests(unittest.TestCase):
    def test_weighted_norm_constraint_tail_and_clean_decode(self):
        rng=np.random.default_rng(723);host=rng.normal(0,.05,44113);bits=rng.integers(0,2,40)
        p=dict(PARAMS,n_bits=40);choice=Interpretation(mapping='N',endpoints='matlab')
        before=host.copy();marked,_=weighted_embed(host,bits,p,choice);width=len(host)//40
        np.testing.assert_array_equal(host,before)
        np.testing.assert_array_equal(marked[40*width:],host[40*width:])
        norms,gamma,mid=features(dct(host[:40*width].reshape(40,width),norm='ortho',axis=1),p,choice)
        actual,_,_=features(dct(marked[:40*width].reshape(40,width),norm='ortho',axis=1),p,choice)
        np.testing.assert_allclose(actual,quantize(norms,bits,gamma,'nearest'),rtol=1e-9)
        np.testing.assert_array_equal(extract_formula(marked,p,choice)['bits'],bits)

    def test_local_embedding_preserves_payload_and_tail(self):
        rng=np.random.default_rng(724);host=rng.normal(0,.05,44113);bits=rng.integers(0,2,40)
        p=dict(PARAMS,n_bits=40);choice=Interpretation(mapping='N',endpoints='matlab')
        marked,_=local_embed(host,bits,p,choice,20);width=len(host)//40
        np.testing.assert_array_equal(marked[40*width:],host[40*width:])
        for a,b in ((0,20),(20,40)):
            out=extract_formula(marked[a*width:b*width],dict(p,n_bits=b-a),choice)
            np.testing.assert_array_equal(out['bits'],bits[a:b])
