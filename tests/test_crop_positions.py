import unittest
import numpy as np
from experiments.crop_positions import cuts
from experiments.crop_warning import pcm16, random_cuts


class CropPositionTests(unittest.TestCase):
    def test_equal_deletion_and_order(self):
        audio = np.arange(10013, dtype=float)
        for generator, count in ((cuts, 5), (random_cuts, 2)):
            rows = dict(generator(audio, 811))
            self.assertEqual(len(rows), count)
            for name, received in rows.items():
                self.assertEqual(len(received), len(audio)-round(.1*len(audio)))
                self.assertTrue(np.all(np.diff(received)>0))
                self.assertEqual(np.count_nonzero(np.diff(received)>1),
                                 2 if name=='double' else int(name not in ('start','end')))

    def test_pcm16_clip(self):
        np.testing.assert_array_equal(pcm16(np.array([-2., -.5, .5, 2.])),
                                      [-1., -.5, .5, 32767/32768])
