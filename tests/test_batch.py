import tempfile
import unittest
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
