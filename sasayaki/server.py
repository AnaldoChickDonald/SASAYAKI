"""Local, utterance-based proxy for OpenAI-compatible WAV synthesis."""
import argparse
from copy import copy
from uuid import uuid4
from collections import OrderedDict
from http.client import HTTPConnection, HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import re
from threading import Lock
from time import perf_counter
from urllib.parse import urlsplit

from .character import CHARACTERS, FADE, character_name
from . import ear
from .tuning import Tuning
from .core import POSITIONS, Scene
from .interference import STRENGTHS, cleanup_name
from .tts import render_result
from .gesture import _APPROACH, _EAR, _NEAR, _AFTERGLOW
from .dialogue import validate
from .gesture import motion_name, validate_gesture
from .mode import add_mode_options, mode_name


def delivery_status(instruction):
    if instruction == _APPROACH:
        return "approach"
    if instruction == _EAR:
        return "whisper"
    if instruction == _NEAR:
        return "soft"
    if instruction in _AFTERGLOW.values() or instruction in FADE.values():
        return "carry"
    return "emotion"


class Server(ThreadingHTTPServer):
    def __init__(self, upstream, port=18086, *, position="front", gestures=True,
                 acting=False, secret_side="random", motion="normal", character="Natural", cleanup="normal", tuning=Tuning(),
                 ear_settings=ear.EarSettings()):
        self.ear_settings = ear.EarSettings.parse(ear_settings)
        url = urlsplit(upstream)
        if (url.scheme != "http" or url.hostname not in ("127.0.0.1", "localhost")
                or url.username is not None or url.query or url.fragment
                or url.path.rstrip("/") not in ("", "/v1", "/v1/audio/speech")):
            raise ValueError("Use a local HTTP speech server, e.g. http://127.0.0.1:8080")
        self.backend = url.port or 80
        if self.backend == port:
            raise ValueError("Choose different ports for SASAYAKI and the speech server")
        if position not in POSITIONS:
            raise ValueError("Unknown position")
        if secret_side not in ("left", "right", "random"):
            raise ValueError("Choose left, right or random for secret_side")
        self.acting = acting
        self.motion = motion_name(motion) if gestures else "off"
        self.settings_lock = Lock()
        self.options = dict(position=position, secret_side=secret_side)
        self.character = character_name(character)
        self.previews = OrderedDict()
        self.live_path = None
        self.sessions = OrderedDict()
        self.playbacks = OrderedDict()
        self.last_delivery = "waiting"
        self.last_quality = None
        self.cleanup = cleanup_name(cleanup)
        self.tuning = Tuning.parse(tuning)
        self.timing = None
        self.lock = Lock()
        super().__init__(("127.0.0.1", port), Handler)

    def configure(self, changes, *, tuning=None, ear_settings=None):
        if ear_settings is not None:
            ear_settings = ear.EarSettings.parse(ear_settings)
        if tuning is not None:
            tuning = Tuning.parse(tuning)
        if not isinstance(changes, dict) or not changes or changes.keys() - {"mode", "motion", "character", "cleanup"}:
            raise ValueError("Expected mode, motion, character or cleanup")
        mode = mode_name(changes["mode"]) if "mode" in changes else None
        motion = motion_name(changes["motion"]) if "motion" in changes else None
        character = character_name(changes["character"]) if "character" in changes else None
        strength = cleanup_name(changes["cleanup"]) if "cleanup" in changes else None
        with self.settings_lock:
            if strength is not None:
                self.cleanup = strength
            if tuning is not None:
                self.tuning = tuning
            if ear_settings is not None:
                self.ear_settings = ear_settings
            if character is not None:
                self.character = character
            if mode is not None:
                self.acting = mode == "Emotion"
            if motion is not None:
                self.motion = motion

    def settings(self):
        return self.snapshot()[:4]

    def snapshot(self):
        with self.settings_lock:
            return self.acting, self.motion, self.character, self.cleanup, self.tuning, self.ear_settings

    def remember(self, key, scene):
        if key not in self.sessions and len(self.sessions) >= 64:
            expired, _ = self.sessions.popitem(last=False)
            self.playbacks.pop(expired, None)
        self.sessions[key] = scene
        self.sessions.move_to_end(key)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # Never log text, session names, URLs or audio.

    def send(self, status, data, kind="application/json", timing=None, playback_id=None):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        if playback_id:
            self.send_header("X-Sasayaki-Playback-ID", playback_id)
        if timing:
            self.send_header("Server-Timing", timing)
        self.end_headers()
        self.wfile.write(data)

    def fail(self, status, message):
        self.send(status, json.dumps({"error": {"message": message}}).encode())

    def allowed(self):
        port = self.server.server_port
        return (self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}")
                and "Origin" not in self.headers and "Transfer-Encoding" not in self.headers)

    def upstream(self, body=None):
        conn = HTTPConnection("127.0.0.1", self.server.backend, timeout=90)
        try:
            headers = {"Content-Type": "application/json"}
            if self.headers.get("Authorization"):
                headers["Authorization"] = self.headers["Authorization"]
            conn.request("GET" if body is None else "POST", self.path, body, headers)
            response = conn.getresponse()
            limit = 32 * 1024 * 1024
            data = response.read(limit + 1)
            if len(data) > limit or 300 <= response.status < 400:
                raise ValueError("Invalid upstream response")
            return response.status, data
        finally:
            conn.close()

    def send_status(self):
        acting, motion, character, cleanup, _, ears = self.server.snapshot()
        mode = "Emotion" if acting else "Standard"
        self.send(200, json.dumps(dict(status="ok", service="sasayaki",
                                       deferred_playback=True, mode=mode, motion=motion, character=character, delivery=self.server.last_delivery,
                                       intensity=ears.intensity, whisper_boost=ears.whisper_boost,
                                       cleanup=cleanup, timing_ms=self.server.timing, quality=self.server.last_quality)).encode())

    def do_GET(self):
        if not self.allowed():
            return self.fail(403, "Local clients only")
        if self.path == "/health":
            return self.send_status()
        if self.path != "/v1/models":
            return self.fail(404, "Unknown path")
        try:
            status, data = self.upstream()
        except (OSError, ValueError, HTTPException):
            return self.fail(502, "Speech server unavailable")
        self.send(status, data)

    def playback(self, payload):
        # A single outstanding phrase per session. Superseded and duplicate
        # callbacks cannot advance a newer reply or move a different caller.
        key = self.headers.get("X-Sasayaki-Session", "")
        if (not isinstance(payload, dict) or not key or not isinstance(payload.get("id"), str)
                or not (set(payload) == {"id", "played_frames"}
                        or (set(payload) == {"id", "finished"} and payload["finished"] is True))):
            return self.fail(400, "Expected playback ID and finished:true or played_frames")
        with self.server.lock:
            pending = self.server.playbacks.get(key)
            if not pending or pending[0] != payload["id"]:
                return self.fail(409, "No matching playback")
            _, base, candidate = pending
            if "played_frames" in payload:
                try:
                    base.resume_from(candidate.last_path, payload["played_frames"])
                except ValueError:
                    return self.fail(400, "Invalid played frame count")
                candidate = base
            del self.server.playbacks[key]
            self.server.remember(key, candidate)
            self.server.live_path = candidate.last_path
        self.send(200, b'{"status":"ok"}')

    def do_POST(self):
        if not self.allowed():
            return self.fail(403, "Local clients only")
        control = self.path == "/mode"
        if control and self.headers.get("X-Sasayaki-Control") != "mode":
            return self.fail(403, "Missing mode control header")
        playback = self.path == "/playback"
        if playback and self.headers.get("X-Sasayaki-Control") != "playback":
            return self.fail(403, "Missing playback control header")
        if not (control or playback) and self.path != "/v1/audio/speech":
            return self.fail(404, "Unknown path")
        if self.headers.get_content_type() != "application/json":
            return self.fail(415, "Send JSON")
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 1048576:
                return self.fail(413, "Require a JSON body up to 1 MiB")
            self.connection.settimeout(15)
            payload = json.loads(self.rfile.read(size))
            if playback:
                return self.playback(payload)
            if control:
                # Never forward control messages. Leave existing scenes and in-flight WAVs alone.
                try:
                    self.server.configure(payload)
                except ValueError as exc:
                    return self.fail(400, str(exc))
                return self.send_status()
            if not isinstance(payload, dict) or not isinstance(payload.get("input"), str):
                raise ValueError
            text = payload["input"]
            request = payload.pop("sasayaki_request", "")
            listener = payload.pop("sasayaki_listener", "")
            turn = payload.pop("sasayaki_turn", "")
            validate(listener, turn)
            gesture = validate_gesture(payload.pop("sasayaki_gesture", "auto"))
            key = self.headers.get("X-Sasayaki-Session", "default")
            if (not text.strip() or not isinstance(request, str)
                    or not re.fullmatch(r"[a-zA-Z0-9_.-]{1,80}", key)):
                raise ValueError
            if payload.get("response_format", "wav") != "wav" or payload.get("stream"):
                return self.fail(400, "Only complete WAV responses are supported")
            payload["response_format"] = "wav"
            acting, motion, character, cleanup, tuning, ears = self.server.snapshot()
        except (ValueError, OSError, RecursionError):
            return self.fail(400, "Invalid speech request")

        policy = self.headers.get("X-Sasayaki-Playback", "")
        if policy and (policy != "deferred" or not self.headers.get("X-Sasayaki-Session")
                       or self.headers.get("X-Sasayaki-Preview")):
            return self.fail(400, "Deferred playback requires a session and no preview")
        playback_id = uuid4().hex if policy else None
        # Plan delivery only after the previous position has been committed.
        with self.server.lock:
            preview = self.headers.get("X-Sasayaki-Preview", "")
            if preview not in ("", "1", "chain"):
                return self.fail(400, "Invalid preview type")
            store = self.server.previews if preview else self.server.sessions
            scene = (None if preview == "1" else store.get(key)) or Scene(**self.server.options)
            if playback_id:
                base, scene = scene, copy(scene)
            instruction = ""
            existing = payload.get("instructions", "")
            result = "caller" if existing else ("neutral" if acting else "standard")
            scene.tuning = tuning
            scene.ear_settings = ears
            scene.motion = motion
            scene.character = character
            if acting and not payload.get("instructions"):
                instruction = scene.delivery(text, request=request, gesture=gesture, listener=listener, turn=turn)
                if instruction:
                    payload["instructions"] = instruction
                    result = delivery_status(instruction)
            try:
                body = json.dumps(payload, allow_nan=False).encode()
            except (ValueError, TypeError, RecursionError):
                return self.fail(400, "Invalid speech request")
            start = perf_counter()
            try:
                status, data = self.upstream(body)
            except TimeoutError:
                return self.fail(504, "Speech server timed out")
            except (OSError, ValueError, HTTPException):
                return self.fail(502, "Speech server unavailable")
            if status != 200:
                return self.fail(status, "Speech server rejected the request")
            ready = perf_counter()
            try:
                out = render_result(data, scene, text, request, gesture, instruction, cleanup,
                                    listener=listener, turn=turn, instructions=existing)
            except (ValueError, RuntimeError, OSError, EOFError):
                return self.fail(502, "Expected a valid mono or stereo WAV")
            if playback_id:
                pending = self.server.playbacks
                pending[key] = playback_id, base, scene
                pending.move_to_end(key)
                if len(pending) > 64:
                    pending.popitem(last=False)
            elif not preview:
                self.server.playbacks.pop(key, None)
                self.server.remember(key, scene)
                self.server.live_path = scene.last_path
            elif preview == "chain":
                store[key] = scene
                store.move_to_end(key)
                if len(store) > 4:
                    store.popitem(last=False)
            self.server.last_quality = scene.last_quality
            self.server.last_delivery = result
            done = perf_counter()
            self.server.timing = dict(tts=round((ready-start)*1000, 2),
                                      sasayaki=round((done-ready)*1000, 2))
        timing = (f"tts;dur={(ready-start)*1000:.3f}, "
                  f"sasayaki;dur={(done-ready)*1000:.3f}")
        self.send(200, out, "audio/wav", timing, playback_id)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", required=True, help="Local speech.cpp server URL")
    parser.add_argument("--port", type=int, default=18086)
    parser.add_argument("--position", choices=POSITIONS, default="front")
    add_mode_options(parser)
    parser.add_argument("--cleanup", choices=STRENGTHS.values(), default="normal")
    parser.add_argument("--character", type=character_name, choices=CHARACTERS, default="Natural")
    parser.add_argument("--secret-side", choices=("left", "right", "random"), default="random",
                        help="Ear to use before the listener selects a side")
    ear.add_options(parser)
    args = parser.parse_args()
    try:
        with Server(args.upstream, args.port, position=args.position,
                    motion=args.motion, acting=args.mode == "Emotion",
                    secret_side=args.secret_side, character=args.character, cleanup=args.cleanup,
                    ear_settings=ear.EarSettings(args.intensity, args.whisper_boost)) as server:
            print(f"SASAYAKI {args.mode} motion {args.motion} http://127.0.0.1:{server.server_port}/v1/audio/speech", flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        pass
    except (ValueError, OSError, OverflowError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
