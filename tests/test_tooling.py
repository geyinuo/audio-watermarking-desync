import unittest
import numpy as np
from attacks import apply_attack
from metrics import ber, snr


class ToolingTests(unittest.TestCase):
    def test_ber(self):
        self.assertEqual(ber([0, 1], [0, 1]), 0)
        self.assertEqual(ber([0, 1], [1, 0]), 1)
        with self.assertRaises(ValueError):
            ber([0], [0, 1])

    def test_snr(self):
        self.assertAlmostEqual(snr([1, -1], [1.1, -1.1]), 20)
        self.assertEqual(snr([1], [1]), float("inf"))

    def test_am(self):
        x = np.array([0.2, -0.3])
        np.testing.assert_allclose(apply_attack(x, "AM", gain=1.2), x*1.2)
        np.testing.assert_array_equal(x, [0.2, -0.3])

    def test_awgn(self):
        x = np.ones(100000)
        a = apply_attack(x, "AWGN", seed=7, snr_db=20)
        np.testing.assert_array_equal(a, apply_attack(x, "AWGN", seed=7, snr_db=20))
        self.assertAlmostEqual(snr(x, a), 20, delta=0.1)

    def test_lpf(self):
        fs = 44100
        t = np.arange(fs)/fs
        low = np.sin(2*np.pi*1000*t)
        high = np.sin(2*np.pi*12000*t)
        y = apply_attack(low+high, "LPF", fs=fs)
        self.assertLess(np.mean((y[100:-100]-low[100:-100])**2), 0.001)

    def test_mp3_missing_dependency(self):
        with self.assertRaisesRegex(RuntimeError, "requires ffmpeg"):
            apply_attack([0.1, 0.2], "MP3", ffmpeg="missing-ffmpeg-tooling-test")

    def test_mp3_roundtrip(self):
        fs = 44100
        x = 0.2 * np.sin(2*np.pi*1000*np.arange(fs)/fs)
        for bitrate in (64, 128):
            with self.subTest(bitrate=bitrate):
                y = apply_attack(x, "MP3", fs=fs, bitrate=bitrate)
                self.assertEqual(y.dtype, np.float64)
                self.assertEqual(len(y), len(x))
                self.assertTrue(np.all(np.isfinite(y)))
                self.assertGreater(snr(x, y), 15)
                self.assertFalse(np.array_equal(x, y))

    def test_median_removes_impulse(self):
        x = np.zeros(101)
        x[50] = 1
        np.testing.assert_array_equal(apply_attack(x, "MF"), np.zeros(101))

    def test_resampling_roundtrip(self):
        fs = 44100
        t = np.arange(fs)/fs
        x = np.sin(2*np.pi*1000*t) + np.sin(2*np.pi*15000*t)
        y = apply_attack(x, "RS")
        self.assertEqual(len(y), len(x))
        low = np.sin(2*np.pi*1000*t)
        self.assertLess(np.mean((y[100:-100]-low[100:-100])**2), 0.001)

    def test_requantization(self):
        y = apply_attack([-2, -0.1, 0, 0.1, 2], "RQ")
        np.testing.assert_array_equal(y*128, np.rint(y*128))
        self.assertEqual(y[0], -1)
        self.assertEqual(y[-1], 127/128)

    def test_crop_deletes_contiguous_samples(self):
        x = np.arange(100, dtype=float)
        y = apply_attack(x, "CRP", fraction=0.1, position=0.5)
        np.testing.assert_array_equal(y, np.concatenate((x[:45], x[55:])))

    def test_scaling_changes_duration_and_pitch(self):
        fs = 44100
        x = np.sin(2*np.pi*1000*np.arange(fs)/fs)
        for factor in (0.8, 1.2):
            y = apply_attack(x, "SCALE_RESAMPLE", factor=factor)
            self.assertEqual(len(y), round(len(x)/factor))
            frequencies = np.fft.rfftfreq(len(y), 1/fs)
            peak = frequencies[np.argmax(np.abs(np.fft.rfft(y)))]
            self.assertAlmostEqual(peak, 1000*factor, delta=2)
        with self.assertRaises(ValueError):
            apply_attack(x, "SCALE_RESAMPLE", factor=0)

    def test_real_pitch_and_time_attacks(self):
        fs = 44100
        x = 0.2*np.sin(2*np.pi*1000*np.arange(fs)/fs)
        for factor in (0.8, 1.2):
            for attack in ("PSM", "TSM"):
                with self.subTest(attack=attack, factor=factor):
                    y = apply_attack(x, attack, factor=factor)
                    self.assertEqual(len(y), len(x) if attack == "PSM" else round(len(x)/factor))
                    segment = y[4096:-4096]
                    frequency = np.fft.rfftfreq(len(segment), 1/fs)
                    peak = frequency[np.argmax(np.abs(np.fft.rfft(segment)))]
                    self.assertAlmostEqual(peak, 1000*factor if attack == "PSM" else 1000, delta=5)
                    self.assertTrue(np.all(np.isfinite(y)))

    def test_validation(self):
        with self.assertRaises(TypeError):
            apply_attack([1], "AM", typo=1)
        with self.assertRaises(ValueError):
            apply_attack([], "AM")


if __name__ == "__main__":
    unittest.main()
