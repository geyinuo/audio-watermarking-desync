import tempfile
import unittest
from pathlib import Path
import numpy as np
from scipy.io import wavfile
from experiments.prepare_audio import prepare


class AudioPreparationTests(unittest.TestCase):
    def test_resample_excerpt_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            source, target = Path(directory)/"source.wav", Path(directory)/"output.wav"
            t = np.arange(48000)/48000
            tone = 0.2*np.sin(2*np.pi*1000*t)
            wavfile.write(source, 48000, np.column_stack((tone,tone)).astype(np.float32))
            details = prepare(source, target, start=0.2, seconds=0.5)
            fs, audio = wavfile.read(target)
            self.assertEqual((fs, len(audio), audio.ndim), (44100, 22050, 1))
            self.assertEqual(audio.dtype, np.int16)
            peak = np.fft.rfftfreq(len(audio), 1/fs)[np.argmax(abs(np.fft.rfft(audio)))]
            self.assertAlmostEqual(peak, 1000, delta=2)
            self.assertEqual(details["original_channels"], 2)
            with self.assertRaises(FileExistsError):
                prepare(source, target)
            with self.assertRaises(ValueError):
                prepare(source, Path(directory)/"too_long.wav", seconds=2)
