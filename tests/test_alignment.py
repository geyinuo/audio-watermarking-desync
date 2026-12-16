import unittest

import numpy as np

from experiments.compare_alignment import align_frames


class AlignmentTests(unittest.TestCase):
    def test_unchanged_duration_excludes_unmarked_tail(self):
        for rate in (30, 40):
            audio = np.arange(441000)
            aligned = align_frames(audio, 10 * rate, 44100, rate)
            np.testing.assert_array_equal(aligned, audio[:441000 // (10 * rate) * (10 * rate)])

    def test_projected_starts_do_not_accumulate_rounding_error(self):
        for rate in (30, 40):
            for ratio in (0.8, 0.9, 1.1, 1.2):
                audio = np.arange(round(441000 / ratio))
                n = 10 * rate
                actual = align_frames(audio, n, 44100, rate).reshape(n, -1)
                target = np.arange(n) * (441000 // n) * len(audio) / 441000
                np.testing.assert_allclose(actual[:, 0], target, atol=0.5, rtol=0)
                self.assertTrue(np.all(np.diff(actual, axis=1) == 1))

    def test_too_short(self):
        with self.assertRaises(ValueError):
            align_frames(np.arange(10), 300, 44100, 30)
