import unittest

import numpy as np

from config import PARAMS
from experiments.diagnose_noise_blocks import controls


class NoiseControlTests(unittest.TestCase):
    def test_paired_controls_preserve_noise_and_step(self):
        rng = np.random.default_rng(7)
        host = rng.normal(size=(3, 10 * PARAMS["fs"])) * np.array([[0.03], [0.09], [0.12]])
        rows = list(controls(host.ravel(), 30, 42))
        self.assertEqual(len(rows), 12)
        for start in (0, 10, 20):
            group = {r["scope"]: r for r in rows if r["start_s"] == start}
            base = group["global"]
            self.assertEqual(base["step"], group["local_noise"]["step"])
            self.assertEqual(base["noise_rms"], group["local_step"]["noise_rms"])
            self.assertNotIn("auto_residual", group["local_both"])
        full = [r for r in rows if r["scope"] == "global"]
        self.assertLessEqual(sum(r["auto_residual"] for r in full),
                             sum(r["fixed_residual"] for r in full) + 1e-10)
