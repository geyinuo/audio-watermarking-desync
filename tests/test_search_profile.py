import unittest
import numpy as np
from scipy.fft import dct
from core.common import frame_audio
from core.search import scaling_residuals,estimate_scaling_factor
from config import PARAMS


class SearchProfileTests(unittest.TestCase):
    def test_profile_reproduces_selection_and_zero_energy_rejected(self):
        frames,n=frame_audio(np.random.default_rng(5).normal(size=44100),30)
        spectrum=dct(frames,type=2,norm="ortho",axis=1)
        profile=scaling_residuals(spectrum,n,PARAMS)
        self.assertEqual(len(profile),51)
        self.assertEqual(estimate_scaling_factor(spectrum,n,PARAMS),min(profile,key=lambda r:r["residual"])["factor"])
        with self.assertRaises(ValueError):scaling_residuals(np.zeros_like(spectrum),n,PARAMS)

    def test_grid_stays_inside_interval_and_includes_exact_endpoints(self):
        spectrum = np.ones((1, 1470))
        grid = scaling_residuals(spectrum, 1470, PARAMS)
        self.assertEqual([grid[i]["factor"] for i in (0, 25, 50)], [0.5, 1.0, 1.5])
        uneven = scaling_residuals(spectrum, 1470, dict(PARAMS, search_step=0.06))
        self.assertEqual(len(uneven), 17)
        self.assertEqual(uneven[-1]["factor"], 1.46)
