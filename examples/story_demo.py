"""Recreate the three binaural examples from the included mono master.

Run python -m examples.story_demo NEW_FOLDER from the source directory.
"""
import json
from pathlib import Path
import sys
import numpy as np
import soundfile as sf

from sasayaki import RATE, Scene
from sasayaki.script import render_script
from sasayaki.tts import render_result

STORY = Path(__file__).resolve().parents[1] / "demo" / "story"


def build(dest):
    dest = Path(dest)
    dest.mkdir(exist_ok=False)
    master = STORY / "mono.wav"
    source = STORY / "lines.json"
    timeline = STORY / "time.json"
    lines = json.loads(source.read_text(encoding="utf8"))["lines"]
    clips = json.loads(timeline.read_text(encoding="utf8"))["clips"]
    x, rate = sf.read(master, dtype="float32")
    if rate != RATE or x.ndim != 1:
        raise ValueError("Expected 48 kHz mono")
    for name, request in (("auto", ""), ("direct", "右耳に来て")):
        scene = Scene(secret_side="left")
        out = np.zeros((len(x), 2), dtype="float32")
        for i, (line, clip) in enumerate(zip(lines, clips, strict=True)):
            a, b = (round(clip[k]*rate) for k in ("startSec", "endSec"))
            out[a:b], _ = render_result((x[a:b], rate), scene, line["text"],
                                         request if i == 0 else "", "auto", "")
        sf.write(dest / (name + ".wav"), out, rate, subtype="PCM_24")
    return render_script(source, timeline, dest / "script.wav", master=master)


if __name__ == "__main__":
    print(build(sys.argv[1]))
