import tempfile
import unittest
from pathlib import Path

from experiments.strength_quality import collect, trials


class StrengthQualityTests(unittest.TestCase):
    def test_pairs_deduplicated_and_checked(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "input.csv"
            header = "source,bps,seed,mode,k,snr_db\n"
            base = "x.wav,30,42,baseline,0.23,30\n"
            change = "x.wav,30,42,snr_target,0.4,25\n"
            path.write_text(header + base)
            with self.assertRaises(ValueError):
                trials(path)
            path.write_text(header + base * 8 + change * 8)
            self.assertEqual(len(trials(path)), 2)
            path.write_text(header + base + change + change.replace("0.4", "0.5"))
            with self.assertRaises(ValueError):
                trials(path)

    def test_scores_use_case_ids_and_reject_duplicates(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            log = out / "matlab.log"
            rows = [dict(source="x.wav"), dict(source="x.wav")]
            text = ("SELF_0\nObjective Difference Grade: 0.214\n"
                    "TEST_1\nObjective Difference Grade: -1.2\n"
                    "TEST_0\nObjective Difference Grade: -0.3\n")
            log.write_text(text + text)
            with self.assertRaises(ValueError):
                collect(rows, out)
            log.write_text(text)
            collect(rows, out)
            self.assertEqual([row["odg"] for row in rows], [-0.3, -1.2])
            self.assertEqual(rows[1]["self_odg"], 0.214)
