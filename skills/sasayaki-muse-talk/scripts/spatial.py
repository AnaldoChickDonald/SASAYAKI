"""Post-process one Japanese muse-talk reply. The original engine owns the voice."""
from concurrent.futures import ThreadPoolExecutor
import io
import json
import os
import re
from pathlib import Path
import tempfile
import time
import wave

ROOT = Path(__file__).resolve().parent
STATE = ROOT / "position.json"
CUES = {"auto": "", "left": "左耳で囁いて", "right": "右耳で囁いて",
        "whisper": "囁いて", "other": "反対の耳で囁いて", "front": "正面に戻って",
        "plain": "そのまま普通の声で", "hold": "そのまま", "repeat": "もう一回"}
TTL = 45


def has_transition(text):
    # A one-breath line can finish before a gradual whisper becomes audible.
    text = text.strip()
    return len(text) >= 9 and bool(re.search(r"[、。！？!?…，,].{3,}", text))


def atomic(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(data)
    try:
        os.replace(tmp.name, path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


def read_position(turn):
    try:
        last = json.loads(STATE.read_bytes())
        if last["turn"] + 1 == turn and 0 <= time.time() - last["time"] < TTL:
            return last
    except (OSError, ValueError, TypeError, KeyError):
        pass
    return {}


def render(scene, pcm, rate, text, request, turn, applied="", gesture="auto"):
    import numpy as np
    from sasayaki.tts import render_result

    x = np.frombuffer(pcm, dtype="<i2")
    y, sr = render_result((x, rate), scene, text, request, gesture, applied, turn=str(turn))
    if sr != 48000 or len(y) == 0 or y.shape[1] != 2 or not np.isfinite(y).all():
        raise ValueError("Invalid render")
    out = io.BytesIO()
    with wave.open(out, "wb") as file:
        file.setparams((2, 2, sr, 0, "NONE", "not compressed"))
        file.writeframes(np.rint(np.clip(y, -1, 1) * 32767).astype("<i2").tobytes())
    return out.getvalue()


def begin(last, character):
    from sasayaki import Scene
    scene = Scene(position=last.get("position", "front"), character=character)
    scene._allow_whisper = last.get("allow", True)
    # Only a temporary visit may automatically return from an ear.
    # The adapter targets sasayaki-audio 0.13.4b1.
    if last.get("visit") and scene.position.endswith("-ear"):
        scene._visiting = True
        scene._visits_left = last["remaining"]
        scene._visit_until = time.monotonic() + max(0, 30 - (time.time() - last["time"]))
    return scene


class Reply:
    def __init__(self, turn, cue):
        self.turn = turn
        self.cue = cue
        self.last = read_position(turn)
        self.request = CUES[cue]
        settings = json.loads((ROOT / "settings.json").read_bytes())
        self.mode = settings.get("mode", "Standard")
        self.scene = None
        self.applied = ""
        self.delivery = "original"
        self.prepare_ms = 0
        self.original_style = ""
        self.failed = False
        # Load NumPy and the HRIR data during the first Irodori request.
        pool = ThreadPoolExecutor(max_workers=1)
        self.ready = pool.submit(begin, self.last, settings["character"])
        pool.shutdown(wait=False)

    def prepare(self):
        if self.scene is None:
            self.scene = self.ready.result()
            if self.request == CUES["repeat"] and self.scene.position.endswith("-ear"):
                self.request = CUES["hold"]

    def ear_style(self, previous, delivery, hint):
        self.delivery = delivery
        self.applied = hint
        return (previous.rstrip("。") + "。" if previous else "") + hint

    def direct(self, text, previous):
        """Set acting before synthesis; leave dialogue, voice and seed alone."""
        self.applied = ""
        self.delivery = "original"
        self.original_style = previous
        if self.failed or self.mode != "Emotion":
            return previous
        started = time.perf_counter()
        try:
            # Explicit commands need no acoustic model or dialogue inference.
            if self.scene is None and self.cue != "auto":
                start = self.last.get("position", "front")
                if self.cue in ("front", "plain"):
                    return previous
                if self.cue in ("hold", "repeat") and (
                        not start.endswith("-ear") or not self.last.get("allow", True)):
                    return previous
                hints = json.loads((ROOT / "hints.json").read_bytes())
                if (re.search(hints["normal"], text) or re.search(hints["normal"], previous)
                        or re.search("音声テスト|マイクテスト|音量確認|聞こえない", text)):
                    return previous
                moving = (not start.endswith("-ear") or self.cue == "other" or
                          (self.cue in ("left", "right") and start != self.cue + "-ear"))
                delivery = "approach" if moving and has_transition(text) else "whisper"
                return self.ear_style(previous, delivery, hints[delivery])
            self.prepare()
            from sasayaki.gesture import _EAR, _APPROACH, _NORMAL_VOICE, whisper_preference
            scene = self.scene
            if (not whisper_preference(self.request, scene._allow_whisper)
                    or _NORMAL_VOICE.search(text) or _NORMAL_VOICE.search(previous)):
                return previous
            kind = scene._interpret(self.request, text, "", str(self.turn), "auto")
            end = scene._plan(self.request, text, None, "auto", float("inf"), kind)[3]
            hint = scene.delivery(text, request=self.request, turn=str(self.turn))
            if end.endswith("-ear") and hint:
                # The original style is retained as an emotional qualifier.
                if hint == _APPROACH and has_transition(text):
                    return self.ear_style(previous, "approach", _APPROACH)
                return self.ear_style(previous, "whisper", _EAR)
            if hint and not previous:
                self.applied = hint
                self.delivery = "emotion"
                return hint
            return previous
        except Exception:
            self.applied = ""
            self.delivery = "fallback"
            return previous
        finally:
            self.prepare_ms = round((time.perf_counter()-started)*1000, 1)

    def rejected(self):
        self.applied = ""
        self.delivery = "fallback"

    def convert(self, pcm, rate, text, original):
        if self.failed:
            return original, {"stereo": False}
        started = time.perf_counter()
        try:
            self.prepare()
            start = self.scene.position
            gesture = "auto"
            if self.mode == "Standard" and not self.request:
                from live_tags import motion_hint
                gesture = motion_hint(text, self.original_style)
                if gesture == "secret" and not self.scene._allow_whisper:
                    gesture = "still"
            data = render(self.scene, pcm, rate, text, self.request, self.turn, self.applied, gesture)
            self.request = ""  # do not repeat an opposite-ear command on every sentence
            return data, {"stereo": True, "start": start, "end": self.scene.position,
                          "mode": self.mode, "delivery": self.delivery, "prepareMs": self.prepare_ms,
                          "spatialMs": round((time.perf_counter() - started) * 1000, 1)}
        except Exception as exc:
            self.failed = True
            return original, {"stereo": False, "fallback": type(exc).__name__}

    def save(self):
        if self.failed or self.scene is None:
            return
        scene = self.scene
        try:
            atomic(STATE, json.dumps(dict(turn=self.turn, time=time.time(), position=scene.position,
                                          allow=scene._allow_whisper, visit=scene._visiting, remaining=scene._visits_left)).encode())
        except OSError:
            pass  # the next reply may start at the front
