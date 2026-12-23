"""Post-process one Japanese muse-talk reply. The original engine owns the voice."""
from concurrent.futures import ThreadPoolExecutor
import io
import json
import os
from pathlib import Path
import tempfile
import time
import wave

ROOT = Path(__file__).resolve().parent
STATE = ROOT / "position.json"
CUES = {"auto": "", "left": "左耳で囁いて", "right": "右耳で囁いて",
        "whisper": "囁いて", "other": "反対の耳で囁いて", "front": "正面に戻って",
        "hold": "そのまま", "repeat": "もう一回"}
TTL = 45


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


def render(scene, pcm, rate, text, request, turn):
    import numpy as np
    from sasayaki.tts import render_result

    x = np.frombuffer(pcm, dtype="<i2")
    y, sr = render_result((x, rate), scene, text, request, "auto", "", turn=str(turn))
    if sr != 48000 or len(y) == 0 or y.shape[1] != 2 or not np.isfinite(y).all():
        raise ValueError("Invalid render")
    out = io.BytesIO()
    with wave.open(out, "wb") as file:
        file.setparams((2, 2, sr, 0, "NONE", "not compressed"))
        file.writeframes(np.rint(np.clip(y, -1, 1) * 32767).astype("<i2").tobytes())
    return out.getvalue()


def begin(turn):
    from sasayaki import Scene
    character = json.loads((ROOT / "settings.json").read_bytes())["character"]
    last = read_position(turn)
    scene = Scene(position=last.get("position", "front"), character=character)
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
        self.request = CUES[cue]
        self.scene = None
        self.failed = False
        # Load NumPy and the HRIR data during the first Irodori request.
        pool = ThreadPoolExecutor(max_workers=1)
        self.ready = pool.submit(begin, turn)
        pool.shutdown(wait=False)

    def convert(self, pcm, rate, text, original):
        if self.failed:
            return original, {"stereo": False}
        started = time.perf_counter()
        try:
            if self.scene is None:
                self.scene = self.ready.result()
                if self.request == CUES["repeat"] and self.scene.position.endswith("-ear"):
                    self.request = CUES["hold"]
            start = self.scene.position
            data = render(self.scene, pcm, rate, text, self.request, self.turn)
            self.request = ""  # do not repeat an opposite-ear command on every sentence
            return data, {"stereo": True, "start": start, "end": self.scene.position,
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
                                          visit=scene._visiting, remaining=scene._visits_left)).encode())
        except OSError:
            pass  # the next reply may start at the front
