"""Isolated setup and rollback. Never use a real client configuration."""
from dataclasses import replace
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, HTTPServer
from io import BytesIO
import json
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch

import numpy as np
import soundfile as sf

from sasayaki.desktop import (Profile, Relay, discover, get_json, link,
                              read_config, restore, set_url)


class Speech(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path == "/health":
            body = self.server.health
        else:
            body = {"data": [{"id": "Irodori-test"}]}
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(body).encode())

    def do_POST(self):
        self.server.payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        out = BytesIO()
        sf.write(out, np.sin(np.arange(24000)*.07) * .1, 24000, format="WAV")
        self.send_response(200)
        self.end_headers()
        self.wfile.write(out.getvalue())


class DesktopTests(unittest.TestCase):
    def test_older_settings(self):
        self.p.save(self.state)
        data = json.loads(self.state.read_text("utf8"))
        data.pop("character")
        self.state.write_text(json.dumps(data), encoding="utf8")
        self.assertEqual(Profile.load(self.state).character, "Natural")
        replace(self.p, character="Gentle").save(self.state)
        self.assertEqual(Profile.load(self.state).character, "Gentle")

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.state = Path(tmp.name) / "desktop.json"
        self.client = Path(tmp.name) / "音声 設定.json"
        self.p = Profile(enabled=True)
        self.src = ('\ufeff{\r\n  "tts_url" : "' + self.p.original +
                    '",\r\n  "other": "keep", "chat_url":"http://localhost:9090"\r\n}').encode()
        self.client.write_bytes(self.src)

    def test_restore_exact_bytes_and_restart(self):
        linked = link(self.p, self.client, self.state)
        self.assertEqual(read_config(self.client)[2], self.p.proxy)
        self.assertEqual(linked, Profile.load(self.state))
        self.assertNotIn("chat_url", self.state.read_text())
        restore(Profile.load(self.state), self.state)
        self.assertFalse(Profile.load(self.state).enabled)
        self.assertEqual(self.src, self.client.read_bytes())

    def test_preserve_other_changes_and_reject_conflict(self):
        linked = link(self.p, self.client, self.state)
        changed = self.client.read_bytes().replace(b"keep", b"new")
        self.client.write_bytes(changed)
        restore(linked, self.state)
        self.assertEqual(self.client.read_bytes(), self.src.replace(b"keep", b"new"))
        linked = link(self.p, self.client, self.state)
        set_url(self.client, linked.proxy, "http://localhost:8080")
        with self.assertRaises(ValueError):
            restore(linked, self.state)
        self.assertEqual(read_config(self.client)[2], "http://localhost:8080")
        self.assertEqual(Profile.load(self.state), linked)

    def test_ambiguous_files_and_mismatches_are_untouched(self):
        for value in [b'{"base_url":"http://localhost:8000"}', b'{"tts_url":"http://localhost:8080"}',
                      b'{"tts_url":"http://localhost:8080","speech_url":"http://localhost:8081"}',
                      b'{"tts_url":"https://example.com"}', b"not json"]:
            self.client.write_bytes(value)
            with self.assertRaises(ValueError):
                link(self.p, self.client, self.state)
            self.assertEqual(self.client.read_bytes(), value)
        self.assertFalse(self.state.exists())

    def test_recover_after_interruption(self):
        linked = replace(self.p, config=str(self.client))
        linked.save(self.state)
        restore(Profile.load(self.state), self.state)
        self.assertEqual(self.client.read_bytes(), self.src)
        with patch("sasayaki.desktop.set_url", side_effect=PermissionError):
            with self.assertRaises(PermissionError):
                link(self.p, self.client, self.state)
        self.assertEqual(Profile.load(self.state), self.p)

    def test_url_shape_and_local_restriction(self):
        for tail in ("", "/", "/v1", "/v1/", "/v1/audio/speech"):
            p = Profile(original="http://localhost:8000"+tail)
            self.assertEqual(p.proxy, "http://127.0.0.1:18086"+tail)
        for bad in ("http://user@localhost:80", "http://127.0.0.1:18086",
                    "https://localhost", "http://localhost:8000?token=x", "http://localhost:70000",
                    "http://127.0.0.1:0", "http://localhost.example.org"):
            with self.assertRaises(ValueError):
                Profile(original=bad)

    def test_only_known_ports(self):
        with patch("sasayaki.desktop.model_ids", side_effect=[["Irodori-test"], ["other"]]) as query:
            self.assertEqual(discover(), [18085])
            self.assertEqual([c.args[0] for c in query.call_args_list], [18085, 8080])

    def test_full_cycle(self):
        server = HTTPServer(("127.0.0.1", 0), Speech)
        self.addCleanup(server.server_close)
        server.health = {}
        Thread(target=server.serve_forever, args=(.05,), daemon=True).start()
        self.addCleanup(server.shutdown)
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            p = Profile(original=f"http://localhost:{server.server_port}/v1/audio/speech",
                        port=probe.getsockname()[1], mode="Emotion", motion="subtle", enabled=True)
            relay = Relay()
            self.addCleanup(relay.stop)
            with self.assertRaisesRegex(ValueError, "使用中"):
                relay.diagnose(p)
        server.health = {"service": "sasayaki"}
        with self.assertRaisesRegex(ValueError, "別の SASAYAKI"):
            relay.diagnose(p)
        server.health = {}
        self.assertEqual(relay.diagnose(p), ["Irodori-test"])
        relay.start(p)
        self.assertEqual(get_json(p.port, "/health")["motion"], "subtle")
        self.client.write_text(json.dumps({"speech_url": p.original}))
        linked = link(p, self.client, self.state)
        self.assertEqual(read_config(self.client)[2], p.proxy)
        c = HTTPConnection("127.0.0.1", p.port, timeout=5)
        self.addCleanup(c.close)
        c.request("POST", "/v1/audio/speech", json.dumps(dict(input="内緒だよ。")),
                  {"Content-Type": "application/json"})
        response = c.getresponse()
        self.assertEqual(response.status, 200)
        meta = sf.info(BytesIO(response.read()))
        self.assertEqual((meta.channels, meta.samplerate, meta.subtype), (2, 48000, "PCM_24"))
        self.assertIn("instructions", server.payload)
        scenes = list(relay.server.sessions.items())
        for preset in ("左耳", "右耳", "内緒話"):
            clip = relay.preview(preset)
            self.assertEqual(sf.info(BytesIO(clip)).subtype, "PCM_16")
            self.assertEqual(list(relay.server.sessions.items()), scenes)
            self.assertEqual(get_json(p.port, "/health")["delivery"], "approach")
            self.assertEqual(get_json(p.port, "/health")["quality"]["whisper"], "voiced")
        relay.preview("", text="えへへ、照れちゃうね。", session="test1")
        self.assertEqual(server.payload["input"], "えへへ、照れちゃうね。")
        relay.preview("", text="うん。", session="test1")
        self.assertEqual(relay.server.last_delivery, "carry")
        relay.preview("", text="うん。", session="test2")
        self.assertEqual(relay.server.last_delivery, "neutral")
        for invalid in (" ", "あ"*181):
            with self.assertRaises(ValueError):
                relay.preview("", text=invalid)
        self.assertEqual(list(relay.server.sessions.items()), scenes)
        relay.start(replace(p, mode="Standard"))
        relay.preview("左耳")
        self.assertNotIn("instructions", server.payload)
        self.assertEqual(relay.server.last_delivery, "standard")
        self.assertEqual(get_json(p.port, "/health")["mode"], "Standard")
        restore(linked, self.state)
        relay.stop()
        self.assertEqual(read_config(self.client)[2], p.original)
        self.assertEqual(get_json(server.server_port, "/health"), {})
