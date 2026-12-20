import http.client
from http.server import BaseHTTPRequestHandler, HTTPServer
from io import BytesIO
import json
import threading
import unittest

import soundfile as sf
import numpy as np

from sasayaki.server import Server


class Backend(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'{"data":[]}')

    def do_POST(self):
        self.server.payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.send_response(self.server.status)
        self.end_headers()
        self.wfile.write(self.server.audio)


class ProxyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.backend = HTTPServer(("127.0.0.1", 0), Backend)
        cls.proxy = Server(f"http://localhost:{cls.backend.server_port}/v1", 0)
        for server in (cls.backend, cls.proxy):
            threading.Thread(target=server.serve_forever, daemon=True).start()
            cls.addClassCleanup(server.server_close)
            cls.addClassCleanup(server.shutdown)

    def setUp(self):
        buf = BytesIO()
        sf.write(buf, np.random.default_rng(2).normal(0, .04, 24000), 24000, format="WAV")
        self.backend.audio = buf.getvalue()
        self.backend.status = 200
        self.backend.payload = None
        self.proxy.sessions.clear()

    def call(self, data=None, path="/v1/audio/speech", **headers):
        con = http.client.HTTPConnection("127.0.0.1", self.proxy.server_port, timeout=5)
        try:
            headers["Content-Type"] = "application/json"
            con.request("GET" if data is None else "POST", path,
                        None if data is None else json.dumps(data), headers)
            response = con.getresponse()
            return response.status, response.headers, response.read()
        finally:
            con.close()

    def test_url_only(self):
        self.assertEqual(self.call(path="/health")[0], 200)
        self.assertEqual(json.loads(self.call(path="/v1/models")[2]), {"data": []})
        req = dict(input="内緒だよ。", model="test", voice="voice", speed=1, instructions="soft")
        status, headers, data = self.call(req)
        self.assertEqual(status, 200)
        self.assertEqual(self.backend.payload, dict(req, response_format="wav"))
        self.assertIn("sasayaki;dur=", headers["Server-Timing"])
        info = sf.info(BytesIO(data))
        self.assertEqual((info.channels, info.samplerate, info.subtype), (2, 48000, "PCM_24"))
        self.assertEqual(self.proxy.sessions["default"].last_gesture, "secret")

    def test_acting(self):
        self.assertFalse(self.proxy.acting)
        self.call(dict(input="内緒だよ。"))
        self.assertNotIn("instructions", self.backend.payload)
        self.addCleanup(setattr, self.proxy, "acting", False)
        self.proxy.acting = True
        self.call(dict(input="内緒だよ。", sasayaki_request="聞き手の発言"))
        self.assertIn("優しく", self.backend.payload["instructions"])
        self.assertNotIn("聞き手の発言", str(self.backend.payload))
        self.call(dict(input="内緒だよ。", instructions="既存の指示"))
        self.assertEqual(self.backend.payload["instructions"], "既存の指示")
        self.call(dict(input="いつもの話だよ。"))
        self.assertNotIn("instructions", self.backend.payload)

    def test_sessions(self):
        for key, query, side in [("a","左耳に来て",0), ("b","右耳に来て",1), ("a","続きは",0)]:
            status, _, data = self.call(dict(input="うん", sasayaki_request=query),
                                        **{"X-Sasayaki-Session":key})
            self.assertEqual(status, 200)
            self.assertNotIn("sasayaki_request", self.backend.payload)
            x, _ = sf.read(BytesIO(data))
            self.assertGreater(abs(x[-4000:,side]).mean(), abs(x[-4000:,1-side]).mean()*4)

    def test_rejected(self):
        for payload in ([], {}, dict(input=" ", stream=True), dict(input="test", stream=True),
                        dict(input="test", response_format="mp3")):
            self.assertEqual(self.call(payload)[0], 400)
        self.assertEqual(self.call({"input":"test"}, Origin="https://example.org")[0],403)
        self.assertEqual(self.call(path="/admin")[0],404)
        self.assertIsNone(self.backend.payload)
        for url in ("http://example.org", "http://localhost:18086", "http://localhost:8000/test"):
            with self.assertRaises(ValueError):
                Server(url)

    def test_bad_audio(self):
        self.backend.audio = b"error"
        self.assertEqual(self.call({"input":"test"})[0],502)
        self.backend.status = 422
        self.assertEqual(self.call({"input":"test"})[0],422)
