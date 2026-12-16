import tempfile
import unittest
from types import SimpleNamespace
from experiments.run_experiments import attack_cases
from pathlib import Path
from experiments.batch import build_jobs


class BatchTests(unittest.TestCase):
    def test_matrix_and_input_validation(self):
        with tempfile.TemporaryDirectory() as folder:
            base = Path(folder)
            (base/"music.wav").touch()
            plan = dict(sources=["music.wav"], strengths=[0.13, 0.23], bps=[30], seeds=[42, 43])
            jobs = build_jobs(plan, base, base/"output")
            self.assertEqual(len(jobs), 4)
            self.assertEqual(len({j["output"] for j in jobs}), 4)
            plan["seeds"] = [42, 42]
            with self.assertRaisesRegex(ValueError, "duplicate"):
                build_jobs(plan, base, base/"output")
            plan["sources"] = ["missing.wav"]
            with self.assertRaisesRegex(ValueError, "missing WAV"):
                build_jobs(plan, base, base/"output")

    def test_table2_includes_both_noise_settings_and_no_duplicates(self):
        args = SimpleNamespace(table2=True, table3=False, seed=42, extended=False,
                               desync=False, scaling=False, mp3=False)
        cases = attack_cases(args, {"fs": 44100})
        self.assertEqual(len(cases), 12)
        self.assertEqual(sorted(p["snr_db"] for name, p in cases if name == "AWGN"), [15, 20, 25])
        self.assertEqual(sorted(p["bitrate"] for name, p in cases if name == "MP3"), [64, 128])
        args.extended = args.mp3 = True
        combined = attack_cases(args, {"fs": 44100})
        self.assertEqual([(n, p) for n, p in combined if n != "CRP"], cases)
