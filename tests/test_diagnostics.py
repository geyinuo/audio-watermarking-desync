import tempfile
import unittest
from pathlib import Path
import numpy as np
from experiments.evaluate_diagnostics import evaluate


class DiagnosticTests(unittest.TestCase):
    def test_exported_features_and_missing_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            base=Path(directory)
            source=base/"features.npz"
            np.savez(source,reference_features=[1.,2.,3.],fixed_features=[3.,2.,1.],
                     searched_features=[2.,4.,6.],true_factor=0.8,estimated_factor=0.82)
            result=evaluate(source,base/"result.json")
            self.assertAlmostEqual(result["fixed_correlation"],-1)
            self.assertAlmostEqual(result["searched_correlation"],1)
            self.assertAlmostEqual(result["scaling_absolute_error"],0.02)
            with self.assertRaises(FileExistsError):
                evaluate(source,base/"result.json")
            np.savez(base/"missing.npz",reference_features=[1,2])
            with self.assertRaisesRegex(ValueError,"missing fields"):
                evaluate(base/"missing.npz",base/"bad.json")
