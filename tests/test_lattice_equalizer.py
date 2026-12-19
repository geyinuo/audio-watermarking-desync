import unittest
import numpy as np
from core.lattice_equalizer import sequence_fit


class LatticeEqualizerTests(unittest.TestCase):
    def test_joint_sequence_recovers_energy_mixing_channel(self):
        rng=np.random.default_rng(614)
        q=rng.integers(0,12,150)*.5+.25
        c=.2
        y=q*q
        y[1:-1]=(1-2*c)*q[1:-1]**2+c*(q[:-2]**2+q[2:]**2)
        y[0]=(1-c)*q[0]**2+c*q[1]**2
        y[-1]=(1-c)*q[-1]**2+c*q[-2]**2
        result=sequence_fit(np.sqrt(y),c)
        np.testing.assert_allclose(result['marks'],q)
        self.assertLess(result['losses'].max(),1e-20)

    def test_zero_coupling_is_nearest_lattice_decoding(self):
        y=np.array([.2,.81,1.3,1.7,2.34])
        result=sequence_fit(y,0.)
        np.testing.assert_array_equal(result['marks'],[.25,.75,1.25,1.75,2.25])


if __name__=='__main__':
    unittest.main()
