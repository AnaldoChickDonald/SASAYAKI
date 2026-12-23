import argparse
from contextlib import redirect_stderr
import http.client
from http.server import BaseHTTPRequestHandler, HTTPServer
from io import BytesIO, StringIO
import json
import threading
import unittest

import soundfile as sf
import numpy as np

from sasayaki.mode import add_mode_options, current_mode, settings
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
        cls.proxy = Server(f"http://localhost:{cls.backend.server_port}/v1", 0, secret_side="left")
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

    def test_deferred_playback(self):
        h = {"X-Sasayaki-Session": "voice", "X-Sasayaki-Playback": "deferred"}
        ctrl = {"X-Sasayaki-Session": "voice", "X-Sasayaki-Control": "playback"}
        def begin():
            code, headers, _ = self.call(dict(input="内緒だよ。"), **h)
            self.assertEqual(code, 200)
            return headers["X-Sasayaki-Playback-ID"]
        def ack(token, **state):
            return self.call(dict(id=token, **state), "/playback", **ctrl)[0]
        self.assertEqual(self.call({}, "/playback")[0], 403)
        first, second = begin(), begin()
        self.assertNotIn("voice", self.proxy.sessions)
        self.assertEqual(ack(first, finished=True), 409)
        self.assertEqual(ack(second, played_frames=-1), 400)
        self.assertEqual(ack(second, played_frames=12000), 200)
        self.assertEqual(ack(second, finished=True), 409)
        base = self.proxy.sessions["voice"]
        self.assertEqual(base.position, "front")
        self.assertTrue(-90 < base._resume_pose[0] < 0)
        third = begin()
        self.assertEqual(ack(third, finished=True), 200)
        done = self.proxy.sessions["voice"]
        self.assertEqual(done.position, "left-ear")
        self.assertAlmostEqual(done.last_path["points"][0][0], base._resume_pose[0])
        self.assertEqual(ack(begin(), played_frames=0), 200)
        self.assertEqual(self.proxy.sessions["voice"].position, "left-ear")

    def test_standard_tracks_user_tags_without_touching_the_payload(self):
        for text, style, ear in [
            ("[whispering]おはよう。", "眠そうに", "left-ear"),
            ("おはよう。", "whisper", "left-ear"),
            ("[whispering]ちゅっ。", "少し照れて", "front"),
            ("[whispering]おはよう。[kiss]", None, "front"),
            ("おはよう。", "whispered kiss", "front"),
        ]:
            self.proxy.sessions.clear()
            data = dict(input=text, voice="sample", response_format="wav")
            if style:
                data["instructions"] = style
            code, _, wav = self.call(data)
            self.assertEqual(code, 200)
            self.assertEqual(self.backend.payload, data)
            self.assertEqual(self.proxy.sessions["default"].position, ear)
            self.assertEqual(sf.info(BytesIO(wav)).channels, 2)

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

    def test_context_stays_local_and_is_scoped_to_session(self):
        for mode in ("Standard", "Emotion"):
            settings(self.proxy.server_port, mode=mode)
            self.addCleanup(settings, self.proxy.server_port, mode="Standard")
            session = {"X-Sasayaki-Session": mode}
            req = dict(input="うん、聞いてるよ。", sasayaki_listener="今日は疲れちゃって……",
                       sasayaki_turn="line-1")
            self.assertEqual(self.call(req, **session)[0], 200)
            self.assertNotIn("sasayaki_turn", self.backend.payload)
            self.assertNotIn("sasayaki_listener", self.backend.payload)
            req.update(input="そっか、話してくれてありがとう。", sasayaki_listener="それでね、帰ったら寝ちゃった。",
                       sasayaki_turn="line-2")
            self.assertEqual(self.call(req)[0], 200)
            self.assertFalse(self.proxy.sessions["default"].last_gesture)
            self.assertEqual(self.call(req, **session)[0], 200)
            self.assertEqual(self.proxy.sessions[mode].last_path["kind"], "follow")
            self.assertNotIn("それでね", str(self.backend.payload))
            self.assertEqual(self.call(dict(req, sasayaki_listener=3))[0], 400)
            self.assertEqual(self.call(dict(req, sasayaki_turn=["bad"]))[0], 400)

    def test_cleanup_control_and_timing(self):
        port = self.proxy.server_port
        self.addCleanup(settings, port, cleanup="normal")
        self.assertEqual(settings(port, cleanup="strong")["cleanup"], "strong")
        self.assertEqual(self.call(dict(input="テストです。"))[0], 200)
        self.assertNotIn("cleanup", self.backend.payload)
        self.assertEqual(set(settings(port)["timing_ms"]), {"tts","sasayaki"})

    def test_live_modes(self):
        port = self.proxy.server_port
        self.addCleanup(setattr, self.proxy, "acting", False)
        self.assertEqual(current_mode(port), "Standard")
        headers = {"X-Sasayaki-Session": "conversation"}
        req = dict(input="内緒だよ。")
        self.assertEqual(self.call(req, **headers)[0], 200)
        self.assertNotIn("instructions", self.backend.payload)
        scene = self.proxy.sessions["conversation"]
        self.assertEqual(scene.position, "left-ear")
        self.backend.payload = None
        self.assertEqual(current_mode(port, "エモーション"), "Emotion")
        self.assertEqual(current_mode(port), "Emotion")
        self.assertIsNone(self.backend.payload)
        self.assertEqual(self.call(req, **headers)[0], 200)
        self.assertIn("優しく", self.backend.payload["instructions"])
        self.assertIs(self.proxy.sessions["conversation"], scene)
        self.assertEqual(scene.position, "left-ear")
        self.assertEqual(current_mode(port, "standard"), "Standard")
        self.assertEqual(self.call(req, **headers)[0], 200)
        self.assertNotIn("instructions", self.backend.payload)

    def test_trial_character(self):
        port = self.proxy.server_port
        self.addCleanup(settings, port, "Standard", "normal", "Natural")
        self.assertEqual(settings(port, "Emotion", character="cheerful")["character"], "Cheerful")
        headers = {"X-Sasayaki-Preview": "chain", "X-Sasayaki-Session": "default"}
        self.call(dict(input="嬉しい！"), **headers)
        trial = self.proxy.previews["default"]
        self.assertEqual(trial.last_gesture, "lean_in")
        self.assertNotIn("character", self.backend.payload)
        self.call(dict(input="うん。"), **headers)
        self.assertEqual(self.proxy.last_delivery, "carry")
        self.assertFalse(self.proxy.sessions)
        self.call(dict(input="うん。", sasayaki_request="左耳に来て"), **headers)
        self.assertEqual(trial.position, "left-ear")
        self.assertNotIn("sasayaki_request", self.backend.payload)
        self.call(dict(input="うん。"))
        self.assertEqual(self.proxy.sessions["default"].position, "front")
        self.assertEqual(self.proxy.last_delivery, "neutral")
        self.assertEqual(self.call(dict(input="うん。"), **{"X-Sasayaki-Preview": "bad"})[0], 400)

    def test_motion_control(self):
        port = self.proxy.server_port
        self.addCleanup(setattr, self.proxy, "motion", "normal")
        self.addCleanup(setattr, self.proxy, "acting", False)
        self.assertEqual(settings(port)["motion"], "normal")
        for name, expected in [("積極的", "active"), ("オフ", "off"), ("控えめ", "subtle")]:
            status = settings(port, "Emotion", name)
            self.assertEqual((status["motion"], status["mode"]), (expected, "Emotion"))
        self.assertEqual(settings(port, motion="標準")["mode"], "Emotion")
        self.assertEqual(settings(port, "Standard")["motion"], "normal")
        headers = {"X-Sasayaki-Control": "mode"}
        self.assertEqual(self.call(dict(mode="Emotion", motion="fast"), "/mode", **headers)[0], 400)
        self.assertFalse(self.proxy.acting)
        self.assertIsNone(self.backend.payload)
        self.assertEqual(self.call(dict(input="hello", sasayaki_gesture=["secret"]))[0], 400)
        self.assertIsNone(self.backend.payload)
        line = dict(input="聞いてね。", sasayaki_gesture="secret")
        settings(port, motion="off")
        self.assertEqual(self.call(line)[0], 200)
        scene = self.proxy.sessions["default"]
        self.assertEqual(scene.position, "front")
        settings(port, motion="active")
        self.assertEqual(self.call(line)[0], 200)
        self.assertEqual(self.backend.payload, dict(input="聞いてね。", response_format="wav"))
        self.assertEqual(scene.position, "left-ear")
        settings(port, motion="subtle")
        self.assertEqual(self.call(line)[0], 200)
        self.assertIs(scene, self.proxy.sessions["default"])
        self.assertEqual((scene.position, scene.motion), ("left-ear", "subtle"))

    def test_control_rejected(self):
        headers = {"X-Sasayaki-Control": "mode"}
        valid = {"mode": "Emotion"}
        self.assertEqual(self.call(valid, "/mode")[0], 403)
        self.assertEqual(self.call(valid, "/mode", Origin="https://example.org", **headers)[0], 403)
        for body in [{}, None, "acting", 1, ["Emotion"]]:
            self.assertEqual(self.call({"mode": body}, "/mode", **headers)[0], 400)
        self.assertEqual(self.call(dict(valid, input="x"), "/mode", **headers)[0], 400)
        self.assertFalse(self.proxy.acting)
        self.assertIsNone(self.backend.payload)
        with self.assertRaises(ValueError):
            current_mode(self.backend.server_port, "Emotion")
        self.assertIsNone(self.backend.payload)

    def test_mode_arguments(self):
        parser = argparse.ArgumentParser()
        add_mode_options(parser)
        for args, expected in [([], "Standard"), (["--acting"], "Emotion"),
                               (["--mode", "スタンダード"], "Standard"),
                               (["--mode", "EMOTION"], "Emotion"),
                               (["--mode", "Standard"], "Standard")]:
            self.assertEqual(parser.parse_args(args).mode, expected)
        for args in [["--mode", "Unknown"], ["--mode", "Standard", "--acting"]]:
            with self.assertRaises(SystemExit), redirect_stderr(StringIO()):
                parser.parse_args(args)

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
        self.assertEqual(self.proxy.last_delivery, "caller")
        self.call(dict(input="いつもの話だよ。"))
        self.assertNotIn("instructions", self.backend.payload)

    def test_whisper_follows_successful_moves_per_session(self):
        self.addCleanup(setattr, self.proxy, "acting", False)
        self.proxy.acting = True
        line = "うん、そっちに行くね。聞こえるよ。"

        def say(request, session="a", **fields):
            response = self.call(dict(input=line, sasayaki_request=request, **fields),
                                 **{"X-Sasayaki-Session": session})
            self.assertEqual(self.backend.payload["input"], line)
            self.assertNotIn("sasayaki_request", self.backend.payload)
            return response[0], self.backend.payload.get("instructions", "")

        self.assertIn("近づくにつれて", say("左耳に来て")[1])
        self.assertEqual(say("続けて", "b"), (200, ""))
        self.assertIn("囁", say("続けて")[1])
        self.assertEqual(say("続けて", instructions="はっきり"), (200, "はっきり"))
        self.backend.status = 422
        self.assertEqual(say("普通の声で")[0], 422)
        self.backend.status = 200
        self.assertIn("囁", say("続けて")[1])
        self.assertEqual(say("少し離れて"), (200, ""))
        self.assertEqual(say("続けて"), (200, ""))
        self.proxy.acting = False
        self.assertEqual(say("左耳に来て"), (200, ""))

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
