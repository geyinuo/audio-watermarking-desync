import unittest
from metrics import correlation, scaling_error


class PaperMetricTests(unittest.TestCase):
    def test_linear_and_inverse_relationships(self):
        self.assertAlmostEqual(correlation([1,2,4], [5,7,11]), 1)
        self.assertAlmostEqual(correlation([1,2,4], [7,5,1]), -1)
        self.assertAlmostEqual(correlation([-1,0,1], [1,-2,1]), 0)

    def test_undefined_inputs(self):
        for a,b in [([1],[2]), ([1,1],[2,3]), ([1,2],[3]), ([1,float("nan")],[2,3])]:
            with self.assertRaises(ValueError):
                correlation(a,b)

    def test_scaling_error(self):
        self.assertAlmostEqual(scaling_error(0.8,0.82), 0.02)
        self.assertEqual(scaling_error(1,1), 0)
        for value in [0,-1,float("nan")]:
            with self.assertRaises(ValueError):
                scaling_error(value,1)
