import csv
import tempfile
import unittest
from pathlib import Path
from experiments.summarize import summarize


class SummaryTests(unittest.TestCase):
    def test_statistics_and_duplicate_detection(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder)/"input.csv"
            rows = [dict(source="music.wav", source_type="wav", params="{}", attack="AWGN",
                         attack_params="{}", use_search="False", seed=seed, ber=value)
                    for seed, value in [(42, 0.1), (43, 0.3)]]
            with source.open("w", newline="", encoding="utf-8") as stream:
                writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
            result = summarize([source], Path(folder)/"out.csv")
            self.assertAlmostEqual(result[0]["ber_mean"], 0.2)
            self.assertAlmostEqual(result[0]["ber_std"], 0.141421356237)
            self.assertEqual(result[0]["trials"], 2)
            with self.assertRaisesRegex(ValueError, "duplicate"):
                summarize([source, source], Path(folder)/"out.csv")
