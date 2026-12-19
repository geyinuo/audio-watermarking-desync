import io
import json
import unittest

import numpy as np
import soundfile as sf

from webapp.__main__ import create_app, Results
from webapp.processing import METHOD, FS
from webapp.sample import melody


class WebTests(unittest.TestCase):
    def setUp(self):
        self.client = create_app().test_client()
        stream = io.BytesIO()
        sf.write(stream, melody(), FS, format="WAV", subtype="PCM_16")
        self.wav = stream.getvalue()

    def post(self, options, audio=None, origin="http://localhost:5173"):
        response = self.client.post("/process", data={
            "audio": (io.BytesIO(self.wav if audio is None else audio), "../../user.wav"),
            "method_id": METHOD, "parameters": json.dumps(options)
        }, headers={"Origin": origin})
        self.addCleanup(response.close)
        self.addCleanup(response.request.environ["wsgi.input"].close)
        return response

    def files(self, response):
        self.assertEqual(response.status_code, 200, response.json)
        return {a["filename"]: a["url"] for a in response.json["artifacts"]}

    def test_download_reupload_without_reference(self):
        text = "00110110" * 15
        response = self.post(dict(watermark=text))
        self.assertEqual(response.headers["Access-Control-Allow-Origin"], "http://localhost:5173")
        files = self.files(response)
        report = self.client.get(files["report.json"]).json
        self.assertEqual(report["ber"], 0)
        self.assertTrue(self.client.get(files["bits.png"]).data.startswith(b"\x89PNG"))
        part = self.client.get(files["watermarked.wav"], headers={"Range":"bytes=0-3"})
        self.assertEqual((part.status_code, part.data), (206, b"RIFF"))
        data = self.client.get(files["watermarked.wav"]).data
        r = self.files(self.post(dict(mode="extract", bit_count=len(text)), data))
        report = self.client.get(r["report.json"]).json
        self.assertIsNone(report["ber"])
        self.assertEqual(report["extracted"], text)
        wrong = self.files(self.post(dict(mode="extract", watermark="1"*len(text)), data))
        self.assertEqual(self.client.get(wrong["report.json"]).json["errors"], text.count("0"))

    def test_attack_report_matches_downloaded_audio(self):
        files = self.files(self.post(dict(attack="noise", scramble=False)))
        report = self.client.get(files["report.json"]).json
        self.assertEqual(report["clean_ber"], 0)
        data = self.client.get(files["processed.wav"]).data
        r = self.files(self.post(dict(mode="extract", scramble=False), data))
        self.assertEqual(self.client.get(r["report.json"]).json["extracted"], report["extracted"])

    def test_paired_comparison(self):
        from webapp.processing import decode
        from experiments.temporal_decoder import temporal_variants
        from core.extract import extract_diagnostics
        from core.crypto import decrypt
        from config import PARAMS

        for name in ("noise", "tempo", "pitch", "crop", "cascade", "none"):
            with self.subTest(name=name):
                files = self.files(self.post(dict(attack=name)))
                report = self.client.get(files["report.json"]).json
                if name == "crop":
                    result = report["comparison"]
                    self.assertGreater(result["erased"], 0)
                    self.assertEqual(result["extracted"].count("?"), result["erased"])
                    self.assertEqual(len(result["extracted"]), report["n_bits"])
                    continue
                if name == "none":
                    self.assertNotIn("comparison", report)
                    continue
                x = decode(io.BytesIO(self.client.get(files["processed.wav"]).data))
                params = dict(PARAMS, n_bits=report["n_bits"])
                if name == "noise":
                    alt = extract_diagnostics(x, dict(params, noise_compensation=True))
                else:
                    params["noise_compensation"] = name == "cascade"
                    alt = temporal_variants(x, params)["balanced"]
                result = report["comparison"]
                self.assertEqual(result["extracted"], "".join(map(str, decrypt(alt["bits"]))))
                count = sum(a != b for a, b in zip(result["extracted"], report["reference"]))
                self.assertEqual(result["errors_saved"], report["errors"] - count)
                self.assertEqual(result["ber"], count / report["n_bits"])

    def test_custom_watermark_can_be_intentionally_unbalanced(self):
        files = self.files(self.post(dict(attack="tempo", watermark="0" * 180, scramble=False)))
        report = self.client.get(files["report.json"]).json
        self.assertEqual(report["comparison"]["method"], "相邻帧与定位校正")
        self.assertEqual(report["reference"], "0" * 180)

    def test_invalid_requests(self):
        for args in [dict(strength=0), dict(bit_count=True), dict(watermark="hello"),
                     dict(mode="extract", attack="tempo"), dict(unknown=1), []]:
            self.assertEqual(self.post(args).status_code, 422)
        self.assertEqual(self.post({}, b"not sound").status_code, 422)
        self.assertEqual(self.client.post("/process").status_code, 400)
        self.assertEqual(self.post({}, origin="https://example.org").status_code, 403)
        self.assertEqual(self.client.get("/files/missing/report.json").status_code, 404)

    def test_eviction(self):
        store = Results(limit=5)
        first = store.put({"x": ("audio", "x", b"abc")})
        second = store.put({"x": ("audio", "x", b"xyz")})
        self.assertIsNone(store.get(first, "x"))
        self.assertEqual(store.get(second, "x")[2], b"xyz")
        store.remove(second)
        self.assertIsNone(store.get(second, "x"))
