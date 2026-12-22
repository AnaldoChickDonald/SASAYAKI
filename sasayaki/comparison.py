"""Manual previews only. Keep a single source in memory, never cache call audio."""
from http.client import HTTPConnection
from io import BytesIO
import json
from time import perf_counter

import soundfile as sf

from .language import tr
from .core import Scene
from .desktop import get_json
from .tts import render_result


class Comparison:
    def __init__(self):
        self.clear()

    def clear(self):
        self.key = self.audio = None

    @staticmethod
    def _fetch(port, line, cue):
        model = get_json(port, "/v1/models")["data"][0]
        voice = (model.get("defaults") or {}).get("voice") or "none"
        body = dict(model=model["id"], voice=voice, input=line, response_format="wav")
        if cue:
            body["instructions"] = cue
        conn = HTTPConnection("127.0.0.1", port, timeout=45)
        try:
            conn.request("POST", "/v1/audio/speech", json.dumps(body),
                         {"Content-Type": "application/json"})
            response = conn.getresponse()
            data = response.read(32*1024*1024 + 1)
            if response.status != 200 or len(data) > 32*1024*1024:
                raise ValueError(tr('比較音声を取得できません。音声モデルを確認してください。'))
            return data
        finally:
            conn.close()

    def prepare(self, server, line, request, character, cleanup, *, raw=False):
        line = line.strip()
        if not line or len(line) > 180 or len(request) > 120:
            raise ValueError(tr('台詞は1〜180文字、指示は120文字以内で入力してください。'))
        acting, motion, _, _, tuning, ears = server.snapshot()
        # Fix the acting cue to the neutral preset for all comparisons.
        cue = Scene(motion=motion).delivery(line, request=request) if acting else ""
        key = (server.backend, line, request, acting, cue)
        cached = key == self.key
        start = perf_counter()
        audio = self.audio if cached else self._fetch(server.backend, line, cue)
        ready = perf_counter()
        scene = Scene(motion=motion, character=character, tuning=tuning, ear_settings=ears)
        if raw:
            rendered = audio
        else:
            rendered = render_result(audio, scene, line, request, "auto", cue, cleanup)
        samples, rate = sf.read(BytesIO(rendered), dtype="float32", always_2d=True)
        if samples.shape[1] not in (1, 2) or not len(samples):
            raise ValueError(tr('音声形式を確認してください。'))
        out = BytesIO()
        sf.write(out, samples*.25, rate, format="WAV", subtype="PCM_16")
        self.key, self.audio = key, audio
        return (out.getvalue(), scene.last_path, scene.last_quality,
                None if cached else (ready-start)*1000, (perf_counter()-ready)*1000)
