import unittest
import numpy as np
from attacks import apply_attack


class DesyncAttackTests(unittest.TestCase):
    def test_one_deletion_per_full_block(self):
        x=np.arange(1050,dtype=float)
        y=apply_attack(x,"JIT",interval=100,seed=42)
        self.assertEqual(len(y),1040)
        removed=np.setdiff1d(x,y).astype(int)
        np.testing.assert_array_equal(removed//100,np.arange(10))
        np.testing.assert_array_equal(y,apply_attack(x,"JIT",interval=100,seed=42))
        np.testing.assert_array_equal(y[-50:],x[-50:])
        with self.assertRaises(ValueError):
            apply_attack(x,"JIT",interval=1)

    def test_random_contiguous_crop(self):
        x=np.arange(1000,dtype=float)
        y=apply_attack(x,"CRP",fraction=0.1,random_position=True,seed=42)
        removed=np.setdiff1d(x,y)
        self.assertEqual(len(y),900)
        np.testing.assert_array_equal(np.diff(removed),np.ones(99))
        np.testing.assert_array_equal(y,apply_attack(x,"CRP",fraction=0.1,random_position=True,seed=42))
