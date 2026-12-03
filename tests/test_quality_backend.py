import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
import numpy as np
from experiments.evaluate_quality import evaluate
from experiments.prepare_peaq import prepare


class QualityBackendTests(unittest.TestCase):
    def test_compatibility_copy_preserves_original(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);source=root/"original";source.mkdir()
            (source/"PQevalAudio.m").write_text("function PQevalAudio; PQThing(); end")
            (source/"PQthing.m").write_text("function PQthing; end")
            original=(source/"PQevalAudio.m").read_bytes()
            changes=prepare(source,root/"adapted")
            self.assertTrue(changes)
            self.assertEqual(original,(source/"PQevalAudio.m").read_bytes())
            self.assertIn("PQthing()",(root/"adapted/PQevalAudio.m").read_text())
            with self.assertRaises(FileExistsError):
                prepare(source,root/"adapted")

    def test_log_parsing_and_failures(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);tool=root/"tool";tool.mkdir()
            (tool/"PQevalAudio.m").write_text("% fixture, not a real backend")
            arrays=root/"input.npz"
            np.savez(arrays,host=np.ones(4410)*0.1,watermarked=np.ones(4410)*0.09,fs=44100)
            def successful(command,stdout,**kwargs):
                stdout.write("Objective Difference Grade: 0.214\nObjective Difference Grade: -0.268\n")
                return SimpleNamespace(returncode=0)
            with patch("experiments.evaluate_quality.subprocess.run",side_effect=successful):
                result=evaluate(arrays,tool,"matlab",root/"success")
                self.assertEqual(result["scores"]["watermarked"],-0.268)
            def incomplete(command,stdout,**kwargs):
                stdout.write("Objective Difference Grade: 0.214\n")
                return SimpleNamespace(returncode=0)
            with patch("experiments.evaluate_quality.subprocess.run",side_effect=incomplete):
                with self.assertRaisesRegex(RuntimeError,"missing or ambiguous"):
                    evaluate(arrays,tool,"matlab",root/"incomplete")
            np.savez(root/"wrong.npz",host=[0.1,0.2],watermarked=[0.1,0.2],fs=22050)
            with self.assertRaisesRegex(ValueError,"44100"):
                evaluate(root/"wrong.npz",tool,"matlab",root/"bad_rate")
