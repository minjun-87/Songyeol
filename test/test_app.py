import base64
import hashlib
import http.client
import io
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
import wave

import numpy as np

import app
import model_store
import speech


class EngineTests(unittest.TestCase):
    def test_text_and_tokenizer(self):
        self.assertEqual(speech.split_text("안녕하세요.\n오늘은 어떠세요?"), ["안녕하세요.", "오늘은 어떠세요?"])
        self.assertEqual(len(speech.split_text("하"*100)), 3)
        for text in (" ", "!!", "한"*241, "가. "*13):
            with self.assertRaises(ValueError):
                speech.split_text(text)
        self.assertFalse(np.array_equal(speech.tokens("아"), speech.tokens("이")))

    def test_reject_bad_sample(self):
        with tempfile.TemporaryDirectory() as d, patch.object(speech, "VOICES", Path(d)):
            for raw in (b"123",bytes(48000*4),bytes(48000*11)):
                with self.assertRaises(ValueError):
                    speech.analyze(raw, "목소리", self.fail)
            self.assertEqual(speech.profiles(), [])

    def test_invalid_id(self):
        for uid in ("../name", "f"*33, "a"*32+"\n", "/etc", None):
            with self.assertRaises(ValueError):
                speech.voice_path(uid)

    def test_wave(self):
        buf = speech.wav_bytes(np.sin(np.linspace(0, 300, 48000)))
        with wave.open(io.BytesIO(buf)) as wav:
            self.assertEqual(wav.getparams()[:4], (1, 2, 24000, 48000))

    def test_consent(self):
        job = app.Job()
        with patch.object(app, "ready", return_value=True), patch.object(app.traceback, "print_exc"), \
                patch.object(speech, "analyze") as analysis:
            job.run("register", {"name":"이름", "pcm":base64.b64encode(b"abc").decode()})
            analysis.assert_not_called()
            self.assertEqual(job.status["state"], "error")
            self.assertIn("권한", job.status["message"])

    def test_model_install(self):
        data = b"test model"
        manifest = {"file.onnx": (len(data), hashlib.sha256(data).hexdigest())}
        def download(name, path, size, update):
            path.write_bytes(data)
            update(size)
        with tempfile.TemporaryDirectory() as d, patch.multiple(model_store, FILES=manifest, MODELS=Path(d),
                                                                TOTAL=len(data)), \
             patch.object(model_store, "transfer", side_effect=download) as transfer:
            model_store.install(lambda *args: None)
            self.assertTrue(model_store.ready())
            model_store.install(lambda *args: None)
            transfer.assert_called_once()
            (Path(d) / "file.onnx").write_bytes(b"x"*len(data))
            model_store.install(lambda *args: None)
            self.assertEqual(transfer.call_count, 2)
            self.assertEqual((Path(d) / "file.onnx").read_bytes(), data)

    def test_loopback(self):
        with app.ThreadingHTTPServer(("127.0.0.1", 0), app.Handler) as srv:
            thread = threading.Thread(target=srv.serve_forever, daemon=True)
            thread.start()
            def get(path, headers, status):
                conn = http.client.HTTPConnection(*srv.server_address)
                conn.request("GET", path, headers=headers)
                response = conn.getresponse()
                self.assertEqual(response.status, status)
                result = response.read()
                conn.close()
                return result
            try:
                self.assertIn(app.KEY.encode(), get("/", {}, 200))
                for path in app.ASSETS:
                    self.assertTrue(get(path, {}, 200))
                get("/api/status", {}, 403)
                get("/", {"Host": "other.invalid"}, 403)
                get("/api/status", {"Origin": "https://other.invalid", "X-Local-Key": app.KEY}, 403)
                result = get("/api/status", {"X-Local-Key": app.KEY}, 200)
                self.assertIn("state", json.loads(result))
            finally:
                srv.shutdown()
                thread.join()


if __name__ == "__main__":
    unittest.main()
