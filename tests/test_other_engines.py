from http.server import BaseHTTPRequestHandler, HTTPServer
from io import BytesIO
import threading
from unittest import TestCase
from urllib.parse import parse_qs, urlsplit

import numpy as np
import soundfile as sf

from examples.other_engines import adapter


class EngineTests(TestCase):
    def test_local_adapters(self):
        wav = BytesIO()
        sf.write(wav, .1*np.sin(np.arange(48000)*.05), 24000, format="WAV")
        query = b'{"accent_phrases":[]}'
        calls = []
        line = "やったね！ &+"

        class Engine(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                url = urlsplit(self.path)
                data = self.rfile.read(int(self.headers.get("Content-Length", 0)))
                calls.append((url.path, parse_qs(url.query), data))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(query if url.path == "/audio_query" else wav.getvalue())

        with HTTPServer(("127.0.0.1", 0), Engine) as server:
            worker = threading.Thread(target=server.serve_forever, args=(.02,), daemon=True)
            worker.start()
            try:
                for name in ("voicevox", "style-bert-vits2"):
                    speak = adapter(name, server.server_port, 7, 2)
                    audio = speak(line, request="右耳に来て")
                    y, sr = sf.read(BytesIO(audio))
                    self.assertEqual((sr, y.shape[1]), (48000, 2))
                    self.assertGreater(y[-24000:, 1].std(), y[-24000:, 0].std())
                self.assertEqual(calls, [
                    ("/audio_query", dict(text=[line], speaker=["7"]), b""),
                    ("/synthesis", dict(speaker=["7"]), query),
                    ("/voice", dict(text=[line], model_id=["2"], speaker_id=["7"]), b"")])
                for name, rate in (("voicevox", 24000), ("style-bert-vits2", 44100)):
                    wav = BytesIO()
                    sf.write(wav, .1*np.sin(np.arange(rate)*.05), rate, format="WAV")
                    audio = adapter(name, server.server_port, 7, 2)(line, request="左耳に来て")
                    y, sr = sf.read(BytesIO(audio))
                    self.assertEqual((sr, y.shape), (48000, (48000, 2)))
                    self.assertGreater(y[-24000:, 0].std(), y[-24000:, 1].std())
                wav = BytesIO(b"not a WAV")
                with self.assertRaises((ValueError, RuntimeError)):
                    speak(line)
            finally:
                server.shutdown()
                worker.join()
